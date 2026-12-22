# Avancement du projet

État au 22/12/2026. Les preuves détaillées sont dans [REQUIREMENTS_CHECKLIST.md](REQUIREMENTS_CHECKLIST.md) et [docs/RESULTATS.md](docs/RESULTATS.md).

| Phase | État | Preuve |
|---|---|---|
| 0. Audit et dossier | Terminée | Python 3.11 en conteneur, Docker 29.9.2, 7,2 Go alloués à Docker ; fiche de proposition d'une page |
| 1. Structure, Compose, générateur | Terminée | 27 386 événements caméra, 14 774 tickets, 24 254 lignes |
| 2. Kafka, Connect, Debezium | Terminée | 6 topics, connecteur actif, 22 tests d'intégration réussis sur 22 |
| 3. Spark, Delta, Great Expectations | Terminée | Bronze 68 753, Silver 68 303, Gold 75 152 lignes ; 99,65 % de lignes conformes |
| 4. Spark SQL, cube | Terminée | 54 regroupements, 17 requêtes métier |
| 5. Spark MLlib, MLflow | Terminée | Random Forest : MAE 3,63, RMSE 4,75, R² 0,515 |
| 6. Dashboard Streamlit | Terminée | 8 pages ouvertes sans erreur, captures réelles |
| 7. Airflow, Grafana | Terminée | DAG complet : 18 étapes réussies ; 13 panneaux, 3 alertes |
| 8. Gouvernance, tests | Terminée | Unitaires : 40 sur 40 ; 22 tests d'intégration réussis sur 22 |
| 9. Documentation, livrables, Git | Terminée, sauf ce qui dépend de l'équipe | Rapport de 16 pages, 15 diapositives, commits locaux |

## À faire par l'équipe

- Écrire les noms et les contributions réelles des membres 2 et 3 (fiche, rapport, présentation).
- Faire valider le sujet par l'enseignant et vérifier qu'il n'est pas déjà pris.
- Publier le dépôt sur GitHub : rien n'a été publié.

## Inventaire du dossier

<!-- inventaire:debut -->
Relevé automatique du 22/12/2026 à 12:42 : **178 fichiers, 10932 lignes** (hors racine et données brutes).

| Dossier | Fichiers | Lignes | Contenu |
|---|---|---|---|
| .streamlit/ | 1 | 25 | config.toml |
| configs/ | 4 | 153 | application.yaml, kafka_config.py, logging_config.py, spark_config.py |
| dashboard/ | 15 | 840 | app.py, logo.svg, style.css, charts.py, ui.py, ... |
| data/ | 9 | 0 | anomalies.csv, cafes.csv, cafevision_events_exemple.csv, calendar.csv, camera_events.csv, ... |
| database/ | 4 | 143 | 01_init.sh, README.md, analytics.sql, pos.sql |
| docker/ | 4 | 73 | airflow-entrypoint.sh, airflow.Dockerfile, create_topics.sh, pipeline.Dockerfile |
| docs/ | 29 | 1348 | architecture.md, build_docs.py, resultats.json, RESULTATS.md, verifications.json, ... |
| generators/ | 7 | 544 | generate_anomalies.py, generate_historical_data.py, live.py, load_pos.py, reference.py, ... |
| governance/ | 7 | 1367 | catalog.py, catalog.yaml, data_catalog.md, data_dictionary.md, data_lineage.md, ... |
| ingestion/ | 6 | 322 | cafevision_adapter.py, kafka_consumer.py, kafka_producer.py, schema.py, connector.json, ... |
| logs/ | 6 | 0 | build_airflow.log, build_docs.txt, cafevision.log, demo_invalid.txt, run_streaming.txt, ... |
| machine_learning/ | 6 | 420 | evaluate_model.py, feature_engineering.py, mlflow_tracking.py, model_card.py, predict.py, ... |
| monitoring/ | 5 | 965 | build_dashboard.py, cafevision_monitoring.json, rules.yaml, provider.yaml, postgres.yaml |
| orchestration/ | 2 | 67 | cafevision_data_quality.py, cafevision_end_to_end_pipeline.py |
| presentation/ | 5 | 177 | apply_theme.js, build_presentation.js, CafeVision_Presentation.pptx, package-lock.json, package.json |
| processing/ | 10 | 1172 | lake.py, metrics.py, pipeline.py, schemas.py, ingest.py, ... |
| quality/ | 6 | 1102 | demo_invalid_data.py, suites.py, rapport_qualite_batch.html, rapport_qualite_batch.json, report.py, ... |
| reports/ | 18 | 416 | Fiche_de_contribution.docx, Fiche_de_contribution.pdf, Fiche_de_proposition.docx, Fiche_de_proposition.pdf, Rapport_technique.docx, ... |
| scripts/ | 19 | 662 | build_checklist.py, cafevision.sh, capture_screens.py, check_environment.ps1, collect_results.py, ... |
| tests/ | 9 | 823 | conftest.py, conftest.py, test_end_to_end.py, test_services.py, test_business_scenario.py, ... |
| warehouse/ | 6 | 313 | publish.py, run_queries.py, build.py, build.py, build.py, ... |
<!-- inventaire:fin -->
