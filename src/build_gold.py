import json
import logging

import pandas as pd

from great_expectations import expectations as gxe

from src.config import (
    SILVER_DIR,
    GOLD_DIR,
    REPORT_DIR,
    WEATHER_VARIABLES
)

from src.quality import validate_dataset


# ==========================================
# Configuration du journal
# ==========================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

log = logging.getLogger("build_gold")


# ==========================================
# Configuration des chemins
# ==========================================

WEATHER_FILE = SILVER_DIR / "weather_clean.parquet"

ENERGY_FILE = SILVER_DIR / "energy_clean.parquet"

GOLD_FILE = GOLD_DIR / "weather_energy.parquet"

QUALITY_REPORT = REPORT_DIR / "gold_quality_report.json"


# ==========================================
# Agrégation horaire des données RTE
# ==========================================

def aggregate_energy(df):

    df = df.copy()

    df["timestamp_utc"] = pd.to_datetime(
        df["timestamp_utc"],
        utc=True
    )

    # Vérification des doublons
    if df.duplicated(
        subset=["region_code", "timestamp_utc"]
    ).any():

        raise ValueError(
            "Doublons détectés dans les données RTE"
        )

    # Vérification de la fréquence demi-horaire
    aligned = df["timestamp_utc"].eq(
        df["timestamp_utc"].dt.floor("30min")
    )

    if not aligned.all():

        raise ValueError(
            "Des mesures RTE ne sont pas alignées "
            "sur les demi-heures"
        )

    # Regrouper les mesures par heure
    df["timestamp_utc"] = (
        df["timestamp_utc"].dt.floor("h")
    )

    hourly = (
        df.groupby(
            [
                "region_code",
                "region",
                "timestamp_utc"
            ],
            as_index=False
        )
        .agg(
            consumption_mw=(
                "consumption_mw",
                "mean"
            ),
            measurements=(
                "consumption_mw",
                "size"
            )
        )
    )

    # Conservation des heures complètes
    incomplete = hourly["measurements"] != 2

    log.info(
        "Heures incomplètes supprimées : %d",
        int(incomplete.sum())
    )

    hourly = hourly[~incomplete].copy()

    log.info(
        "Énergie après agrégation : %d lignes",
        len(hourly)
    )

    return hourly


# ==========================================
# Jointure météo et énergie
# ==========================================

def merge_weather_energy(weather, energy):

    weather = weather.copy()

    weather["timestamp_utc"] = pd.to_datetime(
        weather["timestamp_utc"],
        utc=True
    )

    # Vérification de l'unicité des observations
    if weather.duplicated(
        subset=["region", "timestamp_utc"]
    ).any():

        raise ValueError(
            "Plusieurs observations météo "
            "pour une même région et une même heure"
        )

    # Jointure sur la région et l'horodatage
    df = weather.merge(
        energy,
        on=[
            "region",
            "timestamp_utc"
        ],
        how="inner",
        validate="one_to_one"
    )

    log.info(
        "Observations météo sans correspondance : %d",
        len(weather) - len(df)
    )

    log.info(
        "Observations énergie sans correspondance : %d",
        len(energy) - len(df)
    )

    log.info(
        "Jointure météo-énergie : %d lignes",
        len(df)
    )

    return df


# ==========================================
# Création des variables temporelles
# ==========================================

def add_time_features(df):

    df = df.copy()

    # Conversion en heure française
    # pour les variables calendaires
    local_time = df["timestamp_utc"].dt.tz_convert(
        "Europe/Paris"
    )

    # Heure de la journée
    df["hour"] = local_time.dt.hour

    # Jour de la semaine
    # 0 = lundi, 6 = dimanche
    df["day_of_week"] = local_time.dt.day_of_week

    # Mois de l'année
    df["month"] = local_time.dt.month

    # Indicateur de week-end
    df["is_weekend"] = (
        df["day_of_week"] >= 5
    ).astype(int)

    return df


# ==========================================
# Règles de qualité du dataset Gold
# ==========================================

