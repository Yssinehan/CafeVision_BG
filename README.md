# CaféVision Big Data Analytics

Plateforme qui compare les boissons **servies**, observées par caméra, aux boissons **facturées** en caisse, pour une chaîne de cafés. Elle repère les écarts à vérifier, analyse l'activité et prévoit la demande de la prochaine heure.

Projet académique EMSI, filière Intelligence Artificielle et Big Data, 5e année, groupe 5IADM G5, module *Processus Décisionnel Big Data*, 2026-2027. Équipe : Alaa BOUALI, Yahya CHEIKH LAHLOU et Yassine HANNAOUI.

> **Données simulées.** Les cafés, les ventes et les événements caméra fournis ici sont synthétiques. Aucune image ni donnée personnelle n'est présente. Un écart est un point à vérifier, jamais une preuve de fraude.

![Page Vue d'ensemble du dashboard](docs/images/captures/vue_ensemble.png)

## Sommaire

[Problématique](#problématique) · [Fonctionnalités](#fonctionnalités) · [Architecture](#architecture) · [Démarrage rapide](#démarrage-rapide) · [Commandes](#commandes) · [Données](#données) · [Pipeline](#pipeline) · [Machine learning](#machine-learning) · [Résultats](#résultats) · [Interfaces](#interfaces) · [Tests](#tests) · [Gouvernance](#gouvernance) · [Limites](#limites-et-perspectives) · [Dépannage](#dépannage) · [Équipe](#équipe)

## Problématique

Un gérant connaît ses ventes, pas le nombre de boissons réellement servies. Entre les deux, il y a des offres, des annulations, des facturations tardives, des oublis et des erreurs de détection. Avec plusieurs établissements, la comparaison manuelle devient impossible.

**Objectifs** : réunir les deux sources, calculer des écarts fiables même si les données arrivent en double ou en retard, donner une analyse multidimensionnelle, prévoir la demande horaire, et superviser la qualité de l'ensemble.

## Fonctionnalités

- Capture des changements de la caisse (création, correction, suppression) avec Debezium et Kafka.
- Trois sources caméra possibles : export CSV de CaféVision, événements réels au fil de l'eau, simulation.
- Lakehouse Bronze, Silver, Gold en Delta Lake, avec quarantaine et motif de rejet.
- Réconciliation des chemins batch et streaming : chaque boisson est comptée une seule fois.
- Schéma en étoile, cube OLAP et 17 requêtes métier Spark SQL.
- Prévision Spark MLlib comparée à deux références simples, suivie dans MLflow.
- Dashboard de 8 pages, orchestration Airflow en 18 étapes, supervision Grafana avec alertes.

## Technologies

| Rôle | Outil | Version |
|---|---|---|
| Langage | Python | 3.11 |
| Traitement | Apache Spark (PySpark, Spark SQL, Structured Streaming, MLlib) | 3.5.6 |
| Stockage | Delta Lake | 3.3.2 |
| Messages | Apache Kafka, mode KRaft | 3.9.1 |
| CDC | Debezium sur Kafka Connect | 3.1.3 |
| Bases | PostgreSQL | 17 |
| Qualité | Great Expectations | 1.5.11 |
| Suivi ML | MLflow | 2.22.2 |
| Orchestration | Apache Airflow | 2.11.0 |
| Restitution | Streamlit, Plotly | 1.49.1, 6.3.0 |
| Supervision | Grafana | 12.1.1 |
| Tests | Pytest, Ruff | voir `requirements-dev.txt` |

## Architecture

![Architecture Lambda et Médaillon](docs/images/architecture.png)

```mermaid
flowchart LR
  H[Historique Parquet] --> B[Spark batch] --> BR[(Bronze)]
  P[(Caisse PostgreSQL)] --> D[Debezium] --> K{{Kafka}}
  C[Caméra CaféVision] --> A[Producteur Python] --> K
  K --> S[Structured Streaming] --> BR
  BR -->|Great Expectations| SI[(Silver)]
  BR -.->|rejets| Q[(Quarantaine)]
  SI -->|réconciliation| GO[(Gold)]
  GO <--> ML[MLlib + MLflow]
  GO --> PG[(PostgreSQL Analytics)] --> ST[Streamlit] & GR[Grafana]
```

- **Lambda** : le batch recalcule tout l'historique ; le streaming apporte les nouveautés et les corrections. Les deux partagent le même code Silver et Gold.
- **Médaillon** : Bronze garde la donnée brute, Silver la donnée fiable, Gold la donnée d'analyse.
- **Justification, règles de réconciliation, limites et risques** : [docs/architecture.md](docs/architecture.md).

### Modèle de données

![Schéma de l'entrepôt](docs/images/schema_entrepot.png)

Cinq tables de faits (services, ventes, rapprochement, anomalies, prévisions) partagent six dimensions (date, heure, café, produit, localisation, caméra). Toutes les colonnes sont décrites dans le [dictionnaire de données](governance/data_dictionary.md).

### Structure du dépôt

| Dossier | Contenu |
|---|---|
| `configs/` | Paramètres métier (`application.yaml`), Spark, Kafka, journalisation |
| `generators/` | Données synthétiques, simulation en direct, injection d'écarts |
| `ingestion/` | Adaptateur CaféVision, producteur et consommateur Kafka, connecteur Debezium |
| `processing/` | Bronze, Silver, réconciliation, Gold, streaming, point d'entrée `pipeline.py` |
| `quality/` | Règles Great Expectations, validation, rapports |
| `warehouse/` | Dimensions, faits, cube, requêtes SQL, publication PostgreSQL |
| `machine_learning/` | Variables, entraînement, évaluation, prévision, MLflow |
| `orchestration/dags/` | DAG Airflow |
| `dashboard/` | Application Streamlit |
| `monitoring/grafana/` | Source de données, tableau de bord et alertes provisionnés |
| `governance/` | Catalogue, dictionnaire, lignage, sécurité, données personnelles |
| `database/`, `docker/`, `scripts/` | Schémas SQL, images, commandes |
| `tests/` | Tests unitaires et d'intégration |
| `docs/`, `reports/`, `presentation/` | Documentation et livrables |

## Prérequis

- Windows 10/11, Linux ou macOS, processeur 4 cœurs, 16 Go de mémoire conseillés.
- Docker Desktop (ou Docker Engine) avec Compose v2, environ **7 Go accordés à Docker** et 20 Go de disque libre.
- Rien d'autre : Python, Java et Spark sont dans les images. Aucune carte graphique ni service cloud.

## Démarrage rapide

```powershell
git clone https://github.com/Yssinehan/CafeVision_BG.git
cd CafeVision_BG
.\scripts\setup.ps1          # crée .env (mots de passe aléatoires, ports libres) et construit les images
.\scripts\start_demo.ps1     # données, pipeline complet, modèle, dashboard, streaming
```

La première construction télécharge plusieurs gigaoctets. Les adresses sont affichées à la fin ; par défaut, le dashboard est sur <http://localhost:8501>.

Linux, macOS ou WSL : `make setup` puis `make demo`.

Si PowerShell refuse d'exécuter les scripts : `powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1`.

## Commandes

| Action | Windows | Linux / macOS |
|---|---|---|
| Vérifier le poste | `.\scripts\check_environment.ps1` | |
| Installer | `.\scripts\setup.ps1` | `make setup` |
| Démonstration | `.\scripts\start_demo.ps1` | `make demo` |
| Démonstration avec Airflow et Grafana | `.\scripts\start_full.ps1` | `make full` |
| Démarrer un profil | `.\scripts\start.ps1 -Profile core` | `docker compose --profile core up -d` |
| Générer des données | `.\scripts\generate_data.ps1 -Profile medium` | |
| Pipeline batch | `.\scripts\run_batch.ps1` | `make batch` |
| Streaming et ventes en direct | `.\scripts\run_streaming.ps1 -Seconds 180` | `make stream` |
| Écart contrôlé en direct | `.\scripts\run_streaming.ps1 -Gap` | `make gap` |
| Qualité | `.\scripts\run_quality.ps1 -Demo` | `make quality` |
| Réentraîner | `.\scripts\train_model.ps1` | `make train` |
| Tests | `.\scripts\run_tests.ps1 -Suite all` | `make test test-integration` |
| État des services | `.\scripts\health_check.ps1` | `make health` |
| Arrêter, données conservées | `.\scripts\stop.ps1` | `make stop` |

**Profils Docker** : `core` (PostgreSQL, Kafka, Debezium), `processing` (Spark), `analytics` (dashboard), `mlops` (MLflow, Airflow), `monitoring` (Grafana), `full`. Sur un portable de 16 Go, démarrez-les selon le besoin : les résultats sont enregistrés, il n'est pas nécessaire de tout garder allumé.

## Données

| Profil | Cafés | Jours | Boissons par café et par jour | Services visés |
|---|---:|---:|---:|---:|
| `demo` (défaut) | 3 | 42 | 200 | 25 000 |
| `medium` | 10 | 90 | 400 | 360 000 |
| `bigdata` | 100 | 365 | 600 | 21 900 000 |

La génération est reproductible (graine fixe). Elle simule des heures de pointe, des week-ends, des offres, des annulations, des remboursements, des retards, des doublons, des valeurs invalides, des erreurs de détection et des pannes de caméra. Le profil `bigdata` n'est jamais lancé automatiquement ; il demande une confirmation et n'a pas été exécuté sur le poste de développement.

Un échantillon est versionné dans `data/samples/`. Le reste est régénéré localement et ignoré par Git.

### Brancher le vrai CaféVision

L'adaptateur lit l'export CSV existant, sans modifier l'ancien projet :

```powershell
docker compose run --rm spark python -m ingestion.cafevision_adapter --csv data/samples/cafevision_events_exemple.csv --cafe CAFE_001 --camera CAM_001 --start 2026-12-18T09:00:00+00:00 --publish
```

`--follow` suit un fichier en cours d'écriture. Le modèle de vision reconnaît une tasse, une bouteille ou un verre : le **type de boisson reste inconnu** et n'est jamais deviné.

## Pipeline

1. **Ingestion** : Debezium lit le journal de PostgreSQL et publie chaque changement dans `cafevision.pos.*`. Les événements caméra invalides partent dans `cafevision.dead-letter`.
2. **Bronze** : ajout seul, charge utile JSON et métadonnées Kafka.
3. **Qualité** : Great Expectations mesure chaque règle ; les lignes en défaut critique vont en quarantaine avec leur motif. Rapports HTML dans `quality/reports/`.
4. **Silver** : typage, UTC et heure de Casablanca, dédoublonnage par `MERGE`.
5. **Gold** : réconciliation, KPI, étoile, cube, anomalies. Seules les journées touchées sont recalculées en streaming.
6. **Restitution** : bascule transactionnelle vers PostgreSQL, lu par Streamlit et Grafana.

Commandes utiles :

```powershell
docker compose run --rm spark python -m warehouse.run_queries                 # 17 requêtes métier
docker compose run --rm spark python -m ingestion.kafka_consumer --topic cafevision.pos.transactions --max 2
docker compose run --rm spark python -m processing.pipeline --help
```

### Règles de calcul

- **Écart** = boissons servies − boissons facturées, sur les heures où la caméra fonctionnait.
- **Taux d'écart** = écart ÷ servies × 100 ; vide si rien n'a été servi.
- **Chiffre d'affaires** net des remises, annulations et remboursements.
- Un écart reste **provisoire** pendant 120 minutes, le temps de recevoir les facturations tardives, puis devient **confirmé**.
- La **perte potentielle** est une estimation au prix moyen, donnée avec une fourchette.

Exemple vérifié par les tests : 10 servies, 8 facturées à 15 MAD donnent 120 MAD, un écart de 2 et un taux de 20 %.

## Machine learning

La cible est le nombre de boissons servies pendant la prochaine heure d'ouverture, par café. Les données sont séparées dans l'ordre du temps (70 % entraînement, 15 % validation, 15 % test). Random Forest et Gradient Boosted Trees sont comparés à deux références simples. Le modèle est choisi sur la validation, puis mesuré une seule fois sur le test.

Détails, variables et limites : [model.md](model.md).

## Résultats

<!-- resultats:debut -->
Relevé automatique du 22/12/2026 à 11:41 UTC, dataset synthétique `demo-d07f295f5a`, du 2026-11-07 au 2026-12-18 ; ventes simulées en direct comprises jusqu'au 2026-12-22.

| Indicateur | Valeur |
| --- | ---: |
| Boissons servies (caméra) | 26 272 |
| Boissons facturées (caisse) | 24 979 |
| Écart sur les heures comparables | 1 336 boissons, 5,09 % |
| Chiffre d'affaires net | 371 531,05 MAD |
| Panier moyen | 25,80 MAD sur 14 403 tickets |
| Anomalies à vérifier | 145 |
| Heure de pointe | 18 h |

| Modèle (jeu de test) | MAE | RMSE | R² | RMSE validation |
| --- | ---: | ---: | ---: | ---: |
| Gradient Boosted Trees | 3,69 | 4,71 | 0,523 | 5,74 |
| **Random Forest** (retenu) | 3,63 | 4,75 | 0,515 | 5,50 |
| Référence : moyenne historique | 3,72 | 4,94 | 0,476 | 5,58 |
| Référence : semaine précédente | 5,71 | 7,35 | -0,161 | 7,12 |

| Tests | Total | Réussis | Échoués | Ignorés | Durée |
| --- | ---: | ---: | ---: | ---: | ---: |
| Unitaires | 40 | 40 | 0 | 0 | 45 min |
| Intégration | 22 | 22 | 0 | 0 | 3 min |
<!-- resultats:fin -->

Détail complet : [docs/resultats.md](docs/resultats.md). Ces scores portent sur des données simulées : ils valident la chaîne, pas la performance dans un vrai café.

## Interfaces

| Interface | Adresse par défaut | Profil |
|---|---|---|
| Dashboard Streamlit | <http://localhost:8501> | `analytics` |
| Airflow | <http://localhost:8080> | `mlops` |
| MLflow | <http://localhost:5000> | `mlops` |
| Grafana | <http://localhost:3000> | `monitoring` |
| Kafka Connect (API) | <http://localhost:8083> | `core` |

Les ports réels sont dans `.env`. Les identifiants d'Airflow et de Grafana aussi (`AIRFLOW_ADMIN_*`, `GRAFANA_ADMIN_*`).

Captures réelles de la plateforme : [docs/images/captures/](docs/images/captures/). Déroulé de présentation : [docs/demo.md](docs/demo.md).

## Tests

```powershell
.\scripts\run_tests.ps1 -Suite unit          # sans service ; lakehouse temporaire
.\scripts\run_tests.ps1 -Suite integration   # services réels
```

Les tests unitaires couvrent la génération, les schémas, la qualité, le dédoublonnage, les retards, les KPI, le cube, l'absence de fuite temporelle et l'entraînement. Les tests d'intégration insèrent une vente dans PostgreSQL et la suivent jusqu'à Gold, puis l'annulent et la suppriment. Sorties conservées dans `reports/tests/`.

## Gouvernance

[Catalogue](governance/data_catalog.md) · [Dictionnaire](governance/data_dictionary.md) · [Lignage](governance/data_lineage.md) · [Sécurité](governance/security.md) · [Données personnelles](governance/rgpd.md)

## Limites et perspectives

**Limites** : données simulées ; une seule machine, sans tolérance aux pannes ; historique de 42 jours, trop court pour la saisonnalité annuelle ; Kafka sans chiffrement ; latence dépendante de la puissance du poste ; scripts Bash et Makefile non testés sous Linux.

**Perspectives** : connecter un vrai café pilote après accord écrit ; exécuter les profils volumineux sur un cluster ; stockage objet ; identification du produit par la caméra ; alertes envoyées au gérant ; prévision à plusieurs heures.

## Dépannage

| Symptôme | Solution |
|---|---|
| « Port occupé » | `check_environment.ps1` indique lequel. Changez la variable dans `.env`. |
| Un conteneur s'arrête avec le code 137 | Mémoire insuffisante : fermez des profils, ou réduisez `SPARK_DRIVER_MEMORY`. |
| Dashboard « Résultat pas encore calculé » | `.\scripts\run_batch.ps1` |
| Page temps réel vide | `docker compose logs --tail 50 streaming`, puis `.\scripts\run_streaming.ps1` |
| Connecteur Debezium arrêté | `docker compose --profile core up connect-init` le réenregistre. |
| Mots de passe changés après le premier démarrage | PostgreSQL garde ceux de sa création : remettez l'ancien `.env`. |
| Heures décalées d'une heure | Le Maroc est à UTC+0 depuis le 20 septembre 2026. Vérifiez les mises à jour de fuseau du poste ; la plateforme utilise la base tzdata de ses images. |

## Équipe

| Membre | Partie |
|---|---|
| Alaa BOUALI | Ingestion et lakehouse : simulation, Kafka, Debezium, Bronze, Silver, streaming, qualité |
| Yahya CHEIKH LAHLOU | Orchestration et restitution : Airflow, MLflow, dashboard, Grafana, gouvernance |
| Yassine HANNAOUI | Analyse et machine learning : adaptateur caméra, Gold, entrepôt, cube OLAP, modèles |

Détail des tâches : [fiche de contribution](reports/fiche_contribution.docx).
