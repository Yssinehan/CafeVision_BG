# Guide de démonstration (8 à 10 minutes)

Public : jury du module Processus Décisionnel Big Data. Toutes les données montrées sont simulées ; dites-le dès le début.

## Préparation, à faire avant la soutenance

```powershell
.\scripts\start_demo.ps1            # environ 15 min la première fois, modèle compris
docker compose --profile full up -d airflow grafana
.\scripts\health_check.ps1          # tout doit être [OK]
```

Ouvrez dans des onglets séparés : dashboard, MLflow, Airflow, Grafana. Les adresses exactes sont affichées à la fin de `start_demo.ps1` et dans `.env`. Les mots de passe d'Airflow et de Grafana sont dans `.env`.

Lancez la simulation deux minutes avant de commencer, pour que les courbes vivent :

```powershell
.\scripts\run_streaming.ps1 -Seconds 900
```

## Déroulé

| # | Durée | Action | Ce qu'il faut dire |
|---|---|---|---|
| 1 | 0:45 | Page **Vue d'ensemble** | La question : les boissons servies sont-elles toutes facturées ? Un écart est un point à vérifier, pas une fraude. |
| 2 | 0:45 | Page **Administration**, schéma | Deux chemins Lambda, trois couches Médaillon, un seul code partagé. |
| 3 | 1:30 | Écart en direct (commande A) | 10 boissons vues par la caméra, 4 facturées. |
| 4 | 1:00 | Debezium et Kafka (commande B) | La caisse ne sait rien de Kafka : Debezium lit son journal. |
| 5 | 0:45 | Page **Suivi en temps réel** | Le micro-lot arrive ; l'écart de la fenêtre est *provisoire* pendant 2 heures. |
| 6 | 1:00 | Page **Qualité des données** | Lignes rejetées, motifs, quarantaine. |
| 7 | 0:45 | Page **Réconciliation** | Écarts confirmés, causes possibles, perte estimée avec fourchette. |
| 8 | 0:45 | Page **Exploration OLAP** | Drill-down mois → jour, puis pivot. |
| 9 | 1:00 | Page **Prévisions IA** puis MLflow | Comparaison honnête avec la référence simple. |
| 10 | 0:45 | Airflow, DAG `cafevision_end_to_end_pipeline` | 18 étapes, délais et reprises. |
| 11 | 0:30 | Grafana | Débit, latence, rejets, alertes. |

### Commande A : un écart contrôlé

```powershell
docker compose run --rm spark python -m generators.generate_anomalies --cafe CAFE_001 --served 10 --billed 4
```

Le résultat apparaît après un ou deux micro-lots dans la page **Suivi en temps réel**.

### Commande B : suivre une vente dans Kafka

```powershell
docker compose run --rm spark python -m ingestion.kafka_consumer --topic cafevision.pos.transactions --max 1 --latest --timeout 60
```

Montrez dans le message : `op` (c, u ou d), `before`, `after` et `source.lsn`.

### Commande C : démonstration de la qualité sur des lignes incorrectes

```powershell
.\scripts\run_quality.ps1 -Demo
```

Les rapports HTML sont dans `quality/reports/`.

### Commande D : les couches, en SQL

```powershell
docker compose run --rm spark python -m warehouse.run_queries --only q17
```

## Si quelque chose ne marche pas

| Symptôme | Réponse |
|---|---|
| Rien de nouveau en temps réel | `docker compose logs --tail 50 streaming`. Un micro-lot peut durer une à deux minutes si l'ordinateur est chargé. |
| Mémoire insuffisante | Arrêtez Airflow et Grafana : leurs résultats restent enregistrés. |
| Un service est arrêté | Montrez les captures de `docs/images/captures/`, prises sur la plateforme réelle. |

## Questions probables

- **Pourquoi Lambda et pas Kappa ?** L'historique vient de fichiers, pas de Kafka, et doit pouvoir être recalculé. Le risque de double code est évité : Silver et Gold sont communs aux deux chemins.
- **Que se passe-t-il si un événement arrive deux fois ?** Son identifiant est stable ; le `MERGE` Silver et l'unicité Gold le comptent une seule fois.
- **La caméra connaît-elle la boisson ?** Non. Elle voit une tasse, une bouteille ou un verre. L'écart est donc calculé en nombre de boissons, et la perte est une estimation.
- **Le modèle est-il bon ?** Il fait mieux que la moyenne historique, d'une marge modeste, sur des données simulées. Il faudrait des données réelles et plus longues pour conclure.
