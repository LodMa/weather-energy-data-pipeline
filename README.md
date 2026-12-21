# Weather & Energy Data Pipeline

## 1. Présentation du projet

Ce projet a été réalisé dans le cadre du cours de
Data Engineering du Master 2 Data & IA de NEXA Digital School.

L'objectif est de construire un pipeline de données complet,
automatisé et reproductible permettant de préparer un jeu
de données destiné à la prévision de la consommation
électrique régionale à partir des conditions météorologiques.

Le projet couvre la collecte, les contrôles de qualité,
la confidentialité, les transformations, l'orchestration
et le versionnement des données.

Aucun modèle de Machine Learning n'est entraîné dans ce projet.

## 2. Sources de données

| Source | Format | Fréquence | Lignes collectées |
|---|---|---|---:|
| Open-Meteo | API REST / JSON | Horaire | 43 800 |
| RTE éCO2mix | CSV | 30 minutes | 87 600 |
| Compteurs fictifs | CSV / Faker | Journalière | 73 243 |

La période étudiée couvre l'année 2025.

Les cinq villes et régions sélectionnées sont :

| Ville | Région |
|---|---|
| Paris | Île-de-France |
| Lyon | Auvergne-Rhône-Alpes |
| Marseille | Provence-Alpes-Côte d'Azur |
| Bordeaux | Nouvelle-Aquitaine |
| Lille | Hauts-de-France |

## 3. Technologies utilisées

- Python 3.12
- Pandas
- Requests
- NumPy
- PyArrow
- Great Expectations 1.25.0
- Apache Airflow 3.4.0
- DVC 3.67.1
- Faker
- Pytest
- Git et GitHub
- Ubuntu / WSL2

## 4. Architecture du pipeline

```mermaid
flowchart TD
    A[API Open-Meteo] --> D[Zone Bronze]
    B[CSV RTE] --> D
    C[Compteurs fictifs] --> D
    D --> E[Contrôles Great Expectations]
    E --> F[Pseudonymisation]
    F --> G[Transformation Silver]
    G --> H[Construction Gold]
    H --> I[Validation finale]
    I --> J[Dataset Parquet final]
```

### Couche Bronze

Collecte et stockage des données sources au format Parquet,
avec gestion des erreurs, nouvelles tentatives et journalisation.

### Couche Silver

Nettoyage des données, suppression des doublons,
traitement des valeurs invalides et normalisation
des horodatages en UTC.

### Couche Gold

Agrégation horaire des mesures RTE et jointure avec
les données météorologiques par région et horodatage.

Ajout de variables temporelles : heure, jour de la semaine,
mois et indicateur de week-end.

## 5. Structure du projet

```text
weather-energy-data-pipeline/
├── dags/
│   └── energy_pipeline.py
├── scripts/
│   └── generer_brief_A_compteurs.py
├── src/
│   ├── __init__.py
│   ├── config.py
│   ├── logger.py
│   ├── collect_weather.py
│   ├── collect_energy.py
│   ├── collect_meters.py
│   ├── quality.py
│   ├── privacy.py
│   ├── transform.py
│   └── build_gold.py
├── tests/
├── reports/
│   ├── quality_report.json
│   └── gold_quality_report.json
├── data/                  # Données locales non publiées
├── .dvc/
├── .dvcignore
├── .gitignore
├── dvc.yaml
├── dvc.lock
├── requirements.txt
├── RGPD.md
├── CONTRIBUTIONS.md
└── README.md
```

## 6. Installation

### Prérequis

- Python 3.12
- Git
- Linux ou Windows avec WSL2 et Ubuntu
- Connexion Internet
- Espace disque disponible pour les données sources

### Cloner le dépôt

```bash
git clone https://github.com/LodMa/weather-energy-data-pipeline.git

cd weather-energy-data-pipeline
```

### Créer l'environnement virtuel

```bash
python3 -m venv .venv

source .venv/bin/activate

python -m pip install --upgrade pip

pip install -r requirements.txt
```

### Préparer les données sources

Créer le dossier nécessaire :

```bash
mkdir -p data/input
```

Télécharger le fichier CSV RTE éCO2mix régional depuis :

https://odre.opendatasoft.com/explore/dataset/eco2mix-regional-cons-def/

Placer le fichier téléchargé ici :

```text
data/input/rte_energy.csv
```

Générer les compteurs fictifs :

```bash
(umask 077; python scripts/generer_brief_A_compteurs.py \
  --compteurs 200 \
  --debut 2025-01-01 \
  --jours 365 \
  --graine 42 \
  --sortie data/input/compteurs_individuels.csv)
```

Les données météorologiques sont récupérées automatiquement
via l'API Open-Meteo.

## 7. Exécution manuelle du pipeline

### Collecte

```bash
python -m src.collect_weather
python -m src.collect_energy
python -m src.collect_meters
```

### Contrôles de qualité

```bash
python -m src.quality
```

### Protection des données personnelles

```bash
python -m src.privacy
```

### Transformation Silver

```bash
python -m src.transform
```

### Construction et validation Gold

```bash
python -m src.build_gold
```

Le dataset final est disponible dans :

```text
data/gold/weather_energy.parquet
```

## 8. Orchestration avec Apache Airflow

Airflow est installé dans un environnement virtuel distinct
pour éviter les conflits de dépendances avec le projet.

### Installation

Depuis un nouveau terminal Ubuntu :

