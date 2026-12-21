import logging

import numpy as np
import pandas as pd

from src.config import (
    RAW_DIR,
    SILVER_DIR,
    PRIVATE_DIR,
    CITIES,
    REGION_CODES,
    WEATHER_VARIABLES
)

from src.privacy import save_private_parquet


# ==========================================
# Configuration du journal
# ==========================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

log = logging.getLogger("transform")


# ==========================================
# Chemins des fichiers
# ==========================================

WEATHER_INPUT = RAW_DIR / "weather.parquet"
ENERGY_INPUT = RAW_DIR / "energy.parquet"

METERS_INPUT = (
    PRIVATE_DIR / "meters_pseudonymized.parquet"
)

WEATHER_OUTPUT = (
    SILVER_DIR / "weather_clean.parquet"
)

ENERGY_OUTPUT = (
    SILVER_DIR / "energy_clean.parquet"
)

METERS_OUTPUT = (
    PRIVATE_DIR / "meters_clean.parquet"
)


# ==========================================
# Vérification des doublons
# ==========================================

def check_unique(df, columns):

    if df.duplicated(subset=columns).any():

        raise ValueError(
            f"Doublons métier persistants : {columns}"
        )


# ==========================================
# Transformation des données météo
# ==========================================

def transform_weather(df):

    df = df.copy()

    initial_count = len(df)

    log.info(
        "Météo : %d lignes initiales",
        initial_count
    )

    # Conversion des horodatages en UTC
    df["timestamp_utc"] = pd.to_datetime(
        df["time"],
        utc=True,
        errors="coerce"
    )

    # Conversion des variables numériques
    for column in WEATHER_VARIABLES:

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    # Suppression des valeurs manquantes
    df = df.dropna(
        subset=[
            "timestamp_utc",
            "city",
            "region",
            *WEATHER_VARIABLES
        ]
    )

    # Suppression des valeurs numériques infinies
    df = df[
        np.isfinite(
            df[WEATHER_VARIABLES]
        ).all(axis=1)
    ]

    # Vérification des règles métier
    df = df[
        df["relative_humidity_2m"].between(0, 100)
        & (df["precipitation"] >= 0)
        & (df["wind_speed_10m"] >= 0)
        & (df["shortwave_radiation"] >= 0)
    ]

    # Correspondance ville et région
    city_regions = {
        city: info["region"]
        for city, info in CITIES.items()
    }

    df = df[
        df["city"].map(city_regions) == df["region"]
    ]

    # Suppression de l'ancienne colonne de date
    df = df.drop(columns=["time"])

    # Suppression des doublons identiques
    df = df.drop_duplicates()

    # Vérification de l'unicité métier
    check_unique(
        df,
        ["city", "timestamp_utc"]
    )

    # Tri chronologique
    df = df.sort_values(
        ["region", "timestamp_utc"]
    ).reset_index(drop=True)

    log.info(
        "Météo : %d lignes supprimées",
        initial_count - len(df)
    )

    log.info(
        "Météo : %d lignes finales",
        len(df)
    )

    return df


# ==========================================
# Transformation des données énergétiques
# ==========================================

def transform_energy(df):

    df = df.copy()

    initial_count = len(df)

    log.info(
        "Énergie : %d lignes initiales",
        initial_count
    )

    # Conversion des dates en UTC
    df["timestamp_utc"] = pd.to_datetime(
        df["Date - Heure"],
        format="ISO8601",
        utc=True,
        errors="coerce"
    )

    # Vérification de la cohérence des heures locales
    # Permet d'écarter les observations incohérentes
    # lors du passage à l'heure d'été
    source_local_time = (
        df["Date"].astype(str)
        + " "
        + df["Heure"].astype(str)
    )

    expected_local_time = (
        df["timestamp_utc"]
        .dt.tz_convert("Europe/Paris")
        .dt.strftime("%Y-%m-%d %H:%M")
    )

    valid_time = (
        df["timestamp_utc"].notna()
        & source_local_time.eq(expected_local_time)
    )

    log.info(
        "Énergie : %d horodatages incohérents",
        int((~valid_time).sum())
    )

    df = df[valid_time].copy()

    # Renommage des colonnes
    df = df.rename(
        columns={
            "Code INSEE région": "region_code",
            "Région": "region",
            "Consommation (MW)": "consumption_mw"
        }
    )

    # Conversion numérique de la consommation
    df["consumption_mw"] = pd.to_numeric(
        df["consumption_mw"],
        errors="coerce"
    )

    # Suppression des valeurs manquantes
    df = df.dropna(
        subset=[
            "timestamp_utc",
            "region_code",
            "region",
            "consumption_mw"
        ]
    )

    # Suppression des consommations invalides
    df = df[
        np.isfinite(df["consumption_mw"])
        & (df["consumption_mw"] > 0)
    ]

    # Vérification des régions
    df = df[
        df["region_code"].map(REGION_CODES)
        == df["region"]
    ]

    # Conservation des colonnes utiles
    df = df[
        [
            "region_code",
            "region",
            "timestamp_utc",
            "consumption_mw"
        ]
    ]

    # Suppression des doublons identiques
    df = df.drop_duplicates()

    # Contrôle des doublons métier restants
    check_unique(
        df,
        ["region_code", "timestamp_utc"]
    )

    # Tri chronologique
    df = df.sort_values(
        ["region", "timestamp_utc"]
    ).reset_index(drop=True)

    log.info(
        "Énergie : %d lignes supprimées",
        initial_count - len(df)
    )

    log.info(
        "Énergie : %d lignes finales",
        len(df)
    )

    return df


