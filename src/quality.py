import json
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
import great_expectations as gx

from great_expectations import expectations as gxe


# ==========================================
# Configuration des chemins
# ==========================================

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "raw"
PRIVATE_DIR = ROOT_DIR / "data" / "private"
REPORTS_DIR = ROOT_DIR / "reports"


# ==========================================
# Règles de qualité météo
# ==========================================

def weather_expectations():

    return [
        gxe.ExpectTableRowCountToBeBetween(
            min_value=1
        ),

        gxe.ExpectColumnValuesToNotBeNull(
            column="temperature_2m"
        ),

        gxe.ExpectColumnValuesToNotBeNull(
            column="relative_humidity_2m"
        ),

        gxe.ExpectColumnValuesToBeBetween(
            column="relative_humidity_2m",
            min_value=0,
            max_value=100
        ),

        gxe.ExpectColumnValuesToBeBetween(
            column="precipitation",
            min_value=0
        ),

        gxe.ExpectColumnValuesToBeBetween(
            column="wind_speed_10m",
            min_value=0
        ),

        gxe.ExpectColumnValuesToBeBetween(
            column="shortwave_radiation",
            min_value=0
        ),

        gxe.ExpectColumnValuesToNotBeNull(
            column="time"
        ),

        gxe.ExpectColumnValuesToNotBeNull(
            column="city"
        ),

        gxe.ExpectCompoundColumnsToBeUnique(
            column_list=["city", "time"]
        )
    ]


# ==========================================
# Règles de qualité énergie
# ==========================================

def energy_expectations():

    return [
        gxe.ExpectTableRowCountToBeBetween(
            min_value=1
        ),

        gxe.ExpectColumnValuesToNotBeNull(
            column="Consommation (MW)"
        ),

        gxe.ExpectColumnValuesToBeBetween(
            column="Consommation (MW)",
            min_value=0,
            strict_min=True
        ),

        gxe.ExpectColumnValuesToNotBeNull(
            column="Code INSEE région"
        ),

        gxe.ExpectColumnValuesToNotBeNull(
            column="timestamp_utc"
        ),

        gxe.ExpectCompoundColumnsToBeUnique(
            column_list=[
                "Code INSEE région",
                "timestamp_utc"
            ]
        )
    ]


# ==========================================
# Règles de qualité compteurs
# ==========================================

def meters_expectations():

    return [
        gxe.ExpectTableRowCountToBeBetween(
            min_value=1
        ),

        gxe.ExpectColumnValuesToNotBeNull(
            column="compteur_id"
        ),

        gxe.ExpectColumnValuesToNotBeNull(
            column="date"
        ),

        gxe.ExpectColumnValuesToNotBeNull(
            column="conso_kwh"
        ),

        gxe.ExpectColumnValuesToBeBetween(
            column="conso_kwh",
            min_value=0
        ),

        gxe.ExpectColumnValuesToNotBeInSet(
            column="conso_kwh",
            value_set=[9999]
        ),

        gxe.ExpectCompoundColumnsToBeUnique(
            column_list=[
                "compteur_id",
                "date"
            ]
        )
    ]


# ==========================================
# Fonction générique de validation
# ==========================================