def gold_expectations():

    rules = [
        gxe.ExpectTableRowCountToBeBetween(
            min_value=1
        ),

        gxe.ExpectCompoundColumnsToBeUnique(
            column_list=[
                "region",
                "timestamp_utc"
            ]
        ),

        gxe.ExpectColumnValuesToBeBetween(
            column="consumption_mw",
            min_value=0,
            strict_min=True
        ),

        gxe.ExpectColumnValuesToBeBetween(
            column="relative_humidity_2m",
            min_value=0,
            max_value=100
        ),

        gxe.ExpectColumnValuesToBeInSet(
            column="measurements",
            value_set=[2]
        ),

        gxe.ExpectColumnValuesToBeBetween(
            column="hour",
            min_value=0,
            max_value=23
        ),

        gxe.ExpectColumnValuesToBeInSet(
            column="is_weekend",
            value_set=[0, 1]
        )
    ]

    # Colonnes obligatoires
    required_columns = [
        "region_code",
        "region",
        "city",
        "timestamp_utc",
        *WEATHER_VARIABLES,
        "consumption_mw",
        "measurements",
        "hour",
        "day_of_week",
        "month",
        "is_weekend"
    ]

    # Vérification des valeurs manquantes
    for column in required_columns:

        rules.append(
            gxe.ExpectColumnValuesToNotBeNull(
                column=column
            )
        )

    return rules


# ==========================================
# Construction de la couche Gold
# ==========================================

def run_gold():

    log.info("Démarrage de la couche Gold")

    # Création des dossiers de sortie
    GOLD_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Lecture des données Silver
    weather = pd.read_parquet(
        WEATHER_FILE
    )

    energy = pd.read_parquet(
        ENERGY_FILE
    )

    # Agrégation horaire de la consommation
    energy_hourly = aggregate_energy(
        energy
    )

    # Jointure météo-énergie
    gold = merge_weather_energy(
        weather,
        energy_hourly
    )

    # Enrichissement des données
    gold = add_time_features(gold)

    # Sélection des colonnes finales autorisées
    gold = gold[
        [
            "timestamp_utc",
            "region_code",
            "region",
            "city",
            *WEATHER_VARIABLES,
            "consumption_mw",
            "measurements",
            "hour",
            "day_of_week",
            "month",
            "is_weekend"
        ]
    ]

    # Tri chronologique
    gold = gold.sort_values(
        ["region", "timestamp_utc"]
    ).reset_index(drop=True)

    # Validation finale Great Expectations
    report = validate_dataset(
        gold,
        "gold",
        gold_expectations()
    )

    # Enregistrement du rapport de qualité
    with QUALITY_REPORT.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
            default=str
        )

    # Bloquer la production du nouveau dataset
    # si les contrôles qualité échouent
    if not report["success"]:

        raise ValueError(
            "Le dataset Gold ne respecte pas "
            "les règles de qualité"
        )

    # Sauvegarde du dataset final
    gold.to_parquet(
        GOLD_FILE,
        index=False
    )

    # ======================================
    # Affichage des résultats
    # ======================================

    print("\n--- Dimensions du dataset Gold ---")

    print(gold.shape)

    print("\n--- Colonnes ---")

    print(gold.columns.tolist())

    print("\n--- Nombre de lignes par région ---")

    print(gold["region"].value_counts())

    print("\n--- Valeurs manquantes ---")

    print(gold.isna().sum())

    print("\n--- Aperçu ---")

    print(gold.head().to_string(index=False))

    print("\n--- Qualité finale ---")

    print(report["statistics"])

    print("\n--- Dataset final enregistré ---")

    print(GOLD_FILE)

    print("\n--- Rapport de qualité ---")

    print(QUALITY_REPORT)

    log.info("Couche Gold terminée")

    return {
        "rows": len(gold),
        "columns": len(gold.columns),
        "quality_success": report["success"]
    }


# ==========================================
# Point d'entrée
# ==========================================

if __name__ == "__main__":

    run_gold()