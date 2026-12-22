# Fiche de proposition de projet

| | |
|---|---|
| **Titre** | CaféVision Big Data Analytics : plateforme de pilotage d'une chaîne de cafés |
| **Établissement** | EMSI, filière Intelligence Artificielle et Big Data, 5e année, groupe 5IADM G5 |
| **Module** | Processus Décisionnel Big Data, année 2026-2027 |
| **Équipe** | Yassine HANNAOUI (auteur principal) ; membre 2 : à renseigner ; membre 3 : à renseigner |

## Problématique

Comment comparer de façon fiable les boissons servies, observées par caméra, et les boissons facturées en caisse, dans plusieurs cafés, pour repérer les écarts à vérifier, les heures de pointe et la demande à venir ?

## Objectifs

1. Intégrer deux sources hétérogènes : événements caméra et base de caisse.
2. Calculer les écarts, sans jamais les présenter comme des fraudes.
3. Offrir une analyse multidimensionnelle par temps, lieu et produit.
4. Prévoir le nombre de boissons de la prochaine heure d'ouverture.
5. Superviser la qualité des données et les traitements.

## Solution proposée

Architecture **Lambda** (batch et streaming réconciliés) sur un lakehouse **Médaillon** : Debezium et Kafka pour la capture, Spark et Delta Lake pour le traitement, Great Expectations pour la qualité, Spark SQL pour le schéma en étoile et le cube, Spark MLlib et MLflow pour la prévision, Airflow pour l'orchestration, Streamlit et Grafana pour la restitution.

## Données

Chaîne de cafés **synthétique** (3 cafés, 42 jours dans le profil de démonstration ; profils plus volumineux prévus) et format d'export du projet CaféVision existant (YOLO et ByteTrack). Aucune image ni donnée personnelle.

## Livrables

Plateforme exécutable avec Docker Compose, tests, dashboard, rapport technique, présentation et guide de démonstration.

## Points à confirmer

| Point | État |
|---|---|
| Validation du sujet par l'enseignant | **À confirmer** |
| Absence de doublon avec un autre groupe | **À confirmer** |
| Noms et répartition des membres 2 et 3 | **À renseigner** |
