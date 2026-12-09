import time
import random
import errno
import os
import tempfile

import pandas as pd

from src.logger import get_logger

from src.config import (
    METERS_INPUT_FILE,
    METERS_OUTPUT_FILE,
    METERS_COLUMNS,
    METERS_DTYPES,
    MAX_RETRIES,
    BACKOFF_FACTOR
)


# Initialisation du logger
logger = get_logger("collect_meters")


def read_meters_file() -> pd.DataFrame:
    """
    Lit le fichier CSV des compteurs individuels
    et vérifie sa structure.
    """

    logger.info(
        "Lecture du fichier des compteurs individuels"
    )

    # Vérifier l'existence du fichier
    if not METERS_INPUT_FILE.is_file():
        raise FileNotFoundError(
            "Fichier des compteurs introuvable"
        )

    # Lire les données
    df = pd.read_csv(
        METERS_INPUT_FILE,
        sep=",",
        encoding="utf-8-sig",
        dtype=METERS_DTYPES
    )

    # Vérifier les colonnes attendues
    missing_columns = set(METERS_COLUMNS) - set(df.columns)

    if missing_columns:
        raise ValueError(
            "Colonnes obligatoires manquantes"
        )

    unexpected_columns = set(df.columns) - set(METERS_COLUMNS)

    if unexpected_columns:
        raise ValueError(
            "Colonnes inattendues dans le fichier"
        )

    # Vérifier que le fichier contient des données
    if df.empty:
        raise ValueError(
            "Le fichier des compteurs est vide"
        )

    # Respecter l'ordre des colonnes
    df = df[METERS_COLUMNS].copy()

    logger.info(
        f"Lecture réussie : {len(df)} lignes, "
        f"{len(df.columns)} colonnes"
    )

    return df


def collect_meters_data() -> pd.DataFrame:
    """
    Collecte les données avec gestion des erreurs
    temporaires et retries.
    """

    retryable_errors = {
        errno.EAGAIN,
        errno.EBUSY,
        errno.EINTR,
        errno.ETIMEDOUT
    }

    for attempt in range(MAX_RETRIES + 1):

        try:

            logger.info(
                f"Tentative de collecte "
                f"{attempt + 1}/{MAX_RETRIES + 1}"
            )

            df = read_meters_file()

            logger.info(
                "Collecte des compteurs réussie"
            )

            return df

        except OSError as error:

            # Ne pas relancer les erreurs permanentes
            if error.errno not in retryable_errors:

                logger.error(
                    "Erreur permanente de lecture : %s",
                    type(error).__name__
                )

                raise RuntimeError(
                    "Erreur permanente de lecture des compteurs"
                ) from None

            # Vérifier le nombre de tentatives
            if attempt == MAX_RETRIES:

                logger.error(
                    "Nombre maximal de retries atteint"
                )

                raise RuntimeError(
                    "Échec définitif de la collecte"
                ) from None

            # Backoff exponentiel et jitter
            delay = (
                BACKOFF_FACTOR ** (attempt + 1)
                + random.uniform(0, 1)
            )

            logger.warning(
                f"Erreur temporaire. "
                f"Nouvelle tentative dans {delay:.2f} secondes"
            )

            time.sleep(delay)

        except Exception as error:

            # Ne pas journaliser le contenu de l'erreur :
            # celui-ci pourrait contenir des données personnelles.
            logger.error(
                "Erreur de collecte : %s",
                type(error).__name__
            )

            raise RuntimeError(
                "Collecte des compteurs impossible"
            ) from None


def save_meters_data(df: pd.DataFrame):
    """
    Sauvegarde les données Parquet dans
    une zone confidentielle.
    """

    output_path = METERS_OUTPUT_FILE

    # Créer et sécuriser le dossier de destination
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
        mode=0o700
    )

    output_path.parent.chmod(0o700)

    temp_path = None

    try:

        # Créer un fichier temporaire sécurisé
        fd, temp_name = tempfile.mkstemp(
            suffix=".parquet",
            dir=output_path.parent
        )

        os.close(fd)

        temp_path = output_path.parent / os.path.basename(
            temp_name
        )

        temp_path.chmod(0o600)

        # Écrire les données au format Parquet
        df.to_parquet(
            temp_path,
            engine="pyarrow",
            compression="snappy",
            index=False
        )

        # Vérifier les permissions avant publication
        temp_path.chmod(0o600)

        # Remplacement atomique du fichier final
        temp_path.replace(output_path)

        logger.info(
            "Sauvegarde confidentielle réussie"
        )

        logger.info(
            f"Taille du fichier : "
            f"{output_path.stat().st_size / 1024:.2f} Ko"
        )

        return output_path

    except Exception as error:

        if temp_path is not None:
            temp_path.unlink(missing_ok=True)

        logger.error(
            "Erreur de sauvegarde : %s",
            type(error).__name__
        )

        raise RuntimeError(
            "Sauvegarde des compteurs impossible"
        ) from None


def main():
    """
    Exécute la collecte complète des compteurs.
    """

    logger.info(
        "Démarrage du collecteur des compteurs"
    )

    start_time = time.perf_counter()

    try:

        # Collecter les données
        df = collect_meters_data()

        # Sauvegarder les données
        output_path = save_meters_data(df)

        # Afficher uniquement des statistiques globales
        print("\n--- Dimensions ---")
        print(df.shape)

        print("\n--- Nombre de compteurs uniques ---")
        print(df["compteur_id"].nunique())

        print("\n--- Valeurs manquantes ---")
        print(df.isna().sum())

        print("\n--- Doublons complets ---")
        print(df.duplicated().sum())

        print("\n--- Fichier enregistré ---")
        print(output_path)

    except Exception as error:

        logger.error(
            "Échec du collecteur : %s",
            type(error).__name__
        )

        raise RuntimeError(
            "Échec du pipeline de collecte des compteurs"
        ) from None

    finally:

        duration = time.perf_counter() - start_time

        logger.info(
            f"Fin de l'exécution - "
            f"Durée : {duration:.2f} secondes"
        )


if __name__ == "__main__":
    main()