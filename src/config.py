from pathlib import Path

# Chemins du projet
BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
SILVER_DIR = DATA_DIR / "silver"
GOLD_DIR = DATA_DIR / "gold"
LOG_DIR = BASE_DIR / "logs"
REPORT_DIR = BASE_DIR / "reports"

# Configuration de l'API Open-Meteo
WEATHER_API_URL = "https://archive-api.open-meteo.com/v1/archive"

# Période de collecte
START_DATE = "2025-01-01"
END_DATE = "2025-12-31"

# Fuseau horaire
TIMEZONE = "UTC"

# Villes et régions étudiées
CITIES = {
    "Paris": {
        "latitude": 48.8566,
        "longitude": 2.3522,
        "region": "Île-de-France"
    },
    "Lyon": {
        "latitude": 45.7640,
        "longitude": 4.8357,
        "region": "Auvergne-Rhône-Alpes"
    },
    "Marseille": {
        "latitude": 43.2965,
        "longitude": 5.3698,
        "region": "Provence-Alpes-Côte d'Azur"
    },
    "Bordeaux": {
        "latitude": 44.8378,
        "longitude": -0.5792,
        "region": "Nouvelle-Aquitaine"
    },
    "Lille": {
        "latitude": 50.6292,
        "longitude": 3.0573,
        "region": "Hauts-de-France"
    }
}

# Variables météorologiques
WEATHER_VARIABLES = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "shortwave_radiation"
]

# Configuration des requêtes HTTP
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
BACKOFF_FACTOR = 2