# ==========================================
# Transformation des compteurs individuels
# ==========================================

def transform_meters(df):

    df = df.copy()

    initial_count = len(df)

    log.info(
        "Compteurs : %d lignes initiales",
        initial_count
    )

    # Conservation stricte des colonnes autorisées
    df = df[
        [
            "compteur_pseudo",
            "chauffage",
            "date",
            "conso_kwh"
        ]
    ].copy()

    # Normalisation explicite des dates ISO
    raw_dates = df["date"].astype("string").str.strip()

    dates_iso = pd.to_datetime(
        raw_dates,
        format="%Y-%m-%d",
        errors="coerce"
    )

    # Normalisation des dates françaises
    dates_fr = pd.to_datetime(
        raw_dates,
        format="%d/%m/%Y",
        errors="coerce"
    )

    df["date"] = dates_iso.fillna(dates_fr)

    # Conversion numérique
    df["conso_kwh"] = pd.to_numeric(
        df["conso_kwh"],
        errors="coerce"
    )

    # Suppression des valeurs manquantes
    df = df.dropna(
        subset=[
            "compteur_pseudo",
            "chauffage",
            "date",
            "conso_kwh"
        ]
    )

    # Suppression des anomalies injectées
    # par le générateur de données fictives
    df = df[
        np.isfinite(df["conso_kwh"])
        & (df["conso_kwh"] > 0)
        & (df["conso_kwh"] != 9999)
    ]

    # Suppression des doublons identiques
    df = df.drop_duplicates()

    # Vérification de l'unicité métier
    check_unique(
        df,
        ["compteur_pseudo", "date"]
    )

    # Tri chronologique
    df = df.sort_values(
        ["compteur_pseudo", "date"]
    ).reset_index(drop=True)

    log.info(
        "Compteurs : %d lignes supprimées",
        initial_count - len(df)
    )

    log.info(
        "Compteurs : %d lignes finales",
        len(df)
    )

    return df


# ==========================================
# Exécution de la couche Silver
# ==========================================

def run_silver():

    log.info("Démarrage de la couche Silver")

    SILVER_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Lecture des trois sources
    weather = pd.read_parquet(WEATHER_INPUT)

    energy = pd.read_parquet(ENERGY_INPUT)

    meters = pd.read_parquet(METERS_INPUT)

    # Transformation des sources
    weather_clean = transform_weather(weather)

    energy_clean = transform_energy(energy)

    meters_clean = transform_meters(meters)

    # Vérification des datasets
    datasets = {
        "weather": weather_clean,
        "energy": energy_clean,
        "meters": meters_clean
    }

    for name, df in datasets.items():

        if df.empty:
            raise ValueError(
                f"Dataset vide après transformation : {name}"
            )

    # Sauvegarde météo
    weather_clean.to_parquet(
        WEATHER_OUTPUT,
        index=False
    )

    # Sauvegarde énergie
    energy_clean.to_parquet(
        ENERGY_OUTPUT,
        index=False
    )

    # Sauvegarde privée des compteurs
    save_private_parquet(
        meters_clean,
        METERS_OUTPUT
    )

    # Affichage du rapport
    print("\n--- Résumé de la couche Silver ---")

    print(
        f"Météo : {weather_clean.shape}"
    )

    print(
        f"Énergie : {energy_clean.shape}"
    )

    print(
        f"Compteurs : {meters_clean.shape}"
    )

    print("\n--- Valeurs manquantes restantes ---")

    for name, df in datasets.items():

        print(
            f"{name} : {df.isna().sum().sum()}"
        )

    print("\n--- Fichiers générés ---")

    print(WEATHER_OUTPUT)
    print(ENERGY_OUTPUT)
    print(METERS_OUTPUT)

    log.info("Couche Silver terminée")

    return {
        "weather_rows": len(weather_clean),
        "energy_rows": len(energy_clean),
        "meters_rows": len(meters_clean)
    }


# ==========================================
# Point d'entrée
# ==========================================

if __name__ == "__main__":

    run_silver()