def validate_dataset(df, name, rules):

    # Création d'un contexte temporaire
    context = gx.get_context(mode="ephemeral")

    # Configuration de la source Pandas
    source = context.data_sources.add_pandas(
        name=f"{name}_source"
    )

    # Création de l'asset
    asset = source.add_dataframe_asset(
        name=f"{name}_asset"
    )

    # Définition du lot de données
    batch = asset.add_batch_definition_whole_dataframe(
        name=f"{name}_batch"
    )

    # Création de la suite de règles
    suite = context.suites.add(
        gx.ExpectationSuite(name=f"{name}_suite")
    )

    # Ajout des règles
    for rule in rules:
        suite.add_expectation(rule)

    # Création de la validation
    validation = context.validation_definitions.add(
        gx.ValidationDefinition(
            name=f"{name}_validation",
            data=batch,
            suite=suite
        )
    )

    # Exécution des contrôles
    results = validation.run(
        batch_parameters={"dataframe": df},
        result_format={
            "result_format": "BASIC",
            "partial_unexpected_count": 0
        }
    )

    checks = []

    print(f"\n--- Contrôles : {name} ---")

    # Récupération des résultats et des règles associées
    for result in results.results:

        config = result.to_json_dict()["expectation_config"]

        kwargs = config["kwargs"]

        rule_name = config.get(
            "type",
            config.get("expectation_type")
        )

        status = "OK" if result.success else "ECHEC"

        unexpected_count = result.result.get(
            "unexpected_count"
        )

        checks.append({
            "rule": rule_name,
            "column": kwargs.get("column"),
            "columns": kwargs.get("column_list"),
            "success": bool(result.success),
            "unexpected_count": unexpected_count
        })

        target = kwargs.get(
            "column",
            kwargs.get("column_list", "")
        )

        print(
            f"{status} - {rule_name} - {target} "
            f"| Anomalies : {unexpected_count}"
        )

    # Résumé de la validation
    return {
        "dataset": name,
        "rows": len(df),
        "success": bool(results.success),
        "statistics": results.statistics,
        "checks": checks
    }


# ==========================================
# Exécution des contrôles
# ==========================================

def run_quality_checks():

    # Création du dossier des rapports
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    print("Démarrage des contrôles qualité")

    # Lecture des données météo
    weather = pd.read_parquet(
        RAW_DIR / "weather.parquet"
    )

    # Lecture des données énergétiques
    energy = pd.read_parquet(
        RAW_DIR / "energy.parquet"
    )

    # Normalisation des dates en UTC
    energy["timestamp_utc"] = pd.to_datetime(
        energy["Date - Heure"],
        format="ISO8601",
        utc=True,
        errors="coerce"
    )

    # Lecture limitée aux colonnes nécessaires
    # Aucun nom, prénom, email ou adresse n'est chargé
    meters = pd.read_parquet(
        PRIVATE_DIR / "meters.parquet",
        columns=[
            "compteur_id",
            "date",
            "conso_kwh"
        ]
    )

    # Normalisation des formats de dates
    meters["date"] = pd.to_datetime(
        meters["date"],
        format="mixed",
        dayfirst=True,
        errors="coerce"
    )

    # Validation des trois sources
    reports = [
        validate_dataset(
            weather,
            "weather",
            weather_expectations()
        ),

        validate_dataset(
            energy,
            "energy",
            energy_expectations()
        ),

        validate_dataset(
            meters,
            "meters",
            meters_expectations()
        )
    ]

    # Construction du rapport global
    report = {
        "execution_date": datetime.now(
            timezone.utc
        ).isoformat(),

        "datasets": reports,

        "global_success": all(
            item["success"] for item in reports
        )
    }

    # Sauvegarde du rapport JSON
    output = REPORTS_DIR / "quality_report.json"

    with output.open("w", encoding="utf-8") as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
            default=str
        )

    # Affichage du résumé global
    print("\n--- Résumé global ---")

    total_checks = 0
    total_success = 0

    for item in reports:

        statistics = item["statistics"]

        successful = statistics[
            "successful_expectations"
        ]

        evaluated = statistics[
            "evaluated_expectations"
        ]

        total_success += successful
        total_checks += evaluated

        percentage = (
            successful / evaluated * 100
            if evaluated else 0
        )

        print(
            f"{item['dataset']} : "
            f"{successful}/{evaluated} "
            f"contrôles réussis "
            f"({percentage:.2f} %)"
        )

    print(
        f"\nTotal : {total_success}/{total_checks} "
        "contrôles réussis"
    )

    print(f"\nRapport enregistré : {output}")

    return report


# ==========================================
# Point d'entrée
# ==========================================

if __name__ == "__main__":

    run_quality_checks()