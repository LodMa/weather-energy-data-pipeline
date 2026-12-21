import pandas as pd
import pytest

from src.transform import (
    transform_weather,
    transform_energy,
    transform_meters
)

from src.build_gold import (
    aggregate_energy,
    merge_weather_energy,
    add_time_features
)


# ==========================================
# Test 1 : nettoyage météo
# ==========================================

def test_transform_weather():

    df = pd.DataFrame({
        "time": [
            "2025-01-01T00:00",
            "2025-01-01T00:00",
            "2025-01-01T01:00"
        ],
        "city": ["Paris"] * 3,
        "region": ["Île-de-France"] * 3,
        "temperature_2m": [5.0, 5.0, 6.0],
        "relative_humidity_2m": [80, 80, 150],
        "precipitation": [0.0] * 3,
        "wind_speed_10m": [10.0] * 3,
        "shortwave_radiation": [0.0] * 3
    })

    result = transform_weather(df)

    # Doublon et humidité invalide supprimés
    assert len(result) == 1

    assert result.isna().sum().sum() == 0

    assert "timestamp_utc" in result.columns


# ==========================================
# Test 2 : nettoyage énergie
# ==========================================

def test_transform_energy():

    df = pd.DataFrame({
        "Code INSEE région": [11] * 4,
        "Région": ["Île-de-France"] * 4,
        "Date": ["2025-03-30"] * 4,
        "Heure": ["02:30", "03:30", "03:30", "04:00"],
        "Date - Heure": [
            "2025-03-30T03:30:00+02:00",
            "2025-03-30T03:30:00+02:00",
            "2025-03-30T03:30:00+02:00",
            "2025-03-30T04:00:00+02:00"
        ],
        "Consommation (MW)": [
            7045.0,
            6708.0,
            6708.0,
            None
        ]
    })

    result = transform_energy(df)

    # Heure incohérente, doublon et valeur
    # manquante supprimés
    assert len(result) == 1

    assert result["consumption_mw"].iloc[0] == 6708.0

    assert result.isna().sum().sum() == 0


# ==========================================
# Test 3 : nettoyage des compteurs
# ==========================================

def test_transform_meters():

    df = pd.DataFrame({
        "compteur_pseudo": ["a" * 64] * 6,
        "chauffage": ["gaz"] * 6,
        "date": [
            "2025-02-01",
            "01/02/2025",
            "2025-02-02",
            "2025-02-03",
            "2025-02-04",
            "2025-02-05"
        ],
        "conso_kwh": [
            12.5,
            12.5,
            -1.0,
            0.0,
            9999.0,
            None
        ]
    })

    result = transform_meters(df)

    # Dates normalisées, doublons et anomalies supprimés
    assert len(result) == 1

    assert result["conso_kwh"].iloc[0] == 12.5

    assert result["date"].iloc[0] == pd.Timestamp(
        "2025-02-01"
    )

    assert result.isna().sum().sum() == 0


# ==========================================
# Test 4 : agrégation horaire RTE
# ==========================================

def test_aggregate_energy():

    df = pd.DataFrame({
        "region_code": [11, 11, 11],
        "region": ["Île-de-France"] * 3,
        "timestamp_utc": pd.to_datetime(
            [
                "2025-01-01T00:00:00Z",
                "2025-01-01T00:30:00Z",
                "2025-01-01T01:00:00Z"
            ],
            utc=True
        ),
        "consumption_mw": [
            8000.0,
            8400.0,
            9000.0
        ]
    })

    result = aggregate_energy(df)

    # L'heure incomplète doit être supprimée
    assert len(result) == 1

    assert result["consumption_mw"].iloc[0] == 8200.0

    assert result["measurements"].iloc[0] == 2


# ==========================================
# Test 5 : rejet des doublons RTE
# ==========================================

def test_aggregate_energy_reject_duplicates():

    df = pd.DataFrame({
        "region_code": [11, 11],
        "region": ["Île-de-France"] * 2,
        "timestamp_utc": pd.to_datetime(
            [
                "2025-01-01T00:00:00Z",
                "2025-01-01T00:00:00Z"
            ],
            utc=True
        ),
        "consumption_mw": [8000.0, 8400.0]
    })

    with pytest.raises(ValueError):

        aggregate_energy(df)


# ==========================================
# Test 6 : jointure météo et énergie
# ==========================================

def test_merge_weather_energy():

    weather = pd.DataFrame({
        "region": [
            "Île-de-France",
            "Hauts-de-France"
        ],
        "timestamp_utc": pd.to_datetime(
            [
                "2025-01-01T00:00:00Z",
                "2025-01-01T00:00:00Z"
            ],
            utc=True
        ),
        "temperature_2m": [5.0, 4.0]
    })

    energy = pd.DataFrame({
        "region": ["Île-de-France"],
        "timestamp_utc": pd.to_datetime(
            ["2025-01-01T00:00:00Z"],
            utc=True
        ),
        "consumption_mw": [8200.0]
    })

    result = merge_weather_energy(
        weather, energy
    )

    assert len(result) == 1

    assert result["region"].iloc[0] == "Île-de-France"

    assert result["temperature_2m"].iloc[0] == 5.0

    assert result["consumption_mw"].iloc[0] == 8200.0


# ==========================================
# Test 7 : variables temporelles
# ==========================================

def test_add_time_features():

    df = pd.DataFrame({
        "timestamp_utc": pd.to_datetime(
            ["2025-01-03T23:00:00Z"],
            utc=True
        )
    })

    result = add_time_features(df)

    # En France : samedi 4 janvier à minuit
    assert result["hour"].iloc[0] == 0

    assert result["day_of_week"].iloc[0] == 5

    assert result["month"].iloc[0] == 1

    assert result["is_weekend"].iloc[0] == 1