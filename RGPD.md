# Registre des activités de traitement — RGPD

## 1. Informations générales

- Projet : Weather & Energy Data Pipeline
- Formation : Master 2 Data & IA — NEXA Digital School
- Contexte : Projet pédagogique de Data Engineering
- Membres du projet : Lydia et Inès
- Période des données étudiées : année 2025

Ce registre constitue une simulation pédagogique.
Les données des compteurs individuels sont générées
artificiellement avec la bibliothèque Faker.

## 2. Finalité du traitement

L'objectif du projet est de construire un pipeline de
données permettant de préparer un jeu de données pour
la prévision de la consommation électrique régionale
à partir des conditions météorologiques.

Les données individuelles permettent de démontrer
les mécanismes de protection des données personnelles.

Aucune décision individuelle ni aucun profilage de
clients réels n'est effectué.

## 3. Sources de données

| Source | Nature | Données personnelles |
|---|---|---|
| Open-Meteo | API météorologique publique | Non |
| RTE éCO2mix | CSV de consommation régionale | Non |
| Faker | Compteurs individuels fictifs | Données simulées |

## 4. Identification des données personnelles

| Donnée | Catégorie | Traitement appliqué |
|---|---|---|
| compteur_id | Identifiant individuel | Pseudonymisation |
| nom | Identité | Suppression |
| prenom | Identité | Suppression |
| adresse | Localisation | Suppression |
| code_postal | Localisation | Suppression |
| ville | Localisation | Suppression |
| email | Coordonnées | Suppression |
| telephone | Coordonnées | Suppression |
| chauffage | Information sur le logement | Conservation |
| date | Information temporelle | Conservation |
| conso_kwh | Consommation individuelle | Conservation |

Les informations conservées après pseudonymisation
restent dans une zone de stockage privée.

## 5. Base légale

Dans le cadre de ce projet pédagogique, les données
individuelles sont synthétiques et ne proviennent pas
de véritables contrats clients.

Dans un contexte professionnel utilisant des données
personnelles réelles, l'intérêt légitime pourrait être
envisagé conformément à l'article 6.1.f du RGPD.

Cette base légale nécessiterait toutefois une analyse
de nécessité et une mise en balance des intérêts
avec les droits des personnes concernées.

Le responsable du traitement devrait être identifié
avant toute mise en production réelle.

## 6. Mesures de protection mises en place

### Minimisation des données

Seules les informations nécessaires au traitement
sont conservées.

Les données directement identifiantes sont retirées
du fichier pseudonymisé.

### Pseudonymisation

Les identifiants des compteurs sont remplacés par
des pseudonymes générés avec HMAC-SHA256.

Une clé secrète aléatoire de 32 octets est utilisée.

Cette clé est conservée localement et n'est pas
versionnée sur GitHub ni dans DVC.

La pseudonymisation ne constitue pas une
anonymisation complète.

### Protection du stockage

Les fichiers Parquet contenant des consommations
individuelles sont stockés dans data/private/.

Les permissions Linux 600 limitent leur accès
à leur propriétaire.

Le dossier data/ est exclu du suivi Git.

Les fichiers individuels sont également exclus
du cache DVC avec l'option cache: false.

### Protection du dataset final

Le dataset Gold contient exclusivement des données
météorologiques et énergétiques régionales.

Aucune donnée individuelle de compteur et aucun
identifiant personnel ne sont intégrés au Gold.

## 7. Durée de conservation

| Données | Durée proposée |
|---|---|
| Compteurs bruts | Jusqu'à la validation du projet |
| Compteurs pseudonymisés | Jusqu'à la validation du projet |
| Clé secrète | Jusqu'à la fin des traitements individuels |
| Dataset Gold | Conservation à des fins pédagogiques |
| Rapports de qualité | Conservation à des fins de documentation |

Une suppression des données individuelles et de
la clé est prévue dans les 30 jours suivant la
validation définitive du projet.

Cette suppression n'est pas encore automatisée.

## 8. Droits d'accès

| Acteur | Accès autorisé |
|---|---|
| Membres du projet | Code et données locales nécessaires |
| Enseignant | Code, documentation et résultats agrégés |
| Public | Code et documentation du dépôt public |
| Utilisateurs non autorisés | Aucun accès aux fichiers privés |

Aucun transfert externe de données individuelles
n'est prévu dans le cadre du pipeline.

## 9. Risques et mesures préventives

| Risque | Mesure préventive |
|---|---|
| Publication de données personnelles | Exclusion Git des fichiers de données |
| Divulgation de la clé secrète | Stockage local avec permissions restrictives |
| Réidentification | Pseudonymisation HMAC-SHA256 et minimisation |
| Partage de données individuelles via DVC | Désactivation du cache pour ces fichiers |
| Données individuelles dans le Gold | Séparation des sources individuelles et régionales |
| Exposition dans les journaux | Limitation aux informations techniques et agrégées |

## 10. Vérification des mesures de protection

Les mécanismes de confidentialité sont vérifiés
par huit tests unitaires automatisés.

Les résultats obtenus sont les suivants :

- 200 compteurs pseudonymisés.
- 73 243 observations traitées avant nettoyage.
- Réduction de 11 à 4 colonnes.
- 8 tests de confidentialité réussis.
- Aucun identifiant individuel dans le dataset Gold.

## 11. Limites

Le projet constitue une démonstration pédagogique
et ne représente pas un système de production
certifié conforme au RGPD.

Une mise en production nécessiterait notamment
une analyse des risques, une validation de la base
légale, une gestion approfondie des accès et des
procédures d'exercice des droits des personnes.

## 12. Références

- RGPD, article 5 : principes du traitement.
- RGPD, article 6 : bases légales.
- RGPD, article 25 : protection des données dès la conception.
- RGPD, article 30 : registre des activités de traitement.
- RGPD, article 32 : sécurité du traitement.
- CNIL : https://www.cnil.fr/