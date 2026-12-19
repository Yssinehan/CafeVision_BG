# Dictionnaire de donnees

Genere par `python -m governance.catalog` a partir des schemas reels des tables Delta.


## bronze.camera_events

Evenements camera bruts, charge utile JSON d'origine.

- **Source** : Kafka cafevision.camera.events ; data/raw/camera_events
- **Cle** : bronze_id
- **Contraintes** : Ajout seul
- **Mise a jour** : Batch a la demande ou chaque nuit ; streaming toutes les 20 s
- **Sensibilite** : Faible : aucune image ni identite
- **Regles de qualite** : Aucun filtre (donnee brute)
- **Conservation proposee** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| bronze_id | string |  |
| payload | string | Charge utile JSON telle que recue |
| op | string |  |
| lsn | bigint | Position dans le journal PostgreSQL (ordre des versions CDC) |
| source_ts | timestamp |  |
| event_timestamp | timestamp |  |
| ingestion_timestamp | timestamp |  |
| source_system | string |  |
| source_type | string |  |
| kafka_topic | string |  |
| kafka_partition | int |  |
| kafka_offset | bigint |  |
| batch_id | string |  |
| schema_version | string |  |

## bronze.transactions

Tickets de caisse bruts (enveloppes Debezium depliees).

- **Source** : PostgreSQL pos.transactions via Debezium ; data/raw/transactions
- **Cle** : bronze_id
- **Contraintes** : Ajout seul
- **Mise a jour** : Batch a la demande ou chaque nuit ; streaming toutes les 20 s
- **Sensibilite** : Interne : donnees commerciales
- **Regles de qualite** : Aucun filtre (donnee brute)
- **Conservation proposee** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| bronze_id | string |  |
| payload | string | Charge utile JSON telle que recue |
| op | string |  |
| lsn | bigint | Position dans le journal PostgreSQL (ordre des versions CDC) |
| source_ts | timestamp |  |
| event_timestamp | timestamp |  |
| ingestion_timestamp | timestamp |  |
| source_system | string |  |
| source_type | string |  |
| kafka_topic | string |  |
| kafka_partition | int |  |
| kafka_offset | bigint |  |
| batch_id | string |  |
| schema_version | string |  |

## bronze.transaction_items

Lignes de ticket brutes.

- **Source** : PostgreSQL pos.transaction_items via Debezium ; data/raw/transaction_items
- **Cle** : bronze_id
- **Contraintes** : Ajout seul
- **Mise a jour** : Batch a la demande ou chaque nuit ; streaming toutes les 20 s
- **Sensibilite** : Interne
- **Regles de qualite** : Aucun filtre (donnee brute)
- **Conservation proposee** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| bronze_id | string |  |
| payload | string | Charge utile JSON telle que recue |
| op | string |  |
| lsn | bigint | Position dans le journal PostgreSQL (ordre des versions CDC) |
| source_ts | timestamp |  |
| event_timestamp | timestamp |  |
| ingestion_timestamp | timestamp |  |
| source_system | string |  |
| source_type | string |  |
| kafka_topic | string |  |
| kafka_partition | int |  |
| kafka_offset | bigint |  |
| batch_id | string |  |
| schema_version | string |  |

## silver.camera_events

Evenements camera valides, derniere version par chemin Lambda.

- **Source** : bronze.camera_events
- **Cle** : lambda_path + event_id
- **Contraintes** : event_id non nul, confiance entre 0 et 1
- **Mise a jour** : Apres chaque lot Bronze
- **Sensibilite** : Faible
- **Regles de qualite** : Suite camera_events (13 regles)
- **Conservation proposee** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| bronze_id | string |  |
| op | string |  |
| lsn | bigint | Position dans le journal PostgreSQL (ordre des versions CDC) |
| source_ts | timestamp |  |
| source_type | string |  |
| batch_id | string |  |
| ingestion_timestamp | timestamp |  |
| event_id | string | Identifiant unique et stable d'un franchissement valide |
| cafe_id | string | Identifiant du cafe |
| camera_id | string |  |
| session_id | string |  |
| object_type | string |  |
| track_id | bigint |  |
| confidence | double | Confiance du modele de detection, entre 0 et 1 |
| direction | string |  |
| countable | boolean | Vrai si l'evenement peut compter comme un service |
| event_type | string |  |
| source | string |  |
| event_ts | timestamp | Horodatage de reference en UTC |
| is_service | boolean |  |
| is_late | boolean |  |
| version_ts | timestamp | Horodatage de version utilise pour garder la derniere correction |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 a 23 |
| lambda_path | string | Chemin d'arrivee - batch ou stream |
| processed_at | timestamp |  |

