import errno

import pandas as pd
import pytest

from src import collect_energy as energy


@pytest.fixture
def sample_energy_data():
    """
    Crée un petit dataset RTE fictif.
    """

    return pd.DataFrame(
        [
            [
                11,
                "Île-de-France",
                "Données définitives",
                "2025-01-01",
                "01:00",
                "2025-01-01T01:00:00+01:00",
                8500
            ],
            [
                84,
                "Auvergne-Rhône-Alpes",
                "Données définitives",
                "2025-06-01",
                "14:00",
                "2025-06-01T14:00:00+02:00",
                7200
            ],
            [
                76,
                "Occitanie",
                "Données définitives",
                "2025-01-01",
                "01:00",
                "2025-01-01T01:00:00+01:00",
                4500
            ],
            [
                11,
                "Île-de-France",
                "Données consolidées",
                "2026-01-01",
                "00:30",
                "2026-01-01T00:30:00+01:00",
                9000
            ],
            [
                11,
                "Île-de-France",
                "Données consolidées",
                "2026-01-01",
                "01:00",
                "2026-01-01T01:00:00+01:00",
                8800
            ]
        ],
        columns=energy.ENERGY_COLUMNS
    )


@pytest.fixture
def sample_csv(
    tmp_path,
    monkeypatch,
    sample_energy_data
):
    """
    Crée un fichier CSV temporaire
    et configure le collecteur pour l'utiliser.
    """

    file_path = tmp_path / "rte_test.csv"

    sample_energy_data.to_csv(
        file_path,
        sep=";",
        index=False
    )

    monkeypatch.setattr(
        energy,
        "ENERGY_INPUT_FILE",
        file_path
    )

    monkeypatch.setattr(
        energy,
        "START_DATE",
        "2025-01-01"
    )

    monkeypatch.setattr(
        energy,
        "END_DATE",
        "2025-12-31"
    )

    # Forcer la lecture en plusieurs lots
    monkeypatch.setattr(
        energy,
        "CHUNK_SIZE",
        2
    )

    return file_path


def test_detect_separator(sample_csv):
    """
    Vérifie la détection du séparateur CSV.
    """

    separator = energy.detect_separator(sample_csv)

    assert separator == ";"


def test_read_energy_file(sample_csv):
    """
    Vérifie le filtrage des régions
    et de la période en UTC.
    """

    result = energy.read_energy_file()

    assert len(result) == 3

    assert len(result.columns) == 7

    assert set(result["Code INSEE région"]) == {
        11,
        84
    }

    assert 9000 in result["Consommation (MW)"].values

    assert 8800 not in result["Consommation (MW)"].values

    assert 4500 not in result["Consommation (MW)"].values


def test_file_not_found(tmp_path, monkeypatch):
    """
    Vérifie la gestion d'un fichier inexistant.
    """

    monkeypatch.setattr(
        energy,
        "ENERGY_INPUT_FILE",
        tmp_path / "missing.csv"
    )

    with pytest.raises(FileNotFoundError):

        energy.read_energy_file()


def test_no_matching_data(sample_csv, monkeypatch):
    """
    Vérifie le comportement lorsque
    aucune donnée ne correspond à la période.
    """

    monkeypatch.setattr(
        energy,
        "START_DATE",
        "2030-01-01"
    )

    monkeypatch.setattr(
        energy,
        "END_DATE",
        "2030-12-31"
    )

    with pytest.raises(ValueError):

        energy.read_energy_file()


def test_retry_success(
    monkeypatch,
    sample_energy_data
):
    """
    Simule une erreur temporaire
    suivie d'une collecte réussie.
    """

    attempts = []

    def fake_read():

        attempts.append(1)

        if len(attempts) == 1:

            raise OSError(
                errno.EBUSY,
                "Fichier temporairement occupé"
            )

        return sample_energy_data

    monkeypatch.setattr(
        energy,
        "read_energy_file",
        fake_read
    )

    monkeypatch.setattr(
        energy.time,
        "sleep",
        lambda delay: None
    )

    result = energy.collect_energy_data()

    assert len(attempts) == 2

    assert len(result) == len(sample_energy_data)


def test_retry_exhausted(monkeypatch):
    """
    Vérifie l'échec après épuisement
    du nombre maximal de retries.
    """

    attempts = []

    def fake_read():

        attempts.append(1)

        raise OSError(
            errno.EBUSY,
            "Fichier toujours occupé"
        )

    monkeypatch.setattr(
        energy,
        "read_energy_file",
        fake_read
    )

    monkeypatch.setattr(
        energy.time,
        "sleep",
        lambda delay: None
    )

    with pytest.raises(RuntimeError):

        energy.collect_energy_data()

    assert len(attempts) == energy.MAX_RETRIES + 1


def test_permanent_error_no_retry(monkeypatch):
    """
    Vérifie qu'une erreur permanente
    ne déclenche pas de retry.
    """

    attempts = []

    def fake_read():

        attempts.append(1)

        raise PermissionError(
            errno.EACCES,
            "Permission refusée"
        )

    monkeypatch.setattr(
        energy,
        "read_energy_file",
        fake_read
    )

    with pytest.raises(PermissionError):

        energy.collect_energy_data()

    assert len(attempts) == 1


def test_save_energy_data(
    tmp_path,
    monkeypatch,
    sample_energy_data
):
    """
    Vérifie la sauvegarde et la relecture
    du fichier Parquet.
    """

    output_path = tmp_path / "energy.parquet"

    monkeypatch.setattr(
        energy,
        "ENERGY_OUTPUT_FILE",
        output_path
    )

    result_path = energy.save_energy_data(
        sample_energy_data
    )

    assert result_path == output_path

    assert output_path.exists()

    result = pd.read_parquet(output_path)

    pd.testing.assert_frame_equal(
        result,
        sample_energy_data
    )

    # Vérifier la suppression du fichier temporaire
    assert not output_path.with_suffix(
        ".tmp.parquet"
    ).exists()


def test_preserve_raw_anomalies(
    sample_csv,
    sample_energy_data
):
    """
    Vérifie que le collecteur conserve
    les anomalies dans la zone Bronze.
    """

    df = sample_energy_data.iloc[[0]].copy()

    duplicate = df.copy()

    duplicate["Consommation (MW)"] = float("nan")

    raw_data = pd.concat(
        [df, duplicate],
        ignore_index=True
    )

    raw_data.to_csv(
        sample_csv,
        sep=";",
        index=False
    )

    result = energy.read_energy_file()

    assert len(result) == 2

    assert result["Consommation (MW)"].isna().sum() == 1

    assert result.duplicated(
        subset=[
            "Code INSEE région",
            "Date - Heure"
        ]
    ).sum() == 1