```bash
python3 -m venv ~/venv_airflow

source ~/venv_airflow/bin/activate

pip install "apache-airflow==3.4.0" \
  apache-airflow-providers-standard \
  --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.4.0/constraints-3.12.txt"
```

### Configuration

Depuis le dossier du projet :

```bash
export WEATHER_ENERGY_PROJECT_DIR="$PWD"

export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"

export AIRFLOW__CORE__LOAD_EXAMPLES=False
```

### Vérification du DAG

```bash
airflow dags list --local

airflow dags list-import-errors --local
```

### Tester le pipeline

```bash
airflow dags test weather_energy_pipeline 2026-12-21
```

### Démarrer l'interface graphique

```bash
airflow standalone
```

L'interface est accessible sur :

http://localhost:8080

Le DAG contient sept tâches avec gestion des dépendances
et des nouvelles tentatives en cas d'échec.

Le déclenchement est manuel, car les données étudiées
correspondent à une période historique fixe.

## 9. Versionnement des données avec DVC

Le fichier dvc.yaml définit les sept étapes du pipeline.

Le fichier dvc.lock conserve les empreintes des dépendances
et des fichiers produits.

Dans l'environnement virtuel du projet :

```bash
source .venv/bin/activate

dvc dag

dvc repro

dvc status
```

DVC permet de réexécuter les étapes nécessaires sans
relancer systématiquement l'intégralité du pipeline.

Les données individuelles sont exclues du cache DVC.

Le cache est actuellement local. Aucun stockage distant
DVC n'a été configuré. Les fichiers sources doivent donc
être récupérés ou générés pour une nouvelle exécution.

Ne pas exécuter Airflow et DVC simultanément sur les mêmes
fichiers de sortie.

## 10. Qualité des données

Les contrôles sont réalisés avec Great Expectations.

### Résultats sur les données brutes

| Source | Contrôles réussis |
|---|---:|
| Météo | 10/10 |
| Énergie | 4/6 |
| Compteurs | 3/7 |
| Total | 17/23 |

Les anomalies détectées comprennent :

- 20 lignes RTE appartenant à des groupes de doublons.
- 5 consommations RTE manquantes.
- 486 lignes de compteurs appartenant à des groupes de doublons.
- 365 consommations individuelles manquantes.
- 50 consommations individuelles négatives.
- 45 consommations aberrantes égales à 9999 kWh.

Les échecs de contrôle Bronze sont attendus : ils constituent
le diagnostic initial avant nettoyage.

### Résultats après transformation

Le dataset Gold respecte les 22 règles de qualité définies.

Les rapports sont disponibles dans :

- reports/quality_report.json
- reports/gold_quality_report.json

## 11. Protection des données personnelles

Les données des compteurs individuels sont fictives.

Les mesures de protection mises en œuvre comprennent :

- Suppression des informations directement identifiantes.
- Pseudonymisation HMAC-SHA256 des identifiants.
- Utilisation d'une clé secrète locale de 32 octets.
- Stockage privé des consommations individuelles.
- Permissions restrictives sur les fichiers Parquet privés.
- Exclusion des fichiers de données de Git.
- Exclusion des données individuelles du cache DVC.

Le dataset Gold ne contient aucune consommation individuelle.

Le registre de traitement est disponible dans RGPD.md.

## 12. Tests unitaires

Lancer les tests :

```bash
python -m pytest -q
```

| Catégorie | Tests réussis |
|---|---:|
| Collecte des données | 29 |
| Confidentialité | 8 |
| Transformations Silver et Gold | 7 |
| Great Expectations | 4 |
| Total | 48 |

## 13. Résultats finaux

| Indicateur | Résultat |
|---|---:|
| Nombre d'observations Gold | 43 790 |
| Nombre de colonnes | 15 |
| Nombre de régions | 5 |
| Observations par région | 8 758 |
| Valeurs manquantes | 0 |
| Doublons métier | 0 |
| Contrôles qualité Gold | 22/22 |
| Tests unitaires | 48/48 |
| Tâches Airflow réussies | 7/7 |
| Durée d'une exécution Airflow | 42,3 secondes |

La variable cible du dataset est consumption_mw,
représentant la consommation électrique moyenne horaire.

## 14. Limites et perspectives

- Une seule ville représente chaque région étudiée.
- L'étude couvre uniquement l'année 2025.
- Les heures énergétiques incomplètes sont exclues.
- La convention temporelle exacte des mesures RTE doit
  être prise en compte avant une exploitation prédictive.
- Les localisations fictives des compteurs ne permettent
  pas de les joindre directement au dataset régional.
- Une nouvelle collecte auprès des sources publiques
  peut produire des versions différentes des données.
- Le cache DVC n'est pas partagé entre les collaborateurs.
- Le pipeline est exécuté dans un environnement pédagogique local.
- Aucun modèle prédictif n'a encore été entraîné.

Une évolution possible serait d'intégrer davantage de régions,
de configurer un stockage DVC distant et de développer
un modèle de prévision énergétique.

## 15. Références

- Open-Meteo : https://open-meteo.com/
- RTE : https://www.rte-france.com/
- Apache Airflow : https://airflow.apache.org/
- Great Expectations : https://greatexpectations.io/
- DVC : https://dvc.org/
- CNIL : https://www.cnil.fr/

## 16. Auteurs

- Lydia MAZOUZI
- Ines SAHI

Master 2 Data & IA
NEXA Digital School — Année 2026-2027

La répartition des contributions est documentée
dans le fichier CONTRIBUTIONS.md.