## silver.transactions

Tickets valides, derniere version, suppressions marquees.

- **Source** : bronze.transactions
- **Cle** : lambda_path + transaction_id
- **Contraintes** : Statut autorise, remboursement <= total
- **Mise a jour** : Apres chaque lot Bronze
- **Sensibilite** : Interne
- **Regles de qualite** : Suite transactions (14 regles)
- **Conservation proposee** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| bronze_id | string |  |
| op | string |  |
| lsn | bigint | Position dans le journal PostgreSQL (ordre des versions CDC) |
| source_ts | timestamp |  |
| source_type | string |  |
| batch_id | string |  |
| ingestion_timestamp | timestamp |  |
| transaction_id | string |  |
| cafe_id | string | Identifiant du cafe |
| status | string |  |
| total_amount | decimal(12,2) |  |
| refund_amount | decimal(12,2) |  |
| currency | string |  |
| payment_method | string |  |
| version_ts | timestamp | Horodatage de version utilise pour garder la derniere correction |
| is_deleted | boolean |  |
| event_ts | timestamp | Horodatage de reference en UTC |
| is_late | boolean |  |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 a 23 |
| lambda_path | string | Chemin d'arrivee - batch ou stream |
| processed_at | timestamp |  |

## silver.transaction_items

Lignes de ticket valides.

- **Source** : bronze.transaction_items
- **Cle** : lambda_path + item_id
- **Contraintes** : Montant = quantite x prix - remise
- **Mise a jour** : Apres chaque lot Bronze
- **Sensibilite** : Interne
- **Regles de qualite** : Suite transaction_items (13 regles)
- **Conservation proposee** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| bronze_id | string |  |
| op | string |  |
| lsn | bigint | Position dans le journal PostgreSQL (ordre des versions CDC) |
| source_ts | timestamp |  |
| source_type | string |  |
| batch_id | string |  |
| ingestion_timestamp | timestamp |  |
| item_id | string |  |
| transaction_id | string |  |
| product_id | string |  |
| quantity | int |  |
| unit_price | decimal(12,2) |  |
| discount_amount | decimal(12,2) |  |
| line_amount | decimal(12,2) |  |
| is_offered | boolean |  |
| version_ts | timestamp | Horodatage de version utilise pour garder la derniere correction |
| is_deleted | boolean |  |
| lambda_path | string | Chemin d'arrivee - batch ou stream |
| processed_at | timestamp |  |

## silver.ref_cafes

Referentiel des cafes (fictifs).

- **Source** : data/raw/cafes.csv
- **Cle** : cafe_id
- **Contraintes** : Unique
- **Mise a jour** : Apres chaque lot Bronze
- **Sensibilite** : Publique
- **Regles de qualite** : Controle par cle
- **Conservation proposee** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du cafe |
| cafe_name | string |  |
| city | string |  |
| region | string |  |
| latitude | double |  |
| longitude | double |  |
| opening_hour | int |  |
| closing_hour | int |  |
| camera_id | string |  |

## silver.ref_products

Referentiel des produits et prix simules.

- **Source** : data/raw/products.csv
- **Cle** : product_id
- **Contraintes** : Unique
- **Mise a jour** : Apres chaque lot Bronze
- **Sensibilite** : Publique
- **Regles de qualite** : Controle par cle
- **Conservation proposee** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| product_id | string |  |
| product_name | string |  |
| category | string |  |
| unit_price | double |  |

## silver._ledger

Registre des partitions batch deja integrees.

- **Source** : Pipeline
- **Cle** : entity + batch_id
- **Contraintes** : Ajout seul
- **Mise a jour** : Apres chaque lot Bronze
- **Sensibilite** : Technique
- **Regles de qualite** : Sans objet
- **Conservation proposee** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| entity | string |  |
| batch_id | string |  |

## quarantine.rejected_records

