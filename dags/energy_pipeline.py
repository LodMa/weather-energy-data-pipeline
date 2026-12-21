import os
import shlex

from pathlib import Path
from datetime import timedelta

import pendulum

from airflow.sdk import DAG
from airflow.providers.standard.operators.bash import BashOperator


# ==========================================
# Configuration du projet
# ==========================================

PROJECT_DIR = Path(
    os.environ.get(
        "WEATHER_ENERGY_PROJECT_DIR",
        str(Path(__file__).resolve().parents[1])
    )
)

PYTHON = PROJECT_DIR / ".venv" / "bin" / "python"


# ==========================================
# Paramètres par défaut
# ==========================================

default_args = {
    "owner": "data_engineering",
    "retries": 1,
    "retry_delay": timedelta(minutes=1),
    "execution_timeout": timedelta(minutes=20)
}


# ==========================================
# Définition du DAG
# ==========================================

with DAG(
    dag_id="weather_energy_pipeline",

    description=(
        "Pipeline de collecte, qualité, "
        "confidentialité et transformation "
        "des données météo et énergie"
    ),

    default_args=default_args,

    start_date=pendulum.datetime(
        2025, 1, 1, tz="UTC"
    ),

    schedule=None,

    catchup=False,

    max_active_runs=1,

    tags=[
        "data-engineering",
        "weather",
        "energy",
        "nexa"
    ]

) as dag:

    # ======================================
    # Fonction générique de création de tâche
    # ======================================

    def create_task(task_id, module):

        return BashOperator(
            task_id=task_id,

            bash_command=(
                f"{shlex.quote(str(PYTHON))} "
                f"-m {module}"
            ),

            cwd=str(PROJECT_DIR),

            do_xcom_push=False,

            skip_on_exit_code=None
        )


    # ======================================
    # Collecte des données
    # ======================================

    collect_weather = create_task(
        "collect_weather",
        "src.collect_weather"
    )

    collect_energy = create_task(
        "collect_energy",
        "src.collect_energy"
    )

    collect_meters = create_task(
        "collect_meters",
        "src.collect_meters"
    )


    # ======================================
    # Contrôles de qualité
    # ======================================

    quality_checks = create_task(
        "quality_checks",
        "src.quality"
    )


    # ======================================
    # Protection des données personnelles
    # ======================================

    privacy = create_task(
        "pseudonymize_meters",
        "src.privacy"
    )


    # ======================================
    # Transformation Silver
    # ======================================

    silver = create_task(
        "transform_silver",
        "src.transform"
    )


    # ======================================
    # Construction Gold
    # ======================================

    gold = create_task(
        "build_gold",
        "src.build_gold"
    )


    # ======================================
    # Dépendances entre les tâches
    # ======================================

    [
        collect_weather,
        collect_energy,
        collect_meters
    ] >> quality_checks

    quality_checks >> privacy >> silver >> gold