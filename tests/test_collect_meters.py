import errno
import stat

import pandas as pd
import pytest

from src import collect_meters as meters


@pytest.fixture
def sample_meters_data():
    """
    Crée un petit dataset fictif pour les tests.
    """

    return pd.DataFrame(
        [
            [
                "00123456789012",
                "Martin",
                "Sophie",
                "12 rue Exemple",
                "06000",
                "Nice",
                "sophie@example.com",
                "0600000000",
                "électrique",
                "2025-01-01",
                15.5
            ],
            [
                "00123456789012",
                "Martin",
                "Sophie",
                "12 rue Exemple",
                "06000",
                "Nice",
                "sophie@example.com",
                "0600000000",
                "électrique",
                "2025-01-02",
                float("nan")
            ],
            [
                "00234567890123",
                "Dupont",
                "Paul",
                "20 rue Exemple",
                "75001",
                "Paris",
                "paul@example.com",
                "0700000000",
                "gaz",
                "03/01/2025",
                -1.0
            ]
        ],
        columns=meters.METERS_COLUMNS
    ).astype(meters.METERS_DTYPES)


@pytest.fixture
def sample_csv(
    tmp_path,
    monkeypatch,
    sample_meters_data
):
    """
    Crée un fichier CSV temporaire.
    """

    file_path = tmp_path / "meters_test.csv"

    sample_meters_data.to_csv(
        file_path,
        index=False
    )

    monkeypatch.setattr(
        meters,
        "METERS_INPUT_FILE",
        file_path
    )

    return file_path


def test_read_meters_file(sample_csv):
    """
    Vérifie la lecture du fichier CSV.
    """

    result = meters.read_meters_file()

    assert result.shape == (3, 11)

    assert list(result.columns) == meters.METERS_COLUMNS


def test_preserve_leading_zeros(sample_csv):
    """
    Vérifie la conservation des zéros initiaux.
    """

    result = meters.read_meters_file()

    assert result.iloc[0]["compteur_id"] == "00123456789012"

    assert result.iloc[0]["code_postal"] == "06000"

    assert result.iloc[0]["telephone"] == "0600000000"


def test_file_not_found(tmp_path, monkeypatch):
    """
    Vérifie la gestion d'un fichier inexistant.
    """

    monkeypatch.setattr(
        meters,
        "METERS_INPUT_FILE",
        tmp_path / "missing.csv"
    )

    with pytest.raises(FileNotFoundError):

        meters.read_meters_file()


def test_missing_columns(
    sample_csv,
    sample_meters_data
):
    """
    Vérifie le rejet d'un fichier incomplet.
    """

    df = sample_meters_data.drop(
        columns=["conso_kwh"]
    )

    df.to_csv(sample_csv, index=False)

    with pytest.raises(
        ValueError,
        match="Colonnes obligatoires manquantes"
    ):

        meters.read_meters_file()


def test_unexpected_columns(
    sample_csv,
    sample_meters_data
):
    """
    Vérifie le rejet d'une colonne inattendue.
    """

    df = sample_meters_data.copy()

    df["extra_column"] = "test"

    df.to_csv(sample_csv, index=False)

    with pytest.raises(
        ValueError,
        match="Colonnes inattendues"
    ):

        meters.read_meters_file()


def test_empty_file(
    sample_csv,
    sample_meters_data
):
    """
    Vérifie le rejet d'un CSV sans observations.
    """

    sample_meters_data.iloc[0:0].to_csv(
        sample_csv,
        index=False
    )

    with pytest.raises(
        ValueError,
        match="Le fichier des compteurs est vide"
    ):

        meters.read_meters_file()


def test_retry_success(
    monkeypatch,
    sample_meters_data
):
    """
    Simule une erreur temporaire suivie d'un succès.
    """

    attempts = []

    def fake_read():

        attempts.append(1)

        if len(attempts) == 1:

            raise OSError(
                errno.EBUSY,
                "Fichier occupé"
            )

        return sample_meters_data

    monkeypatch.setattr(
        meters,
        "read_meters_file",
        fake_read
    )

    monkeypatch.setattr(
        meters.time,
        "sleep",
        lambda delay: None
    )

    result = meters.collect_meters_data()

    assert len(attempts) == 2

    assert len(result) == 3


def test_retry_exhausted(monkeypatch):
    """
    Vérifie l'arrêt après épuisement des retries.
    """

    attempts = []

    def fake_read():

        attempts.append(1)

        raise OSError(
            errno.EBUSY,
            "Fichier toujours occupé"
        )

    monkeypatch.setattr(
        meters,
        "read_meters_file",
        fake_read
    )

    monkeypatch.setattr(
        meters.time,
        "sleep",
        lambda delay: None
    )

    with pytest.raises(RuntimeError):

        meters.collect_meters_data()

    assert len(attempts) == meters.MAX_RETRIES + 1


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
        meters,
        "read_meters_file",
        fake_read
    )

    with pytest.raises(RuntimeError):

        meters.collect_meters_data()

    assert len(attempts) == 1


def test_save_meters_data(
    tmp_path,
    monkeypatch,
    sample_meters_data
):
    """
    Vérifie la sauvegarde et la relecture Parquet.
    """

    output_path = (
        tmp_path / "private" / "meters.parquet"
    )

    monkeypatch.setattr(
        meters,
        "METERS_OUTPUT_FILE",
        output_path
    )

    result_path = meters.save_meters_data(
        sample_meters_data
    )

    assert result_path == output_path

    assert output_path.exists()

    result = pd.read_parquet(output_path)

    pd.testing.assert_frame_equal(
        result,
        sample_meters_data
    )

    # Aucun fichier temporaire ne doit rester
    assert list(output_path.parent.iterdir()) == [
        output_path
    ]


def test_secure_permissions(
    tmp_path,
    monkeypatch,
    sample_meters_data
):
    """
    Vérifie les permissions Linux du dossier
    et du fichier confidentiel.
    """

    output_path = (
        tmp_path / "private" / "meters.parquet"
    )

    monkeypatch.setattr(
        meters,
        "METERS_OUTPUT_FILE",
        output_path
    )

    meters.save_meters_data(sample_meters_data)

    file_permissions = stat.S_IMODE(
        output_path.stat().st_mode
    )

    directory_permissions = stat.S_IMODE(
        output_path.parent.stat().st_mode
    )

    assert file_permissions == 0o600

    assert directory_permissions == 0o700


def test_no_personal_data_in_logs(monkeypatch):
    """
    Vérifie qu'une exception contenant une donnée
    personnelle ne la divulgue pas dans les logs.
    """

    personal_value = "client-confidentiel@example.com"

    messages = []

    def fake_read():

        raise ValueError(personal_value)

    def fake_log(message, *args, **kwargs):

        if args:
            message = message % args

        messages.append(message)

    monkeypatch.setattr(
        meters,
        "read_meters_file",
        fake_read
    )

    monkeypatch.setattr(
        meters.logger,
        "error",
        fake_log
    )

    with pytest.raises(RuntimeError) as error:

        meters.collect_meters_data()

    assert messages

    assert personal_value not in " ".join(messages)

    assert personal_value not in str(error.value)


def test_preserve_raw_anomalies(
    sample_csv,
    sample_meters_data
):
    """
    Vérifie que les anomalies sont conservées
    pendant la collecte Bronze.
    """

    raw_data = pd.concat(
        [
            sample_meters_data,
            sample_meters_data.iloc[[0]]
        ],
        ignore_index=True
    )

    raw_data.to_csv(sample_csv, index=False)

    result = meters.read_meters_file()

    assert len(result) == 4

    assert result["conso_kwh"].isna().sum() == 1

    assert (result["conso_kwh"] < 0).sum() == 1

    assert result.duplicated().sum() == 1

    assert "03/01/2025" in result["date"].values