Lignes rejetees avec leurs motifs.

- **Source** : Controle d'entree Silver
- **Cle** : bronze_id
- **Contraintes** : reject_reasons non vide
- **Mise a jour** : Au rejet
- **Sensibilite** : Interne
- **Regles de qualite** : Analyse manuelle
- **Conservation proposee** : 90 jours

| Colonne | Type | Description |
|---|---|---|
| bronze_id | string |  |
| entity | string |  |
| record_key | string |  |
| payload | string | Charge utile JSON telle que recue |
| reject_reasons | array<string> | Regles critiques non respectees |
| source_type | string |  |
| batch_id | string |  |
| quarantined_at | timestamp |  |

## gold.fact_services

Boissons servies observees, batch et streaming reconcilies.

- **Source** : silver.camera_events
- **Cle** : event_id
- **Contraintes** : Un franchissement valide = une ligne
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Faible
- **Regles de qualite** : Unicite testee
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| event_id | string | Identifiant unique et stable d'un franchissement valide |
| date_key | int |  |
| time_key | int |  |
| cafe_id | string | Identifiant du cafe |
| camera_id | string |  |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 a 23 |
| event_ts | timestamp | Horodatage de reference en UTC |
| object_type | string |  |
| session_id | string |  |
| track_id | bigint |  |
| confidence | double | Confiance du modele de detection, entre 0 et 1 |
| source | string |  |
| is_late | boolean |  |
| lambda_origin | string | Chemin d'origine - batch, stream ou both |
| processed_at | timestamp |  |

## gold.fact_sales

Lignes de vente nettes des annulations, remises et remboursements.

- **Source** : silver.transactions + silver.transaction_items
- **Cle** : item_id
- **Contraintes** : Jointure N-1 vers le ticket
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Unicite testee
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| item_id | string |  |
| transaction_id | string |  |
| date_key | int |  |
| time_key | int |  |
| cafe_id | string | Identifiant du cafe |
| product_id | string |  |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 a 23 |
| transaction_ts | timestamp |  |
| status | string |  |
| payment_method | string |  |
| quantity | int |  |
| billed_quantity | int | Boissons facturees (hors offertes, annulees, remboursees en totalite) |
| offered_quantity | int |  |
| cancelled_quantity | int |  |
| unit_price | decimal(12,2) |  |
| discount_amount | decimal(12,2) |  |
| line_amount | decimal(12,2) |  |
| net_amount | decimal(12,2) | Montant net des remises, annulations et remboursements (MAD) |
| is_valid | boolean |  |
| is_late | boolean |  |
| lambda_origin | string | Chemin d'origine - batch, stream ou both |
| processed_at | timestamp |  |

## gold.fact_reconciliation

Fait de rapprochement services / ventes.

- **Source** : gold.gold_transaction_reconciliation
- **Cle** : cafe_id + date_key + time_key
- **Contraintes** : Une ligne par cafe et heure
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Unicite testee
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| date_key | int |  |
| time_key | int |  |
| cafe_id | string | Identifiant du cafe |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| served_drinks | bigint |  |
| billed_drinks | bigint |  |
| offered_drinks | bigint |  |
| cancelled_drinks | bigint |  |
| revenue | decimal(14,2) |  |
| gap | bigint | Boissons servies - boissons facturees |
| unexplained_gap | bigint | Ecart diminue des boissons offertes enregistrees |
| is_comparable | boolean | Faux si des ventes existent sans aucun service observe |
| gap_status | string | provisoire avant expiration de la tolerance, confirme ensuite |
| estimated_loss | double | Estimation au prix moyen du cafe ce jour-la (produit inconnu) |

## gold.fact_anomalies

Fait des anomalies.

- **Source** : gold.gold_anomalies
- **Cle** : anomaly_id
- **Contraintes** : Identifiant deterministe
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne : ne designe jamais un employe
- **Regles de qualite** : Unicite testee
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| date_key | int |  |
| time_key | int |  |
| cafe_id | string | Identifiant du cafe |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| anomaly_id | string |  |
| anomaly_type | string |  |
| priority | string |  |
| magnitude | double |  |
| estimated_loss | double | Estimation au prix moyen du cafe ce jour-la (produit inconnu) |
| gap_status | string | provisoire avant expiration de la tolerance, confirme ensuite |

