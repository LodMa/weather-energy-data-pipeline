import time
import random
import csv
import errno

import pandas as pd

from src.logger import get_logger

from src.config import (
    ENERGY_INPUT_FILE,
    ENERGY_OUTPUT_FILE,
    ENERGY_COLUMNS,
    REGION_CODES,
    CHUNK_SIZE,
    START_DATE,
    END_DATE,
    MAX_RETRIES,
    BACKOFF_FACTOR
)


# Initialiser le logger
logger = get_logger("collect_energy")


def detect_separator(file_path):
    """
    Détecte automatiquement le séparateur
    utilisé dans le fichier CSV.
    """

    with open(
        file_path,
        mode="r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        header = file.readline()

        dialect = csv.Sniffer().sniff(
            header,
            delimiters=";,\t"
        )

        return dialect.delimiter


def read_energy_file() -> pd.DataFrame:
    """
    Lit le fichier RTE par lots et sélectionne
    les régions et la période souhaitées.
    """

    logger.info(
        f"Lecture du fichier : {ENERGY_INPUT_FILE}"
    )

    # Vérifier l'existence du fichier
    if not ENERGY_INPUT_FILE.is_file():

        raise FileNotFoundError(
            f"Fichier introuvable : {ENERGY_INPUT_FILE}"
        )

    # Détecter le séparateur
    separator = detect_separator(ENERGY_INPUT_FILE)

    logger.info(
        f"Séparateur détecté : {repr(separator)}"
    )

    # Définir les bornes temporelles en UTC
    start = pd.Timestamp(START_DATE, tz="UTC")

    end = (
        pd.Timestamp(END_DATE, tz="UTC")
        + pd.Timedelta(days=1)
    )

    all_data = []

    total_rows = 0
    selected_rows = 0

    # Lire uniquement les colonnes utiles par lots
    reader = pd.read_csv(
        ENERGY_INPUT_FILE,
        sep=separator,
        encoding="utf-8-sig",
        usecols=ENERGY_COLUMNS,
        chunksize=CHUNK_SIZE
    )

    with reader:

        for chunk_number, chunk in enumerate(
            reader,
            start=1
        ):

            total_rows += len(chunk)

            logger.info(
                f"Traitement du lot {chunk_number} : "
                f"{len(chunk)} lignes"
            )

            # Convertir les codes INSEE en nombres
            region_codes = pd.to_numeric(
                chunk["Code INSEE région"],
                errors="coerce"
            )

            # Filtrer les cinq régions étudiées
            chunk = chunk[
                region_codes.isin(REGION_CODES.keys())
            ].copy()

            # Conversion temporaire des dates en UTC
            timestamps = pd.to_datetime(
                chunk["Date - Heure"],
                format="ISO8601",
                utc=True,
                errors="raise"
            )

            # Vérifier les horodatages manquants
            if timestamps.isna().any():

                raise ValueError(
                    "Horodatages manquants "
                    "dans les données RTE"
                )

            # Filtrer la période sélectionnée
            mask = (
                (timestamps >= start)
                & (timestamps < end)
            )

            chunk = chunk.loc[mask].copy()

            selected_rows += len(chunk)

            # Conserver uniquement les lots non vides
            if not chunk.empty:

                all_data.append(chunk)

            logger.info(
                f"Lot {chunk_number} : "
                f"{len(chunk)} lignes conservées"
            )

    # Vérifier que la collecte contient des données
    if not all_data:

        raise ValueError(
            "Aucune donnée ne correspond "
            "aux régions et à la période sélectionnées."
        )

    # Concaténer les lots sélectionnés
    df_energy = pd.concat(
        all_data,
        ignore_index=True
    )

    logger.info(
        f"Nombre total de lignes lues : {total_rows}"
    )

    logger.info(
        f"Nombre de lignes sélectionnées : {selected_rows}"
    )

    return df_energy


def collect_energy_data() -> pd.DataFrame:
    """
    Collecte les données RTE avec gestion
    des erreurs temporaires de lecture.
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

            df_energy = read_energy_file()

            logger.info(
                f"Collecte RTE réussie : "
                f"{len(df_energy)} lignes, "
                f"{len(df_energy.columns)} colonnes"
            )

            return df_energy

        except OSError as error:

            # Ne pas relancer les erreurs permanentes
            if error.errno not in retryable_errors:

                logger.exception(
                    "Erreur de lecture non récupérable"
                )

                raise

            logger.warning(
                f"Erreur temporaire de lecture : {error}"
            )

            # Vérifier le nombre de tentatives
            if attempt == MAX_RETRIES:

                logger.exception(
                    "Nombre maximal de retries atteint"
                )

                raise RuntimeError(
                    "Échec définitif de la collecte RTE"
                ) from error

            # Backoff exponentiel et jitter
            delay = (
                BACKOFF_FACTOR ** (attempt + 1)
                + random.uniform(0, 1)
            )

            logger.warning(
                f"Retry {attempt + 1}/{MAX_RETRIES} "
                f"dans {delay:.2f} secondes"
            )

            time.sleep(delay)

        except Exception:

            logger.exception(
                "Erreur non récupérable "
                "pendant la collecte RTE"
            )

            raise


def save_energy_data(df: pd.DataFrame):
    """
    Enregistre les données RTE au format Parquet
    dans la zone brute.
    """

    output_path = ENERGY_OUTPUT_FILE

    # Créer le dossier de destination
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Créer un fichier temporaire
    temp_path = output_path.with_suffix(
        ".tmp.parquet"
    )

    logger.info(
        f"Sauvegarde des données dans {output_path}"
    )

    try:

        df.to_parquet(
            temp_path,
            engine="pyarrow",
            compression="snappy",
            index=False
        )

        # Remplacer le fichier final après succès
        temp_path.replace(output_path)

    except Exception:

        temp_path.unlink(missing_ok=True)

        logger.exception(
            "Échec de la sauvegarde Parquet"
        )

        raise

    logger.info("Sauvegarde Parquet réussie")

    logger.info(
        f"Taille du fichier : "
        f"{output_path.stat().st_size / 1024:.2f} Ko"
    )

    return output_path


def main():
    """
    Exécute le processus complet
    de collecte des données RTE.
    """

    logger.info("Démarrage du collecteur RTE")

    start_time = time.perf_counter()

    try:

        # Collecter les données
        df_energy = collect_energy_data()

        # Sauvegarder les données
        output_path = save_energy_data(df_energy)

        # Afficher les résultats
        print("\n--- Dimensions du dataset ---")
        print(df_energy.shape)

        print("\n--- Nombre de lignes par région ---")
        print(df_energy["Région"].value_counts())

        print("\n--- Valeurs manquantes ---")
        print(df_energy.isna().sum())

        print("\n--- Aperçu des données ---")
        print(df_energy.head().to_string())

        print("\n--- Fichier enregistré ---")
        print(output_path)

    except Exception:

        logger.exception(
            "Échec du collecteur RTE"
        )

        raise

    finally:

        duration = time.perf_counter() - start_time

        logger.info(
            f"Fin de l'exécution - "
            f"Durée : {duration:.2f} secondes"
        )


if __name__ == "__main__":
    main()