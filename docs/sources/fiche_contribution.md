# Fiche de contribution

| | |
|---|---|
| **Projet** | CaféVision Big Data Analytics |
| **Groupe** | 5IADM G5, EMSI, année 2026-2027 |
| **Module** | Processus Décisionnel Big Data |

## Répartition des tâches

| Membre | Partie | Tâches | Dossiers |
|---|---|---|---|
| **Alaa BOUALI** | Ingestion et lakehouse | Simulation des ventes et des événements caméra ; topics Kafka et capture de la caisse avec Debezium ; couches Bronze et Silver ; traitement en streaming ; règles Great Expectations et quarantaine | `generators/`, `ingestion/`, `database/`, `processing/bronze`, `processing/silver`, `processing/streaming`, `quality/` |
| **Yahya CHEIKH LAHLOU** | Orchestration et restitution | DAG Airflow de 18 étapes ; suivi des modèles dans MLflow ; dashboard Streamlit de 8 pages ; supervision et alertes Grafana ; catalogue, lignage, sécurité et RGPD | `orchestration/`, `dashboard/`, `monitoring/`, `governance/` |
| **Yassine HANNAOUI** | Analyse et machine learning | Adaptateur des données caméra CaféVision ; réconciliation batch et streaming ; couche Gold et schéma en étoile ; cube OLAP et 17 requêtes métier ; variables, entraînement et évaluation des modèles | `ingestion/cafevision_adapter.py`, `processing/reconciliation`, `processing/gold`, `warehouse/`, `machine_learning/` |

## Travail en commun

Choix de l'architecture, règles métier, tests, rapport, présentation et démonstration.

## Signatures

| Membre | Date | Signature |
|---|---|---|
| Alaa BOUALI | | |
| Yahya CHEIKH LAHLOU | | |
| Yassine HANNAOUI | | |