## gold.fact_predictions

Fait des previsions.

- **Source** : gold.gold_predictions
- **Cle** : cafe_id + date_key + time_key + model_name + prediction_type
- **Contraintes** : Prevision >= 0
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Unicite testee
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| date_key | int |  |
| time_key | int |  |
| cafe_id | string | Identifiant du cafe |
| model_name | string |  |
| prediction_type | string |  |
| predicted_drinks | double |  |
| actual_drinks | double |  |
| training_id | string |  |

## gold.dim_date

Calendrier.

- **Source** : Calcule
- **Cle** : date_key
- **Contraintes** : Unique
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Publique
- **Regles de qualite** : Sans objet
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| date_key | int |  |
| full_date | date |  |
| year | int |  |
| quarter | int |  |
| month | int |  |
| year_month | string |  |
| iso_week | int |  |
| iso_year | int |  |
| day | int |  |
| day_of_week | int |  |
| is_weekend | boolean |  |

## gold.dim_time

Heures de la journee.

- **Source** : Calcule
- **Cle** : time_key
- **Contraintes** : 0 a 23
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Publique
- **Regles de qualite** : Sans objet
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| time_key | int |  |
| hour | int |  |
| day_part | string |  |

## gold.dim_cafe

Cafes.

- **Source** : silver.ref_cafes
- **Cle** : cafe_id
- **Contraintes** : SCD type 1
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Publique
- **Regles de qualite** : Controle par cle
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du cafe |
| cafe_name | string |  |
| location_id | string |  |
| opening_hour | int |  |
| closing_hour | int |  |

## gold.dim_product

Produits.

- **Source** : silver.ref_products
- **Cle** : product_id
- **Contraintes** : SCD type 1
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Publique
- **Regles de qualite** : Controle par cle
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| product_id | string |  |
| product_name | string |  |
| category | string |  |
| unit_price | double |  |

## gold.dim_location

Villes et regions.

- **Source** : silver.ref_cafes
- **Cle** : location_id
- **Contraintes** : Unique
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Publique
- **Regles de qualite** : Controle par cle
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| location_id | string |  |
| city | string |  |
| region | string |  |
| latitude | double |  |
| longitude | double |  |

## gold.dim_camera

Cameras installees.

- **Source** : silver.ref_cafes
- **Cle** : camera_id
- **Contraintes** : Unique
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Controle par cle
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| camera_id | string |  |
| cafe_id | string | Identifiant du cafe |

## gold.gold_service_counts

Boissons servies par heure et type d'objet.

- **Source** : gold.fact_services
- **Cle** : cafe_id + business_date + business_hour + object_type
- **Contraintes** : Comptages >= 0
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Heritee de Silver
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du cafe |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 a 23 |
| object_type | string |  |
| served_drinks | bigint |  |
| avg_confidence | double |  |
| late_events | bigint |  |

## gold.gold_hourly_sales

Ventes horaires par cafe.

- **Source** : gold.fact_sales
- **Cle** : cafe_id + business_date + business_hour
- **Contraintes** : Montants nets
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Heritee de Silver
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du cafe |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 a 23 |
| billed_drinks | bigint |  |
| offered_drinks | bigint |  |
| cancelled_drinks | bigint |  |
| revenue | decimal(14,2) |  |
| all_tickets | bigint |  |
| cancelled_tickets | bigint |  |
| tickets | bigint |  |
| avg_basket | decimal(15,2) |  |

## gold.gold_daily_sales

Ventes journalieres par cafe.

- **Source** : gold.fact_sales
- **Cle** : cafe_id + business_date
- **Contraintes** : Montants nets
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Heritee de Silver
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du cafe |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| billed_drinks | bigint |  |
| offered_drinks | bigint |  |
| cancelled_drinks | bigint |  |
| revenue | decimal(14,2) |  |
| all_tickets | bigint |  |
| cancelled_tickets | bigint |  |
| tickets | bigint |  |
| avg_basket | decimal(15,2) |  |

## gold.gold_product_performance

Ventes par jour, cafe et produit.

