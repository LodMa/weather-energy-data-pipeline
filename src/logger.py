import logging

from src.config import LOG_DIR


def get_logger(name: str) -> logging.Logger:
    """
    Configure un logger permettant d'afficher les logs
    dans le terminal et de les enregistrer dans un fichier.
    """

    # Créer le dossier logs s'il n'existe pas
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    # Créer le logger
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    # Éviter la propagation et la duplication des logs
    logger.propagate = False

    if logger.handlers:
        return logger

    # Format des messages
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Enregistrement dans un fichier
    file_handler = logging.FileHandler(
        LOG_DIR / f"{name}.log",
        mode="a",
        encoding="utf-8"
    )

    file_handler.setFormatter(formatter)

    # Affichage dans le terminal
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    # Ajouter les deux handlers
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger