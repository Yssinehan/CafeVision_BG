# Avancement du projet

État au {{date}}. Les preuves détaillées sont dans [REQUIREMENTS_CHECKLIST.md](REQUIREMENTS_CHECKLIST.md) et [docs/RESULTATS.md](docs/RESULTATS.md).

| Phase | État | Preuve |
|---|---|---|
| 0. Audit et dossier | Terminée | Python 3.11 en conteneur, Docker 29.9.2, 7,2 Go alloués à Docker ; fiche de proposition d'une page |
| 1. Structure, Compose, générateur | Terminée | {{evenements}} événements caméra, {{tickets_bruts}} tickets, {{lignes_brutes}} lignes |
| 2. Kafka, Connect, Debezium | {{p2}} | 6 topics, connecteur actif, {{v_integration}} |
| 3. Spark, Delta, Great Expectations | Terminée | Bronze {{bronze}}, Silver {{silver}}, Gold {{gold}} lignes ; {{q_taux}} % de lignes conformes |
| 4. Spark SQL, cube | Terminée | 54 regroupements, 17 requêtes métier |
| 5. Spark MLlib, MLflow | Terminée | {{modele}} : MAE {{mae}}, RMSE {{rmse}}, R² {{r2}} |
| 6. Dashboard Streamlit | Terminée | 8 pages ouvertes sans erreur, captures réelles |
| 7. Airflow, Grafana | Terminée | DAG complet : {{airflow_etapes}} étapes réussies ; 13 panneaux, 3 alertes |
| 8. Gouvernance, tests | {{p8}} | Unitaires : {{t_unit_ok}} sur {{t_unit_total}} ; {{v_integration}} |
| 9. Documentation, livrables, Git | Terminée, sauf ce qui dépend de l'équipe | Rapport de {{v_rapport}} pages, 15 diapositives, commits locaux |

## À faire par l'équipe

- Écrire les noms et les contributions réelles des membres 2 et 3 (fiche, rapport, présentation).
- Faire valider le sujet par l'enseignant et vérifier qu'il n'est pas déjà pris.
- Publier le dépôt sur GitHub : rien n'a été publié.