- **Source** : gold.fact_sales
- **Cle** : cafe_id + business_date + product_id
- **Contraintes** : Montants nets
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Heritee de Silver
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| product_id | string |  |
| cafe_id | string | Identifiant du cafe |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| billed_drinks | bigint |  |
| revenue | decimal(14,2) |  |
| product_name | string |  |
| category | string |  |

## gold.gold_cafe_performance

Performance cumulee des cafes.

- **Source** : gold.gold_transaction_reconciliation
- **Cle** : cafe_id
- **Contraintes** : Une ligne par cafe
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Heritee de Silver
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du cafe |
| revenue | decimal(16,2) |  |
| tickets | bigint |  |
| served_drinks | bigint |  |
| billed_drinks | bigint |  |
| offered_drinks | bigint |  |
| active_days | bigint |  |
| gap | bigint | Boissons servies - boissons facturees |
| estimated_loss | double | Estimation au prix moyen du cafe ce jour-la (produit inconnu) |
| gap_rate_pct | double | Ecart / boissons servies x 100, NULL si aucune boisson servie |
| avg_basket | decimal(17,2) |  |
| revenue_per_day | decimal(17,2) |  |
| revenue_rank | int |  |
| cafe_name | string |  |
| city | string |  |
| region | string |  |
| latitude | double |  |
| longitude | double |  |

## gold.gold_transaction_reconciliation

Boissons servies et facturees, ecart, statut provisoire ou confirme.

- **Source** : gold.fact_services + gold.fact_sales
- **Cle** : cafe_id + business_date + business_hour
- **Contraintes** : Taux NULL si aucune boisson servie
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Scenario metier teste
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du cafe |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 a 23 |
| window_start_utc | timestamp |  |
| window_end_utc | timestamp |  |
| served_drinks | bigint |  |
| billed_drinks | bigint |  |
| offered_drinks | bigint |  |
| cancelled_drinks | bigint |  |
| tickets | bigint |  |
| all_tickets | bigint |  |
| cancelled_tickets | bigint |  |
| revenue | decimal(14,2) |  |
| gap | bigint | Boissons servies - boissons facturees |
| gap_rate_pct | double | Ecart / boissons servies x 100, NULL si aucune boisson servie |
| unexplained_gap | bigint | Ecart diminue des boissons offertes enregistrees |
| is_comparable | boolean | Faux si des ventes existent sans aucun service observe |
| gap_status | string | provisoire avant expiration de la tolerance, confirme ensuite |
| estimated_loss | double | Estimation au prix moyen du cafe ce jour-la (produit inconnu) |
| estimated_loss_low | double |  |
| estimated_loss_high | double |  |
| computed_at | timestamp |  |

## gold.gold_anomalies

Ecarts a verifier, priorite et causes possibles.

- **Source** : gold.gold_transaction_reconciliation
- **Cle** : anomaly_id
- **Contraintes** : Ne constitue pas une preuve de fraude
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne : ne designe jamais un employe
- **Regles de qualite** : Seuils configurables
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du cafe |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 a 23 |
| anomaly_type | string |  |
| magnitude | double |  |
| served_drinks | bigint |  |
| billed_drinks | bigint |  |
| offered_drinks | bigint |  |
| estimated_loss | double | Estimation au prix moyen du cafe ce jour-la (produit inconnu) |
| estimated_loss_low | double |  |
| estimated_loss_high | double |  |
| gap_status | string | provisoire avant expiration de la tolerance, confirme ensuite |
| priority | string |  |
| anomaly_id | string |  |
| possible_causes | string |  |
| computed_at | timestamp |  |

## gold.gold_demand_features

Variables du modele de prevision, grille horaire complete.

- **Source** : gold.gold_transaction_reconciliation
- **Cle** : cafe_id + idx
- **Contraintes** : Uniquement des valeurs anterieures a l'heure cible
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Absence de fuite testee
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du cafe |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| idx | int |  |
| data_status | string |  |
| is_open | boolean |  |
| has_full_history | boolean |  |
| served_drinks | double |  |
| target_hour | int |  |
| day_of_week | int |  |
| day_of_month | int |  |
| month | int |  |
| is_weekend | double |  |
| hour_sin | double |  |
| hour_cos | double |  |
| dow_sin | double |  |
| dow_cos | double |  |
| served_lag_1 | double |  |
| served_lag_24 | double |  |
| served_lag_168 | double |  |
| billed_lag_1 | double |  |
| billed_lag_24 | double |  |
| rolling_3h | double |  |
| rolling_24h | double |  |
| hist_avg_cafe | double |  |
| hist_avg_cafe_hour | double |  |
| computed_at | timestamp |  |

