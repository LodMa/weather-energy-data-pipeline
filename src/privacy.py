import hashlib
import hmac
import os
import secrets
import tempfile
from pathlib import Path

import pandas as pd


# ==========================================
# Configuration des chemins
# ==========================================

ROOT_DIR = Path(__file__).resolve().parent.parent

PRIVATE_DIR = ROOT_DIR / "data" / "private"

INPUT_FILE = PRIVATE_DIR / "meters.parquet"

OUTPUT_FILE = PRIVATE_DIR / "meters_pseudonymized.parquet"

KEY_FILE = PRIVATE_DIR / "meter_hmac.key"


# Colonnes autorisées après pseudonymisation
SAFE_COLUMNS = [
    "compteur_pseudo",
    "chauffage",
    "date",
    "conso_kwh"
]


# ==========================================
# Gestion de la clé secrète
# ==========================================

def get_secret_key():

    PRIVATE_DIR.mkdir(
        parents=True,
        exist_ok=True,
        mode=0o700
    )

    # Génération de la clé lors du premier lancement
    if not KEY_FILE.exists():

        key = secrets.token_bytes(32)

        try:
            fd = os.open(
                KEY_FILE,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                0o600
            )

            with os.fdopen(fd, "wb") as file:
                file.write(key)

            print("Clé secrète générée")

        except FileExistsError:
            pass

    # Réutilisation de la clé existante
    key = KEY_FILE.read_bytes()

    if len(key) != 32:
        raise ValueError("Clé secrète invalide")

    os.chmod(KEY_FILE, 0o600)

    return key


# ==========================================
# Pseudonymisation d'un identifiant
# ==========================================

def pseudonymize_id(identifier, key):

    if pd.isna(identifier):
        return pd.NA

    return hmac.new(
        key,
        str(identifier).encode("utf-8"),
        hashlib.sha256
    ).hexdigest()


# ==========================================
# Protection des données personnelles
# ==========================================

def pseudonymize_meters(df, key):

    required_columns = [
        "compteur_id",
        "chauffage",
        "date",
        "conso_kwh"
    ]

    missing = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Colonnes obligatoires manquantes : {missing}"
        )

    # Création d'une copie des seules colonnes utiles
    result = df[required_columns].copy()

    # Génération des pseudonymes
    result["compteur_pseudo"] = result[
        "compteur_id"
    ].map(
        lambda value: pseudonymize_id(value, key)
    )

    # Conservation exclusive des colonnes autorisées
    result = result[SAFE_COLUMNS].copy()

    return result


# ==========================================
# Vérification de la confidentialité
# ==========================================

def validate_privacy(df):

    if set(df.columns) != set(SAFE_COLUMNS):

        raise ValueError(
            "Le fichier contient des colonnes non autorisées"
        )

    if df["compteur_pseudo"].isna().any():

        raise ValueError(
            "Des pseudonymes sont manquants"
        )

    valid_pseudonyms = df[
        "compteur_pseudo"
    ].str.fullmatch(
        r"[0-9a-f]{64}"
    )

    if not valid_pseudonyms.all():

        raise ValueError(
            "Format de pseudonyme invalide"
        )

    return True


# ==========================================
# Sauvegarde sécurisée
# ==========================================

def save_private_parquet(df, output_file):

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Fichier temporaire avec accès restreint
    with tempfile.NamedTemporaryFile(
        dir=output_file.parent,
        suffix=".parquet",
        delete=False
    ) as temp:

        temp_path = Path(temp.name)

    try:

        df.to_parquet(
            temp_path,
            index=False
        )

        os.chmod(temp_path, 0o600)

        # Remplacement du fichier de manière atomique
        os.replace(temp_path, output_file)

    finally:

        temp_path.unlink(missing_ok=True)


# ==========================================
# Exécution du traitement
# ==========================================

def run_privacy():

    print("Démarrage de la pseudonymisation")

    if not INPUT_FILE.exists():

        raise FileNotFoundError(
            f"Fichier introuvable : {INPUT_FILE}"
        )

    # Lecture des données originales
    df = pd.read_parquet(INPUT_FILE)

    print(f"Nombre de lignes initiales : {len(df)}")
    print(f"Nombre de colonnes initiales : {len(df.columns)}")

    # Récupération de la clé secrète
    key = get_secret_key()

    # Pseudonymisation et suppression des colonnes
    protected_df = pseudonymize_meters(df, key)

    # Vérification du résultat
    validate_privacy(protected_df)

    # Sauvegarde Parquet sécurisée
    save_private_parquet(
        protected_df,
        OUTPUT_FILE
    )

    print("\n--- Résultat de la pseudonymisation ---")

    print(
        f"Nombre de lignes finales : "
        f"{len(protected_df)}"
    )

    print(
        f"Nombre de colonnes finales : "
        f"{len(protected_df.columns)}"
    )

    print(
        f"Compteurs pseudonymisés uniques : "
        f"{protected_df['compteur_pseudo'].nunique()}"
    )

    print(
        "Colonnes conservées :",
        protected_df.columns.tolist()
    )

    print(
        "Validation de la confidentialité : OK"
    )

    print(f"Fichier enregistré : {OUTPUT_FILE}")

    return protected_df


# ==========================================
# Point d'entrée
# ==========================================

if __name__ == "__main__":

    run_privacy()