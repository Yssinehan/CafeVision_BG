# Catalogue de données

Le détail des colonnes est dans [data_dictionary.md](data_dictionary.md), généré à partir des schémas réels des tables Delta. Le même contenu est consultable et filtrable dans la page Administration du dashboard (table `catalog.data_dictionary`).

| Couche | Tables | Usage | Écrit par | Lu par |
|---|---|---|---|---|
| Source | `pos.cafes`, `pos.products`, `pos.transactions`, `pos.transaction_items` | Base de caisse | Simulation (`pos_app`) | Debezium |
| Source | `data/raw/*` | Historique synthétique | `generators` | Spark batch |
| Bronze | `camera_events`, `transactions`, `transaction_items` | Donnée brute | Spark batch et streaming | Contrôle qualité |
| Quarantaine | `rejected_records` | Lignes rejetées | Contrôle qualité | Analyse |
| Silver | `camera_events`, `transactions`, `transaction_items`, `ref_cafes`, `ref_products`, `_ledger` | Donnée fiable | Spark | Gold |
| Gold, étoile | 6 dimensions, 5 tables de faits | Analyse détaillée | Spark SQL | PostgreSQL `dw` |
| Gold, agrégats | `gold_*` | KPI, anomalies, prévisions | Spark SQL, MLlib | PostgreSQL `gold` |
| Gold, cube | `cube_sales`, `cube_city_category_month`, `rollup_time` | OLAP | Spark SQL | PostgreSQL `cube` |
| Supervision | `monitoring.*` | Exécutions, qualité, volumes, modèles | Toutes les étapes | Grafana, dashboard |

## Responsabilités proposées

| Domaine | Responsable des données | Rôle |
|---|---|---|
| Ventes et tickets | Gérant de l'établissement | Valide les règles de calcul du chiffre d'affaires |
| Comptages caméra | Responsable CaféVision | Valide la qualité des détections |
| Plateforme | Équipe data | Disponibilité, qualité, conservation |

Ces rôles sont une proposition d'organisation : aucun établissement réel n'est impliqué dans ce prototype.

## Conservation proposée

Les durées sont réglées dans [configs/application.yaml](../configs/application.yaml), section `retention`, et appliquées par `python -m processing.pipeline retention`. Elles doivent être validées avant tout usage réel, notamment pour les pièces comptables.
