# Modèle de prévision de la demande

## Objectif et limites

Prédire, pour chaque café, le **nombre de boissons qui seront servies pendant la prochaine heure d'ouverture**, afin d'aider à planifier les stocks et le personnel.

Ce modèle Spark MLlib est indépendant du modèle de vision de CaféVision (détection de tasses et de bouteilles). Il n'utilise aucune image : seulement les comptages horaires de la couche Gold.

- Les données d'entraînement sont **synthétiques**. Les scores mesurent la capacité à apprendre le comportement simulé, pas la performance attendue dans un vrai café.
- L'horizon est d'une heure. Le modèle ne prévoit ni le type de boisson, ni le chiffre d'affaires.
- Le profil DEMO ne couvre que 42 jours : la saisonnalité annuelle ne peut pas être apprise.
- Un café absent de l'entraînement est accepté, mais sa prévision est peu fiable.

## État du modèle

<!-- resultats:debut -->
Entraînement du 2026-12-22 10:30 UTC sur le dataset synthétique `demo-d07f295f5a`.

- Entraînement et validation : 1428 lignes, du 2026-11-14 au 2026-12-13
- Test : 248 lignes, du 2026-12-13 au 2026-12-18
- Modèle retenu d'après la validation : **`random_forest`**

| Modèle | MAE | RMSE | R² | RMSE validation | Hyperparamètres |
|---|---:|---:|---:|---:|---|
| gbt | 3.694 | 4.711 | 0.523 | 5.742 | maxIter=40, maxDepth=4, stepSize=0.1 |
| **random_forest** | 3.632 | 4.750 | 0.515 | 5.497 | numTrees=100, maxDepth=8, minInstancesPerNode=5 |
| moyenne_historique | 3.719 | 4.940 | 0.476 | 5.578 | colonne=hist_avg_cafe_hour |
| semaine_precedente | 5.710 | 7.352 | -0.161 | 7.121 | colonne=served_lag_168 |

Sur le test, la RMSE du modèle retenu est 3.8 % plus basse que celle de la meilleure référence.
<!-- resultats:fin -->

## Modèles comparés

| Nom | Type | Rôle |
|---|---|---|
| `random_forest` | Random Forest Regressor (Spark MLlib) | Modèle principal |
| `gbt` | Gradient Boosted Trees Regressor (Spark MLlib) | Modèle complémentaire |
| `moyenne_historique` | Moyenne passée du même café, même heure, semaine ou week-end | Référence |
| `semaine_precedente` | Valeur observée 7 jours plus tôt à la même heure | Référence |

Un modèle appris n'est utile que s'il fait mieux que les deux références.

## Variables

| Famille | Variables |
|---|---|
| Calendrier | `target_hour`, `day_of_week`, `day_of_month`, `month`, `is_weekend` |
| Cycliques | `hour_sin`, `hour_cos`, `dow_sin`, `dow_cos` |
| Services passés | `served_lag_1`, `served_lag_24`, `served_lag_168` |
| Ventes passées | `billed_lag_1`, `billed_lag_24` |
| Moyennes mobiles | `rolling_3h`, `rolling_24h` |
| Moyennes historiques | `hist_avg_cafe`, `hist_avg_cafe_hour` |
| Établissement | `cafe_id`, encodé en one-hot |

Toutes ces variables sont connues avant le début de l'heure cible. Un test modifie le futur et vérifie qu'aucune variable passée ne change.

La grille horaire distingue les heures `observe`, `ferme`, `sans_donnees` (panne de caméra, journée non collectée) et `futur`. Seules les heures `observe` servent à l'entraînement : une panne n'est donc pas apprise comme une absence de clients.

## Protocole d'entraînement

1. Garder les heures d'ouverture observées disposant de 7 jours d'historique, sur la période consolidée par le chemin batch.
2. Couper dans l'ordre du temps : 70 % entraînement, 15 % validation, 15 % test.
3. Choisir les hyperparamètres d'après la RMSE de validation.
4. Réentraîner sur entraînement + validation.
5. Mesurer MAE, RMSE et R² une seule fois sur le test.
6. Recharger le modèle sauvegardé et vérifier qu'il reproduit la RMSE enregistrée.

Les hyperparamètres et la graine se trouvent dans `configs/application.yaml`, section `ml`.

## Commandes

```bash
docker compose run --rm spark python -m processing.pipeline features
docker compose run --rm spark python -m processing.pipeline train
docker compose run --rm spark python -m processing.pipeline evaluate
docker compose run --rm spark python -m processing.pipeline predict
```

Les prévisions sont écrites dans `gold_predictions`, puis publiées dans PostgreSQL. Les exécutions sont comparables dans MLflow, expérience `CafeVision_Demand_Forecasting`.

## Fichiers

| Fichier | Rôle |
|---|---|
| `machine_learning/feature_engineering.py` | Grille horaire, variables, découpage chronologique |
| `machine_learning/train_model.py` | Pipeline Spark ML, sélection et entraînement |
| `machine_learning/evaluate_model.py` | Métriques, graphiques, contrôle du modèle rechargé |
| `machine_learning/predict.py` | Prévision de la prochaine heure |
| `machine_learning/mlflow_tracking.py` | Suivi des exécutions |
| `machine_learning/model_card.py` | Mise à jour de la section « État du modèle » |

## Publication sur Git

Les modèles entraînés, les artefacts MLflow et les données volumineuses ne sont pas versionnés : ils se trouvent dans des volumes Docker et se régénèrent avec les commandes ci-dessus. Les poids YOLO et les vidéos de CaféVision restent dans l'ancien projet.
