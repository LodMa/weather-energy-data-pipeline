import pandas as pd
import pytest

from src import privacy


# Clé fictive réservée aux tests
TEST_KEY = b"a" * 32


@pytest.fixture
def sample_meters():

    return pd.DataFrame({
        "compteur_id": ["00123", "00123", "00456"],
        "nom": ["Dupont", "Dupont", "Martin"],
        "prenom": ["Marie", "Marie", "Paul"],
        "adresse": ["Adresse A", "Adresse A", "Adresse B"],
        "email": ["a@example.com", "a@example.com", "b@example.com"],
        "telephone": ["0100000000"] * 3,
        "code_postal": ["75000"] * 3,
        "ville": ["Paris"] * 3,
        "chauffage": ["gaz", "gaz", "électrique"],
        "date": ["2025-01-01", "2025-01-02", "2025-01-01"],
        "conso_kwh": [12.5, 13.0, 18.2]
    })


# Test 1 : stabilité du pseudonyme
def test_pseudonymize_id_stability():

    first = privacy.pseudonymize_id(
        "00123", TEST_KEY
    )

    second = privacy.pseudonymize_id(
        "00123", TEST_KEY
    )

    assert first == second

    assert len(first) == 64


# Test 2 : identifiants différents
def test_different_identifiers():

    first = privacy.pseudonymize_id(
        "00123", TEST_KEY
    )

    second = privacy.pseudonymize_id(
        "00456", TEST_KEY
    )

    assert first != second


# Test 3 : clés différentes
def test_different_keys():

    first = privacy.pseudonymize_id(
        "00123", b"a" * 32
    )

    second = privacy.pseudonymize_id(
        "00123", b"b" * 32
    )

    assert first != second


# Test 4 : suppression des données personnelles
def test_personal_columns_removed(sample_meters):

    result = privacy.pseudonymize_meters(
        sample_meters, TEST_KEY
    )

    assert result.columns.tolist() == [
        "compteur_pseudo",
        "chauffage",
        "date",
        "conso_kwh"
    ]

    assert len(result) == len(sample_meters)

    assert result["compteur_pseudo"].nunique() == 2

    assert result["conso_kwh"].tolist() == [
        12.5, 13.0, 18.2
    ]


# Test 5 : validation de la confidentialité
def test_validate_privacy(sample_meters):

    result = privacy.pseudonymize_meters(
        sample_meters, TEST_KEY
    )

    assert privacy.validate_privacy(result) is True


# Test 6 : rejet des colonnes personnelles
def test_reject_personal_columns(sample_meters):

    result = privacy.pseudonymize_meters(
        sample_meters, TEST_KEY
    )

    result["nom"] = "Nom fictif"

    with pytest.raises(ValueError):

        privacy.validate_privacy(result)


# Test 7 : génération et conservation de la clé
def test_secret_key(monkeypatch, tmp_path):

    key_path = tmp_path / "test.key"

    monkeypatch.setattr(
        privacy, "PRIVATE_DIR", tmp_path
    )

    monkeypatch.setattr(
        privacy, "KEY_FILE", key_path
    )

    first = privacy.get_secret_key()

    second = privacy.get_secret_key()

    assert first == second

    assert len(first) == 32

    assert key_path.exists()

    assert key_path.stat().st_mode & 0o777 == 0o600


# Test 8 : sauvegarde privée du fichier Parquet
def test_private_parquet(sample_meters, tmp_path):

    result = privacy.pseudonymize_meters(
        sample_meters, TEST_KEY
    )

    output = tmp_path / "meters.parquet"

    privacy.save_private_parquet(
        result, output
    )

    assert output.exists()

    assert output.stat().st_mode & 0o777 == 0o600

    saved = pd.read_parquet(output)

    pd.testing.assert_frame_equal(
        result, saved
    )