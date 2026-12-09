import time
import random

import requests
import pandas as pd

from src.logger import get_logger

from src.config import (
    WEATHER_API_URL,
    CITIES,
    WEATHER_VARIABLES,
    TIMEZONE,
    REQUEST_TIMEOUT,
    MAX_RETRIES,
    BACKOFF_FACTOR,
    START_DATE,
    END_DATE,
    RAW_DIR
)


# Initialiser le logger
logger = get_logger("collect_weather")


def request_with_retry(url: str, params: dict) -> requests.Response:
    """
    Envoie une requête HTTP avec gestion des erreurs
    et nouvelles tentatives en cas d'échec temporaire.
    """

    retry_status_codes = {429, 500, 502, 503, 504}

    for attempt in range(MAX_RETRIES + 1):

        try:
            logger.info(
                f"Requête HTTP - tentative "
                f"{attempt + 1}/{MAX_RETRIES + 1}"
            )

            response = requests.get(
                url,
                params=params,
                timeout=REQUEST_TIMEOUT
            )

            response.raise_for_status()

            logger.info(
                f"Requête réussie - HTTP {response.status_code}"
            )

            return response

        except requests.exceptions.HTTPError as error:

            last_error = error
            status_code = error.response.status_code

            # Ne pas réessayer les erreurs permanentes
            if status_code not in retry_status_codes:

                logger.error(
                    f"Erreur HTTP non récupérable : {status_code}"
                )

                raise

            logger.warning(
                f"Erreur HTTP temporaire : {status_code}"
            )

        except (
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError
        ) as error:

            last_error = error

            logger.warning(f"Erreur réseau : {error}")

        # Vérifier si toutes les tentatives ont échoué
        if attempt == MAX_RETRIES:

            logger.error(
                "Échec de la requête après toutes les tentatives."
            )

            raise RuntimeError(
                "Échec de la requête après toutes les tentatives."
            ) from last_error

        # Backoff exponentiel
        delay = BACKOFF_FACTOR ** (attempt + 1)

        # Ajouter un jitter
        delay += random.uniform(0, 1)

        # Respecter Retry-After si fourni en secondes
        if isinstance(last_error, requests.exceptions.HTTPError):

            retry_after = last_error.response.headers.get(
                "Retry-After"
            )

            if retry_after and retry_after.isdigit():
                delay = max(delay, int(retry_after))

        logger.warning(
            f"Retry {attempt + 1}/{MAX_RETRIES} "
            f"dans {delay:.2f} secondes."
        )

        time.sleep(delay)


def fetch_weather_data(
    city_name: str,
    start_date: str,
    end_date: str
) -> pd.DataFrame:
    """
    Récupère les données météorologiques horaires
    d'une ville sur une période donnée.
    """

    logger.info(
        f"Début de la collecte : {city_name} "
        f"du {start_date} au {end_date}"
    )

    try:

        # Récupérer les informations géographiques
        city = CITIES[city_name]

        # Construire les paramètres de la requête
        params = {
            "latitude": city["latitude"],
            "longitude": city["longitude"],
            "start_date": start_date,
            "end_date": end_date,
            "hourly": ",".join(WEATHER_VARIABLES),
            "timezone": TIMEZONE
        }

        # Envoyer la requête avec gestion des retries
        response = request_with_retry(
            WEATHER_API_URL,
            params
        )

        # Récupérer les données JSON
        data = response.json()

        # Convertir les données en DataFrame
        df = pd.DataFrame(data["hourly"])

        # Ajouter les informations géographiques
        df["city"] = city_name
        df["region"] = city["region"]

        logger.info(
            f"Collecte terminée pour {city_name} : "
            f"{len(df)} lignes, {len(df.columns)} colonnes."
        )

        return df

    except Exception:

        logger.exception(
            f"Échec de la collecte pour {city_name}"
        )

        raise


def collect_all_weather_data(
    start_date: str,
    end_date: str
) -> pd.DataFrame:
    """
    Collecte les données météorologiques de toutes
    les villes définies dans config.py.
    """

    logger.info(
        f"Début de la collecte des {len(CITIES)} villes."
    )

    all_data = []

    for city_name in CITIES:

        df_city = fetch_weather_data(
            city_name=city_name,
            start_date=start_date,
            end_date=end_date
        )

        all_data.append(df_city)

    # Fusionner les DataFrames
    df_weather = pd.concat(
        all_data,
        ignore_index=True
    )

    logger.info(
        f"Collecte globale terminée : "
        f"{len(df_weather)} lignes, "
        f"{len(df_weather.columns)} colonnes."
    )

    return df_weather


def save_weather_data(df: pd.DataFrame):
    """
    Enregistre les données météorologiques
    au format Parquet dans la zone brute.
    """

    # Créer le dossier si nécessaire
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # Définir le chemin de sortie
    output_path = RAW_DIR / "weather.parquet"

    # Fichier temporaire pour sécuriser l'écriture
    temp_path = RAW_DIR / "weather.tmp.parquet"

    logger.info(f"Sauvegarde des données dans {output_path}")

    try:

        # Enregistrer les données en Parquet
        df.to_parquet(
            temp_path,
            engine="pyarrow",
            compression="snappy",
            index=False
        )

        # Remplacer le fichier final après une écriture réussie
        temp_path.replace(output_path)

    except Exception:

        temp_path.unlink(missing_ok=True)

        logger.exception("Échec de la sauvegarde Parquet")

        raise

    logger.info("Sauvegarde Parquet réussie.")

    logger.info(
        f"Taille du fichier : "
        f"{output_path.stat().st_size / 1024:.2f} Ko"
    )

    return output_path


def main():
    """
    Exécute le processus complet de collecte
    et de sauvegarde des données météorologiques.
    """

    logger.info("Démarrage du collecteur météorologique")

    start_time = time.perf_counter()

    try:

        # Collecter toutes les villes
        df_weather = collect_all_weather_data(
            start_date=START_DATE,
            end_date=END_DATE
        )

        # Sauvegarder les données
        output_path = save_weather_data(df_weather)

        # Afficher un résumé
        print("\nDimensions du dataset :", df_weather.shape)

        print("\nNombre de lignes par ville :")
        print(df_weather["city"].value_counts())

        print("\nAperçu des données :")
        print(df_weather.head())

        print("\nFichier enregistré :", output_path)

    except Exception:

        logger.exception("Échec du collecteur météorologique")

        raise

    finally:

        duration = time.perf_counter() - start_time

        logger.info(
            f"Fin de l'exécution - Durée : "
            f"{duration:.2f} secondes"
        )


if __name__ == "__main__":
    main()