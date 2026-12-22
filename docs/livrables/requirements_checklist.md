# Matrice des exigences

Chaque ligne indique ce qui a été réellement exécuté et observé. Les chiffres viennent de `docs/resultats.json`, relevé automatiquement.

Statuts possibles : IMPLÉMENTÉ ET TESTÉ, IMPLÉMENTÉ À VÉRIFIER, PARTIELLEMENT IMPLÉMENTÉ, BLOQUÉ, NON IMPLÉMENTÉ.

## Données et ingestion

| Exigence | Technologie | Fichier | Méthode de validation | Résultat observé | Statut |
|---|---|---|---|---|---|
| Générateur reproductible, données marquées synthétiques | Python, Parquet | `generators/generate_historical_data.py` | Tests unitaires, exécution du profil demo | {{evenements}} événements, {{tickets_bruts}} tickets, {{lignes_brutes}} lignes | IMPLÉMENTÉ ET TESTÉ |
| Profils medium et bigdata | Python | `configs/application.yaml` | Aucune exécution | Configuration présente, non exécutée sur ce poste | IMPLÉMENTÉ À VÉRIFIER |
| Adaptateur CaféVision, export CSV et événements | Python | `ingestion/cafevision_adapter.py` | Tests unitaires sur le format réel de l'export | Conversion et rejet d'un CSV inconnu vérifiés | IMPLÉMENTÉ ET TESTÉ |
| Raccordement à la caméra en direct | Python | `ingestion/cafevision_adapter.py` | Aucune : nécessite la caméra et l'ancien projet | Suivi d'un fichier en cours d'écriture codé | IMPLÉMENTÉ À VÉRIFIER |
| Simulation en direct des deux flux | Python, Kafka | `generators/live.py` | {{v_live_methode}} | {{v_live}} | {{s_live}} |
| Kafka en mode KRaft, 6 topics | Kafka 3.9.1 | `docker-compose.yml`, `configs/application.yaml` | Test d'intégration | {{v_integration}} | {{s_integration}} |
| Événement invalide vers la dead-letter queue | Kafka | `ingestion/kafka_producer.py` | Test et rejeu du dernier jour | 1 événement invalide isolé avec son motif pendant le rejeu | IMPLÉMENTÉ ET TESTÉ |
| CDC INSERT, UPDATE, DELETE | PostgreSQL 17, Debezium 3.1.3 | `ingestion/debezium/` | Test d'intégration PostgreSQL vers Kafka | {{v_integration}} | {{s_integration}} |

## Lakehouse, qualité et analyse

| Exigence | Technologie | Fichier | Méthode de validation | Résultat observé | Statut |
|---|---|---|---|---|---|
| Couche Bronze, ajout seul et métadonnées | Spark 3.5.6, Delta 3.3.2 | `processing/bronze/` | Test de relance, exécution complète | {{bronze}} lignes | IMPLÉMENTÉ ET TESTÉ |
| Couche Silver, dédoublonnage, quarantaine, fuseaux | Delta `MERGE` | `processing/silver/` | Tests unitaires | {{silver}} lignes, {{quarantaine}} en quarantaine | IMPLÉMENTÉ ET TESTÉ |
| Couche Gold recalculée par journée | Spark SQL | `processing/gold/` | Scénario métier 10/8/15 MAD | {{gold}} lignes | IMPLÉMENTÉ ET TESTÉ |
| Réconciliation batch et streaming | Delta | `processing/reconciliation/` | Tests et mesure du recouvrement | Voir `docs/RESULTATS.md` | IMPLÉMENTÉ ET TESTÉ |
| Structured Streaming, checkpoints, retards | Spark Streaming | `processing/streaming/stream_job.py` | Flux borné dans Airflow, flux continu, test de bout en bout | {{microlots}} micro-lots, médiane {{microlot_med}} s | IMPLÉMENTÉ ET TESTÉ |
| Contrôles Great Expectations et rapports HTML | Great Expectations 1.5.11 | `quality/` | Exécution réelle et comparaison avec les règles ligne à ligne | {{q_recues}} lignes contrôlées, {{q_taux}} % conformes | IMPLÉMENTÉ ET TESTÉ |
| Démonstration de données incorrectes | Great Expectations | `quality/demo_invalid_data.py` | {{v_demo_methode}} | {{v_demo}} | {{s_demo}} |
| Entrepôt en étoile, 6 dimensions et 5 faits | Delta, PostgreSQL | `warehouse/` | Tests d'unicité des clés et de jointure | Aucun doublon de clé, aucune multiplication | IMPLÉMENTÉ ET TESTÉ |
| Cube, CUBE, ROLLUP, GROUPING SETS | Spark SQL | `warehouse/cubes/build.py` | Test : chaque niveau égale le total des faits | 54 regroupements | IMPLÉMENTÉ ET TESTÉ |
| 15 requêtes métier ou plus | Spark SQL | `warehouse/sql/business_queries.sql` | Test exécutant toutes les requêtes | 17 requêtes | IMPLÉMENTÉ ET TESTÉ |
| 17 indicateurs et anomalies | Spark SQL | `processing/gold/` | Scénario métier | Taux d'écart {{taux_ecart}} %, {{anomalies}} anomalies | IMPLÉMENTÉ ET TESTÉ |

## Machine learning et orchestration