## gold.gold_predictions

Previsions et retour sur la periode de test.

- **Source** : Modeles Spark MLlib
- **Cle** : cafe_id + business_date + target_hour + model_name + prediction_type
- **Contraintes** : Prevision >= 0
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Comparaison au reel
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du cafe |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| target_hour | int |  |
| model_name | string |  |
| prediction_type | string |  |
| predicted_drinks | double |  |
| actual_drinks | double |  |
| is_champion | boolean |  |
| training_id | string |  |
| predicted_at | timestamp |  |

## gold.gold_kpi_summary

Indicateurs cles par cafe et pour la chaine (ALL).

- **Source** : Tables Gold
- **Cle** : cafe_id
- **Contraintes** : Une ligne par cafe + ALL
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Scenario metier teste
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du cafe |
| served_drinks | bigint |  |
| billed_drinks | bigint |  |
| offered_drinks | bigint |  |
| revenue | decimal(16,2) |  |
| tickets | bigint |  |
| active_days | bigint |  |
| gap_drinks | bigint |  |
| comparable_served | bigint |  |
| gap_windows | bigint |  |
| estimated_loss | double | Estimation au prix moyen du cafe ce jour-la (produit inconnu) |
| estimated_loss_low | double |  |
| estimated_loss_high | double |  |
| anomalies | bigint |  |
| peak_hour | int |  |
| top_product_id | string |  |
| gap_rate_pct | double | Ecart / boissons servies x 100, NULL si aucune boisson servie |
| avg_basket | decimal(17,2) |  |
| revenue_per_day | decimal(17,2) |  |
| computed_at | timestamp |  |

## gold.gold_lambda_overlap

Recouvrement des chemins batch et streaming.

- **Source** : gold.fact_sales + gold.fact_services
- **Cle** : business_date + lambda_origin + fact
- **Contraintes** : Comptages
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Technique
- **Regles de qualite** : Sans objet
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| lambda_origin | string | Chemin d'origine - batch, stream ou both |
| row_count | bigint |  |
| fact | string |  |

## gold.cube_sales

Cube GROUPING SETS temps x geographie x produit.

- **Source** : gold.fact_sales + dimensions
- **Cle** : niveaux + colonnes de niveau
- **Contraintes** : 54 regroupements
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Totaux compares aux faits
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| time_level | string |  |
| geo_level | string |  |
| product_level | string |  |
| year | int |  |
| month | int |  |
| iso_year | int |  |
| iso_week | int |  |
| full_date | date |  |
| hour | int |  |
| city | string |  |
| cafe_id | string | Identifiant du cafe |
| cafe_name | string |  |
| category | string |  |
| product_id | string |  |
| product_name | string |  |
| billed_drinks | bigint |  |
| revenue | decimal(16,2) |  |
| tickets | bigint |  |

## gold.cube_city_category_month

CUBE ville x categorie x mois.

- **Source** : gold.fact_sales + dimensions
- **Cle** : city + category + year_month + grouping_level
- **Contraintes** : 8 regroupements
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Totaux compares aux faits
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| city | string |  |
| category | string |  |
| year_month | string |  |
| grouping_level | bigint |  |
| billed_drinks | bigint |  |
| revenue | decimal(16,2) |  |
| tickets | bigint |  |

## gold.rollup_time

ROLLUP annee > mois > jour > heure.

- **Source** : gold.fact_sales + dimensions
- **Cle** : year + month + full_date + hour + grouping_level
- **Contraintes** : 5 niveaux
- **Mise a jour** : Apres chaque lot Silver
- **Sensibilite** : Interne
- **Regles de qualite** : Totaux compares aux faits
- **Conservation proposee** : 3 ans (agregats)

| Colonne | Type | Description |
|---|---|---|
| year | int |  |
| month | int |  |
| full_date | date |  |
| hour | int |  |
| grouping_level | bigint |  |
| billed_drinks | bigint |  |
| revenue | decimal(16,2) |  |
| tickets | bigint |  |
