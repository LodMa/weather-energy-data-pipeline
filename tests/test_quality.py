import pandas as pd

from great_expectations import expectations as gxe

from src.quality import validate_dataset

from src.build_gold import gold_expectations


# ==========================================
# Test 1 : validation des données conformes
# ==========================================

def test_quality_valid_data():

    df = pd.DataFrame({
        "consumption": [100.0, 200.0, 300.0]
    })

    rules = [
        gxe.ExpectColumnValuesToNotBeNull(
            column="consumption"
        ),

        gxe.ExpectColumnValuesToBeBetween(
            column="consumption",
            min_value=0
        )
    ]

    report = validate_dataset(
        df,
        "test_valid_data",
        rules
    )

    assert report["success"] is True

    assert report["statistics"][
        "successful_expectations"
    ] == 2


# ==========================================
# Test 2 : détection des valeurs invalides
# ==========================================

def test_quality_invalid_data():

    df = pd.DataFrame({
        "consumption": [100.0, None, -50.0]
    })

    rules = [
        gxe.ExpectColumnValuesToNotBeNull(
            column="consumption"
        ),

        gxe.ExpectColumnValuesToBeBetween(
            column="consumption",
            min_value=0
        )
    ]

    report = validate_dataset(
        df,
        "test_invalid_data",
        rules
    )

    assert report["success"] is False

    assert report["statistics"][
        "unsuccessful_expectations"
    ] == 2

    checks = {
        item["rule"]: item
        for item in report["checks"]
    }

    assert checks[
        "expect_column_values_to_not_be_null"
    ]["unexpected_count"] == 1

    assert checks[
        "expect_column_values_to_be_between"
    ]["unexpected_count"] == 1


# ==========================================
# Test 3 : détection des doublons
# ==========================================

def test_quality_duplicate_detection():

    df = pd.DataFrame({
        "region": ["Paris", "Paris", "Lyon"],
        "timestamp": ["2025-01-01"] * 3,
        "consumption": [10.0, 20.0, None]
    })

    rules = [
        gxe.ExpectColumnValuesToNotBeNull(
            column="consumption"
        ),

        gxe.ExpectCompoundColumnsToBeUnique(
            column_list=["region", "timestamp"]
        )
    ]

    report = validate_dataset(
        df,
        "test_duplicate_data",
        rules
    )

    checks = {
        item["rule"]: item
        for item in report["checks"]
    }

    assert checks[
        "expect_column_values_to_not_be_null"
    ]["unexpected_count"] == 1

    assert checks[
        "expect_compound_columns_to_be_unique"
    ]["unexpected_count"] == 2


# ==========================================
# Test 4 : validation de la couche Gold
# ==========================================

def test_gold_quality():

    df = pd.DataFrame({
        "timestamp_utc": pd.to_datetime(
            ["2025-01-01T00:00:00Z"],
            utc=True
        ),
        "region_code": [11],
        "region": ["Île-de-France"],
        "city": ["Paris"],
        "temperature_2m": [5.0],
        "relative_humidity_2m": [80],
        "precipitation": [0.0],
        "wind_speed_10m": [10.0],
        "shortwave_radiation": [0.0],
        "consumption_mw": [8200.0],
        "measurements": [2],
        "hour": [1],
        "day_of_week": [2],
        "month": [1],
        "is_weekend": [0]
    })

    report = validate_dataset(
        df,
        "test_gold_data",
        gold_expectations()
    )

    assert report["success"] is True

    assert report["statistics"][
        "successful_expectations"
    ] == 22