| Exigence | Technologie | Fichier | Méthode de validation | Résultat observé | Statut |
|---|---|---|---|---|---|
| Random Forest, GBT et références | Spark MLlib | `machine_learning/` | Séparation chronologique 70/15/15, test final unique | {{modele}} : MAE {{mae}}, RMSE {{rmse}}, R² {{r2}} | IMPLÉMENTÉ ET TESTÉ |
| Absence de fuite temporelle | Spark | `machine_learning/feature_engineering.py` | Test : modifier le futur ne change pas le passé | Vérifié | IMPLÉMENTÉ ET TESTÉ |
| Modèle rechargé et prévisions enregistrées | Spark MLlib, Delta | `machine_learning/predict.py` | Test de rechargement, page Prévisions | `gold_predictions` alimentée | IMPLÉMENTÉ ET TESTÉ |
| Suivi des expériences | MLflow 2.22.2 | `machine_learning/mlflow_tracking.py` | Exécutions visibles dans l'interface | Expérience `CafeVision_Demand_Forecasting` | IMPLÉMENTÉ ET TESTÉ |
| DAG de 18 étapes exécuté en entier | Airflow 2.11.0 | `orchestration/dags/cafevision_end_to_end_pipeline.py` | Exécution réelle déclenchée | {{airflow_etapes}} étapes réussies, {{airflow_min}} min | {{s_airflow}} |
| DAG de contrôle qualité | Airflow | `orchestration/dags/cafevision_data_quality.py` | {{v_dagq_methode}} | {{v_dagq}} | {{s_dagq}} |

## Restitution, supervision et gouvernance

| Exigence | Technologie | Fichier | Méthode de validation | Résultat observé | Statut |
|---|---|---|---|---|---|
| Dashboard de 8 pages | Streamlit 1.49.1, Plotly 6.3.0 | `dashboard/` | Ouverture automatisée des 8 pages | 8 pages sans erreur, captures dans `docs/images/captures/` | IMPLÉMENTÉ ET TESTÉ |
| Supervision et alertes | Grafana 12.1.1 | `monitoring/grafana/` | Exécution des requêtes des panneaux | 13 panneaux répondent, 3 alertes actives | IMPLÉMENTÉ ET TESTÉ |
| Catalogue, dictionnaire, lignage | Markdown, YAML | `governance/` | Dictionnaire généré depuis les schémas réels | Généré à la publication | IMPLÉMENTÉ ET TESTÉ |
| Comptes à droits limités | PostgreSQL | `database/` | Test : écriture refusée au compte du dashboard | {{v_integration}} | {{s_integration}} |
| Secrets hors de Git | `.env`, `.gitignore` | `.env.example` | Recherche des valeurs secrètes dans l'index Git | {{v_secrets}} | {{s_secrets}} |
| RGPD et loi 09-08 | Markdown | `governance/rgpd.md` | Relecture | Points à vérifier listés, aucune certification revendiquée | IMPLÉMENTÉ À VÉRIFIER |

## Exploitation et livrables

| Exigence | Technologie | Fichier | Méthode de validation | Résultat observé | Statut |
|---|---|---|---|---|---|
| Docker Compose, profils, healthchecks, versions fixées | Docker | `docker-compose.yml` | Démarrage réel des services | Tous les services démarrés ensemble | IMPLÉMENTÉ ET TESTÉ |
| Scripts PowerShell | PowerShell 5.1 | `scripts/*.ps1` | Analyse de syntaxe, exécution | {{v_ps}} | {{s_ps}} |
| Scripts Bash et Makefile | Bash | `scripts/cafevision.sh` | Analyse de syntaxe | Aucune erreur de syntaxe, non exécutés | IMPLÉMENTÉ À VÉRIFIER |
| Tests unitaires | Pytest | `tests/unit/` | Exécution dans l'image du pipeline | {{t_unit_ok}} réussis sur {{t_unit_total}} | {{s_unit}} |
| Tests d'intégration | Pytest | `tests/integration/` | Exécution sur les services réels | {{v_integration}} | {{s_integration}} |
| README et guide de démonstration | Markdown | `README.md`, `DEMO_GUIDE.md` | Relecture | Présents | IMPLÉMENTÉ ET TESTÉ |
| Fiche de proposition et fiche de contribution | Word, PDF | `reports/` | Contrôle visuel du PDF | 1 page chacune | IMPLÉMENTÉ ET TESTÉ |
| Rapport technique de 15 à 20 pages | Word, PDF, Markdown | `reports/Rapport_technique.pdf` | Contrôle visuel du PDF | {{v_rapport}} pages | IMPLÉMENTÉ ET TESTÉ |
| Présentation de 12 à 15 diapositives | PowerPoint | `presentation/` | Contrôle visuel de chaque diapositive | 15 diapositives et notes pour l'oral | IMPLÉMENTÉ ET TESTÉ |
| Contribution réelle de chaque membre | Markdown | `docs/livrables/` | À compléter par l'équipe | Noms ajoutés ; colonne « Réalisé » laissée vide volontairement | PARTIELLEMENT IMPLÉMENTÉ |
| Publication sur GitHub | Git | | Envoi de la branche `main` | Dépôt https://github.com/Yssinehan/CafeVision_BG | IMPLÉMENTÉ ET TESTÉ |
