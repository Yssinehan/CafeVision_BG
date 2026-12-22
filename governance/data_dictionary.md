# Dictionnaire de données

Généré par `python -m governance.catalog` à partir des schémas réels des tables Delta.


## bronze.camera_events

Événements caméra bruts, charge utile JSON d'origine.

- **Source** : Kafka cafevision.camera.events ; data/raw/camera_events
- **Clé** : bronze_id
- **Contraintes** : Ajout seul
- **Mise à jour** : Batch à la demande ou chaque nuit ; streaming toutes les 20 s
- **Sensibilité** : Faible : aucune image ni identité
- **Règles de qualité** : Aucun filtre (donnée brute)
- **Conservation proposée** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| bronze_id | string | Empreinte unique de la ligne brute |
| payload | string | Charge utile JSON telle que reçue |
| op | string | Opération CDC - c (création), u (mise à jour), d (suppression), r (snapshot) |
| lsn | bigint | Position dans le journal PostgreSQL (ordre des versions CDC) |
| source_ts | timestamp | Horodatage dans le système source (UTC) |
| event_timestamp | timestamp | Horodatage métier lu dans le message (UTC) |
| ingestion_timestamp | timestamp | Arrivée dans Bronze (UTC) |
| source_system | string | Système producteur (caméra, caisse) |
| source_type | string | Chemin d'arrivée - batch ou stream |
| kafka_topic | string | Topic Kafka d'origine |
| kafka_partition | int | Partition Kafka d'origine |
| kafka_offset | bigint | Position du message dans la partition Kafka |
| batch_id | string | Identifiant du lot d'ingestion |
| schema_version | string | Version du schéma de l'événement |

## bronze.transactions

Tickets de caisse bruts (enveloppes Debezium dépliées).

- **Source** : PostgreSQL pos.transactions via Debezium ; data/raw/transactions
- **Clé** : bronze_id
- **Contraintes** : Ajout seul
- **Mise à jour** : Batch à la demande ou chaque nuit ; streaming toutes les 20 s
- **Sensibilité** : Interne : données commerciales
- **Règles de qualité** : Aucun filtre (donnée brute)
- **Conservation proposée** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| bronze_id | string | Empreinte unique de la ligne brute |
| payload | string | Charge utile JSON telle que reçue |
| op | string | Opération CDC - c (création), u (mise à jour), d (suppression), r (snapshot) |
| lsn | bigint | Position dans le journal PostgreSQL (ordre des versions CDC) |
| source_ts | timestamp | Horodatage dans le système source (UTC) |
| event_timestamp | timestamp | Horodatage métier lu dans le message (UTC) |
| ingestion_timestamp | timestamp | Arrivée dans Bronze (UTC) |
| source_system | string | Système producteur (caméra, caisse) |
| source_type | string | Chemin d'arrivée - batch ou stream |
| kafka_topic | string | Topic Kafka d'origine |
| kafka_partition | int | Partition Kafka d'origine |
| kafka_offset | bigint | Position du message dans la partition Kafka |
| batch_id | string | Identifiant du lot d'ingestion |
| schema_version | string | Version du schéma de l'événement |

## bronze.transaction_items

Lignes de ticket brutes.

- **Source** : PostgreSQL pos.transaction_items via Debezium ; data/raw/transaction_items
- **Clé** : bronze_id
- **Contraintes** : Ajout seul
- **Mise à jour** : Batch à la demande ou chaque nuit ; streaming toutes les 20 s
- **Sensibilité** : Interne
- **Règles de qualité** : Aucun filtre (donnée brute)
- **Conservation proposée** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| bronze_id | string | Empreinte unique de la ligne brute |
| payload | string | Charge utile JSON telle que reçue |
| op | string | Opération CDC - c (création), u (mise à jour), d (suppression), r (snapshot) |
| lsn | bigint | Position dans le journal PostgreSQL (ordre des versions CDC) |
| source_ts | timestamp | Horodatage dans le système source (UTC) |
| event_timestamp | timestamp | Horodatage métier lu dans le message (UTC) |
| ingestion_timestamp | timestamp | Arrivée dans Bronze (UTC) |
| source_system | string | Système producteur (caméra, caisse) |
| source_type | string | Chemin d'arrivée - batch ou stream |
| kafka_topic | string | Topic Kafka d'origine |
| kafka_partition | int | Partition Kafka d'origine |
| kafka_offset | bigint | Position du message dans la partition Kafka |
| batch_id | string | Identifiant du lot d'ingestion |
| schema_version | string | Version du schéma de l'événement |

## silver.camera_events

Événements caméra valides, dernière version par chemin Lambda.

- **Source** : bronze.camera_events
- **Clé** : lambda_path + event_id
- **Contraintes** : event_id non nul, confiance entre 0 et 1
- **Mise à jour** : Après chaque lot Bronze
- **Sensibilité** : Faible
- **Règles de qualité** : Suite camera_events (13 règles)
- **Conservation proposée** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| bronze_id | string | Empreinte unique de la ligne brute |
| op | string | Opération CDC - c (création), u (mise à jour), d (suppression), r (snapshot) |
| lsn | bigint | Position dans le journal PostgreSQL (ordre des versions CDC) |
| source_ts | timestamp | Horodatage dans le système source (UTC) |
| source_type | string | Chemin d'arrivée - batch ou stream |
| batch_id | string | Identifiant du lot d'ingestion |
| ingestion_timestamp | timestamp | Arrivée dans Bronze (UTC) |
| event_id | string | Identifiant unique et stable d'un franchissement valide |
| cafe_id | string | Identifiant du café |
| camera_id | string | Identifiant de la caméra |
| session_id | string | Session d'analyse vidéo |
| object_type | string | Objet détecté - cup, bottle ou glass (le type de boisson reste inconnu) |
| track_id | bigint | Identifiant de suivi attribué par ByteTrack |
| confidence | double | Confiance du modèle de détection, entre 0 et 1 |
| direction | string | Sens du franchissement - service, return ou unknown |
| countable | boolean | Vrai si l'événement peut compter comme un service |
| event_type | string | Type d'événement |
| source | string | Origine de l'événement (simulation, export CaféVision, temps réel) |
| event_ts | timestamp | Horodatage de référence en UTC |
| is_service | boolean | Vrai si l'événement compte comme une boisson servie |
| is_late | boolean | Vrai si la donnée est arrivée en retard |
| version_ts | timestamp | Horodatage de version utilise pour garder la dernière correction |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 à 23 |
| lambda_path | string | Chemin d'arrivée - batch ou stream |
| processed_at | timestamp | Intégration dans Silver (UTC) |

## silver.transactions

Tickets valides, dernière version, suppressions marquées.

- **Source** : bronze.transactions
- **Clé** : lambda_path + transaction_id
- **Contraintes** : Statut autorisé, remboursement <= total
- **Mise à jour** : Après chaque lot Bronze
- **Sensibilité** : Interne
- **Règles de qualité** : Suite transactions (14 règles)
- **Conservation proposée** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| bronze_id | string | Empreinte unique de la ligne brute |
| op | string | Opération CDC - c (création), u (mise à jour), d (suppression), r (snapshot) |
| lsn | bigint | Position dans le journal PostgreSQL (ordre des versions CDC) |
| source_ts | timestamp | Horodatage dans le système source (UTC) |
| source_type | string | Chemin d'arrivée - batch ou stream |
| batch_id | string | Identifiant du lot d'ingestion |
| ingestion_timestamp | timestamp | Arrivée dans Bronze (UTC) |
| transaction_id | string | Identifiant du ticket |
| cafe_id | string | Identifiant du café |
| status | string | Statut du ticket ou de l'anomalie |
| total_amount | decimal(12,2) | Montant total du ticket (MAD) |
| refund_amount | decimal(12,2) | Montant remboursé (MAD) |
| currency | string | Devise |
| payment_method | string | Moyen de paiement |
| version_ts | timestamp | Horodatage de version utilise pour garder la dernière correction |
| is_deleted | boolean | Vrai si la ligne a été supprimée dans la base source |
| event_ts | timestamp | Horodatage de référence en UTC |
| is_late | boolean | Vrai si la donnée est arrivée en retard |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 à 23 |
| lambda_path | string | Chemin d'arrivée - batch ou stream |
| processed_at | timestamp | Intégration dans Silver (UTC) |

## silver.transaction_items

Lignes de ticket valides.

- **Source** : bronze.transaction_items
- **Clé** : lambda_path + item_id
- **Contraintes** : Montant = quantité x prix - remise
- **Mise à jour** : Après chaque lot Bronze
- **Sensibilité** : Interne
- **Règles de qualité** : Suite transaction_items (13 règles)
- **Conservation proposée** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| bronze_id | string | Empreinte unique de la ligne brute |
| op | string | Opération CDC - c (création), u (mise à jour), d (suppression), r (snapshot) |
| lsn | bigint | Position dans le journal PostgreSQL (ordre des versions CDC) |
| source_ts | timestamp | Horodatage dans le système source (UTC) |
| source_type | string | Chemin d'arrivée - batch ou stream |
| batch_id | string | Identifiant du lot d'ingestion |
| ingestion_timestamp | timestamp | Arrivée dans Bronze (UTC) |
| item_id | string | Identifiant de la ligne de ticket |
| transaction_id | string | Identifiant du ticket |
| product_id | string | Identifiant du produit |
| quantity | int | Quantité saisie |
| unit_price | decimal(12,2) | Prix unitaire (MAD) |
| discount_amount | decimal(12,2) | Remise (MAD) |
| line_amount | decimal(12,2) | Montant de la ligne (MAD) |
| is_offered | boolean | Vrai si la boisson est offerte |
| version_ts | timestamp | Horodatage de version utilise pour garder la dernière correction |
| is_deleted | boolean | Vrai si la ligne a été supprimée dans la base source |
| lambda_path | string | Chemin d'arrivée - batch ou stream |
| processed_at | timestamp | Intégration dans Silver (UTC) |

## silver.ref_cafes

Référentiel des cafés (fictifs).

- **Source** : data/raw/cafes.csv
- **Clé** : cafe_id
- **Contraintes** : Unique
- **Mise à jour** : Après chaque lot Bronze
- **Sensibilité** : Publique
- **Règles de qualité** : Contrôle par clé
- **Conservation proposée** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du café |
| cafe_name | string | Nom du café |
| city | string | Ville |
| region | string | Région |
| latitude | double | Latitude approximative de la ville |
| longitude | double | Longitude approximative de la ville |
| opening_hour | int | Heure d'ouverture |
| closing_hour | int | Heure de fermeture |
| camera_id | string | Identifiant de la caméra |

## silver.ref_products

Référentiel des produits et prix simulés.

- **Source** : data/raw/products.csv
- **Clé** : product_id
- **Contraintes** : Unique
- **Mise à jour** : Après chaque lot Bronze
- **Sensibilité** : Publique
- **Règles de qualité** : Contrôle par clé
- **Conservation proposée** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| product_id | string | Identifiant du produit |
| product_name | string | Nom du produit |
| category | string | Catégorie du produit |
| unit_price | double | Prix unitaire (MAD) |

## silver._ledger

Registre des partitions batch déjà intégrées.

- **Source** : Pipeline
- **Clé** : entity + batch_id
- **Contraintes** : Ajout seul
- **Mise à jour** : Après chaque lot Bronze
- **Sensibilité** : Technique
- **Règles de qualité** : Sans objet
- **Conservation proposée** : 400 jours

| Colonne | Type | Description |
|---|---|---|
| entity | string | Type de donnée contrôlée |
| batch_id | string | Identifiant du lot d'ingestion |

## quarantine.rejected_records

Lignes rejetées avec leurs motifs.

- **Source** : Contrôle d'entrée Silver
- **Clé** : bronze_id
- **Contraintes** : reject_reasons non vide
- **Mise à jour** : Au rejet
- **Sensibilité** : Interne
- **Règles de qualité** : Analyse manuelle
- **Conservation proposée** : 90 jours

| Colonne | Type | Description |
|---|---|---|
| bronze_id | string | Empreinte unique de la ligne brute |
| entity | string | Type de donnée contrôlée |
| record_key | string | Clé métier de la ligne rejetée |
| payload | string | Charge utile JSON telle que reçue |
| reject_reasons | array<string> | Règles critiques non respectées |
| source_type | string | Chemin d'arrivée - batch ou stream |
| batch_id | string | Identifiant du lot d'ingestion |
| quarantined_at | timestamp | Mise en quarantaine (UTC) |

## gold.fact_services

Boissons servies observées, batch et streaming réconciliés.

- **Source** : silver.camera_events
- **Clé** : event_id
- **Contraintes** : Un franchissement valide = une ligne
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Faible
- **Règles de qualité** : Unicité testée
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| event_id | string | Identifiant unique et stable d'un franchissement valide |
| date_key | int | Clé de la date (AAAAMMJJ) |
| time_key | int | Clé de l'heure (0 à 23) |
| cafe_id | string | Identifiant du café |
| camera_id | string | Identifiant de la caméra |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 à 23 |
| event_ts | timestamp | Horodatage de référence en UTC |
| object_type | string | Objet détecté - cup, bottle ou glass (le type de boisson reste inconnu) |
| session_id | string | Session d'analyse vidéo |
| track_id | bigint | Identifiant de suivi attribué par ByteTrack |
| confidence | double | Confiance du modèle de détection, entre 0 et 1 |
| source | string | Origine de l'événement (simulation, export CaféVision, temps réel) |
| is_late | boolean | Vrai si la donnée est arrivée en retard |
| lambda_origin | string | Chemin d'origine - batch, stream ou both |
| processed_at | timestamp | Intégration dans Silver (UTC) |

## gold.fact_sales

Lignes de vente nettes des annulations, remises et remboursements.

- **Source** : silver.transactions + silver.transaction_items
- **Clé** : item_id
- **Contraintes** : Jointure N-1 vers le ticket
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Unicité testée
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| item_id | string | Identifiant de la ligne de ticket |
| transaction_id | string | Identifiant du ticket |
| date_key | int | Clé de la date (AAAAMMJJ) |
| time_key | int | Clé de l'heure (0 à 23) |
| cafe_id | string | Identifiant du café |
| product_id | string | Identifiant du produit |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 à 23 |
| transaction_ts | timestamp | Horodatage du ticket (UTC) |
| status | string | Statut du ticket ou de l'anomalie |
| payment_method | string | Moyen de paiement |
| quantity | int | Quantité saisie |
| billed_quantity | int | Boissons facturées (hors offertes, annulées, remboursées en totalité) |
| offered_quantity | int | Boissons offertes |
| cancelled_quantity | int | Boissons annulées ou remboursées |
| unit_price | decimal(12,2) | Prix unitaire (MAD) |
| discount_amount | decimal(12,2) | Remise (MAD) |
| line_amount | decimal(12,2) | Montant de la ligne (MAD) |
| net_amount | decimal(12,2) | Montant net des remises, annulations et remboursements (MAD) |
| is_valid | boolean | Vrai si la vente compte dans le chiffre d'affaires |
| is_late | boolean | Vrai si la donnée est arrivée en retard |
| lambda_origin | string | Chemin d'origine - batch, stream ou both |
| processed_at | timestamp | Intégration dans Silver (UTC) |

## gold.fact_reconciliation

Fait de rapprochement services / ventes.

- **Source** : gold.gold_transaction_reconciliation
- **Clé** : cafe_id + date_key + time_key
- **Contraintes** : Une ligne par café et heure
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Unicité testée
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| date_key | int | Clé de la date (AAAAMMJJ) |
| time_key | int | Clé de l'heure (0 à 23) |
| cafe_id | string | Identifiant du café |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| served_drinks | bigint | Boissons servies vues par la caméra |
| billed_drinks | bigint | Boissons facturées |
| offered_drinks | bigint | Boissons offertes enregistrées |
| cancelled_drinks | bigint | Boissons annulées |
| revenue | decimal(14,2) | Chiffre d'affaires net (MAD) |
| gap | bigint | Boissons servies - boissons facturées |
| unexplained_gap | bigint | Écart diminue des boissons offertes enregistrées |
| is_comparable | boolean | Faux si des ventes existent sans aucun service observe |
| gap_status | string | provisoire avant expiration de la tolerance, confirmé ensuite |
| estimated_loss | double | Estimation au prix moyen du café ce jour-la (produit inconnu) |

## gold.fact_anomalies

Fait des anomalies.

- **Source** : gold.gold_anomalies
- **Clé** : anomaly_id
- **Contraintes** : Identifiant déterministe
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne : ne désigne jamais un employé
- **Règles de qualité** : Unicité testée
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| date_key | int | Clé de la date (AAAAMMJJ) |
| time_key | int | Clé de l'heure (0 à 23) |
| cafe_id | string | Identifiant du café |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| anomaly_id | string | Identifiant déterministe de l'anomalie |
| anomaly_type | string | Catégorie d'anomalie à vérifier |
| priority | string | Priorité de verification - basse, moyenne ou haute |
| magnitude | double | Ampleur de l'écart |
| estimated_loss | double | Estimation au prix moyen du café ce jour-la (produit inconnu) |
| gap_status | string | provisoire avant expiration de la tolerance, confirmé ensuite |

## gold.fact_predictions

Fait des prévisions.

- **Source** : gold.gold_predictions
- **Clé** : cafe_id + date_key + time_key + model_name + prediction_type
- **Contraintes** : Prévision >= 0
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Unicité testée
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| date_key | int | Clé de la date (AAAAMMJJ) |
| time_key | int | Clé de l'heure (0 à 23) |
| cafe_id | string | Identifiant du café |
| model_name | string | Nom du modèle |
| prediction_type | string | test (évaluation) ou prochaîne_heure |
| predicted_drinks | double | Demande prévue |
| actual_drinks | double | Demande réelle |
| training_id | string | Identifiant de l'entraînement |

## gold.dim_date

Calendrier.

- **Source** : Calculé
- **Clé** : date_key
- **Contraintes** : Unique
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Publique
- **Règles de qualité** : Sans objet
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| date_key | int | Clé de la date (AAAAMMJJ) |
| full_date | date | Date |
| year | int | Année |
| quarter | int | Trimestre |
| month | int | Mois |
| year_month | string | Année et mois (AAAA-MM) |
| iso_week | int | Semaine ISO |
| iso_year | int | Année ISO |
| day | int | Jour du mois |
| day_of_week | int | Jour de la semaine, 1 = lundi |
| is_weekend | boolean | Vrai le samedi et le dimanche |

## gold.dim_time

Heures de la journée.

- **Source** : Calculé
- **Clé** : time_key
- **Contraintes** : 0 à 23
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Publique
- **Règles de qualité** : Sans objet
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| time_key | int | Clé de l'heure (0 à 23) |
| hour | int | Heure locale de 0 à 23 |
| day_part | string | Moment de la journée |

## gold.dim_cafe

Cafés.

- **Source** : silver.ref_cafes
- **Clé** : cafe_id
- **Contraintes** : SCD type 1
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Publique
- **Règles de qualité** : Contrôle par clé
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du café |
| cafe_name | string | Nom du café |
| location_id | string | Identifiant de la localisation |
| opening_hour | int | Heure d'ouverture |
| closing_hour | int | Heure de fermeture |

## gold.dim_product

Produits.

- **Source** : silver.ref_products
- **Clé** : product_id
- **Contraintes** : SCD type 1
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Publique
- **Règles de qualité** : Contrôle par clé
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| product_id | string | Identifiant du produit |
| product_name | string | Nom du produit |
| category | string | Catégorie du produit |
| unit_price | double | Prix unitaire (MAD) |

## gold.dim_location

Villes et régions.

- **Source** : silver.ref_cafes
- **Clé** : location_id
- **Contraintes** : Unique
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Publique
- **Règles de qualité** : Contrôle par clé
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| location_id | string | Identifiant de la localisation |
| city | string | Ville |
| region | string | Région |
| latitude | double | Latitude approximative de la ville |
| longitude | double | Longitude approximative de la ville |

## gold.dim_camera

Caméras installées.

- **Source** : silver.ref_cafes
- **Clé** : camera_id
- **Contraintes** : Unique
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Contrôle par clé
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| camera_id | string | Identifiant de la caméra |
| cafe_id | string | Identifiant du café |

## gold.gold_service_counts

Boissons servies par heure et type d'objet.

- **Source** : gold.fact_services
- **Clé** : cafe_id + business_date + business_hour + object_type
- **Contraintes** : Comptages >= 0
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Héritée de Silver
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du café |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 à 23 |
| object_type | string | Objet détecté - cup, bottle ou glass (le type de boisson reste inconnu) |
| served_drinks | bigint | Boissons servies vues par la caméra |
| avg_confidence | double | Confiance moyenne des détections |
| late_events | bigint | Événements arrivés en retard |

## gold.gold_hourly_sales

Ventes horaires par café.

- **Source** : gold.fact_sales
- **Clé** : cafe_id + business_date + business_hour
- **Contraintes** : Montants nets
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Héritée de Silver
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du café |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 à 23 |
| billed_drinks | bigint | Boissons facturées |
| offered_drinks | bigint | Boissons offertes enregistrées |
| cancelled_drinks | bigint | Boissons annulées |
| revenue | decimal(14,2) | Chiffre d'affaires net (MAD) |
| all_tickets | bigint | Nombre de tickets, annules compris |
| cancelled_tickets | bigint | Nombre de tickets annules |
| tickets | bigint | Nombre de tickets valides |
| avg_basket | decimal(15,2) | Chiffre d'affaires / tickets valides (MAD) |

## gold.gold_daily_sales

Ventes journalières par café.

- **Source** : gold.fact_sales
- **Clé** : cafe_id + business_date
- **Contraintes** : Montants nets
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Héritée de Silver
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du café |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| billed_drinks | bigint | Boissons facturées |
| offered_drinks | bigint | Boissons offertes enregistrées |
| cancelled_drinks | bigint | Boissons annulées |
| revenue | decimal(14,2) | Chiffre d'affaires net (MAD) |
| all_tickets | bigint | Nombre de tickets, annules compris |
| cancelled_tickets | bigint | Nombre de tickets annules |
| tickets | bigint | Nombre de tickets valides |
| avg_basket | decimal(15,2) | Chiffre d'affaires / tickets valides (MAD) |

## gold.gold_product_performance

Ventes par jour, café et produit.

- **Source** : gold.fact_sales
- **Clé** : cafe_id + business_date + product_id
- **Contraintes** : Montants nets
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Héritée de Silver
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| product_id | string | Identifiant du produit |
| cafe_id | string | Identifiant du café |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| billed_drinks | bigint | Boissons facturées |
| revenue | decimal(14,2) | Chiffre d'affaires net (MAD) |
| product_name | string | Nom du produit |
| category | string | Catégorie du produit |

## gold.gold_cafe_performance

Performance cumulée des cafés.

- **Source** : gold.gold_transaction_reconciliation
- **Clé** : cafe_id
- **Contraintes** : Une ligne par café
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Héritée de Silver
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du café |
| revenue | decimal(16,2) | Chiffre d'affaires net (MAD) |
| tickets | bigint | Nombre de tickets valides |
| served_drinks | bigint | Boissons servies vues par la caméra |
| billed_drinks | bigint | Boissons facturées |
| offered_drinks | bigint | Boissons offertes enregistrées |
| active_days | bigint | Jours avec activité |
| gap | bigint | Boissons servies - boissons facturées |
| estimated_loss | double | Estimation au prix moyen du café ce jour-la (produit inconnu) |
| gap_rate_pct | double | Écart / boissons servies x 100, NULL si aucune boisson servie |
| avg_basket | decimal(17,2) | Chiffre d'affaires / tickets valides (MAD) |
| revenue_per_day | decimal(17,2) | Chiffre d'affaires moyen par jour actif (MAD) |
| revenue_rank | int | Rang selon le chiffre d'affaires |
| cafe_name | string | Nom du café |
| city | string | Ville |
| region | string | Région |
| latitude | double | Latitude approximative de la ville |
| longitude | double | Longitude approximative de la ville |

## gold.gold_transaction_reconciliation

Boissons servies et facturées, écart, statut provisoire ou confirmée.

- **Source** : gold.fact_services + gold.fact_sales
- **Clé** : cafe_id + business_date + business_hour
- **Contraintes** : Taux NULL si aucune boisson servie
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Scenario métier teste
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du café |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 à 23 |
| window_start_utc | timestamp | Début de la fenêtre horaire (UTC) |
| window_end_utc | timestamp | Fin de la fenêtre horaire (UTC) |
| served_drinks | bigint | Boissons servies vues par la caméra |
| billed_drinks | bigint | Boissons facturées |
| offered_drinks | bigint | Boissons offertes enregistrées |
| cancelled_drinks | bigint | Boissons annulées |
| tickets | bigint | Nombre de tickets valides |
| all_tickets | bigint | Nombre de tickets, annules compris |
| cancelled_tickets | bigint | Nombre de tickets annules |
| revenue | decimal(14,2) | Chiffre d'affaires net (MAD) |
| gap | bigint | Boissons servies - boissons facturées |
| gap_rate_pct | double | Écart / boissons servies x 100, NULL si aucune boisson servie |
| unexplained_gap | bigint | Écart diminue des boissons offertes enregistrées |
| is_comparable | boolean | Faux si des ventes existent sans aucun service observe |
| gap_status | string | provisoire avant expiration de la tolerance, confirmé ensuite |
| estimated_loss | double | Estimation au prix moyen du café ce jour-la (produit inconnu) |
| estimated_loss_low | double | Estimation basse au premier quartile des prix |
| estimated_loss_high | double | Estimation haute au troisieme quartile des prix |
| computed_at | timestamp | Calcul de la ligne (UTC) |

## gold.gold_anomalies

Écarts à vérifier, priorité et causes possibles.

- **Source** : gold.gold_transaction_reconciliation
- **Clé** : anomaly_id
- **Contraintes** : Ne constitue pas une preuve de fraude
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne : ne désigne jamais un employé
- **Règles de qualité** : Seuils configurables
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du café |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| business_hour | int | Heure locale de 0 à 23 |
| anomaly_type | string | Catégorie d'anomalie à vérifier |
| magnitude | double | Ampleur de l'écart |
| served_drinks | bigint | Boissons servies vues par la caméra |
| billed_drinks | bigint | Boissons facturées |
| offered_drinks | bigint | Boissons offertes enregistrées |
| estimated_loss | double | Estimation au prix moyen du café ce jour-la (produit inconnu) |
| estimated_loss_low | double | Estimation basse au premier quartile des prix |
| estimated_loss_high | double | Estimation haute au troisieme quartile des prix |
| gap_status | string | provisoire avant expiration de la tolerance, confirmé ensuite |
| priority | string | Priorité de verification - basse, moyenne ou haute |
| anomaly_id | string | Identifiant déterministe de l'anomalie |
| possible_causes | string | Causes possibles, sans conclusion de fraude |
| computed_at | timestamp | Calcul de la ligne (UTC) |

## gold.gold_demand_features

Variables du modèle de prévision, grille horaire complète.

- **Source** : gold.gold_transaction_reconciliation
- **Clé** : cafe_id + idx
- **Contraintes** : Uniquement des valeurs anterieures à l'heure cible
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Absence de fuite testée
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du café |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| idx | int | Numéro d'heure calendaire, croissant pour chaque café |
| data_status | string | Statut de la donnée (provisoire ou confirmée) |
| is_open | boolean | Vrai si le café est ouvert à cette heure |
| has_full_history | boolean | Vrai si tous les retards sont disponibles |
| served_drinks | double | Boissons servies vues par la caméra |
| target_hour | int | Heure prévue |
| day_of_week | int | Jour de la semaine, 1 = lundi |
| day_of_month | int | Jour du mois |
| month | int | Mois |
| is_weekend | double | Vrai le samedi et le dimanche |
| hour_sin | double | Heure encodée (sinus) |
| hour_cos | double | Heure encodée (cosinus) |
| dow_sin | double | Jour de la semaine encodé (sinus) |
| dow_cos | double | Jour de la semaine encodé (cosinus) |
| served_lag_1 | double | Boissons servies l'heure précédente |
| served_lag_24 | double | Boissons servies à la même heure la veille |
| served_lag_168 | double | Boissons servies à la même heure une semaine plus tot |
| billed_lag_1 | double | Boissons facturées l'heure précédente |
| billed_lag_24 | double | Boissons facturées à la même heure la veille |
| rolling_3h | double | Moyenne des trois heures précédentes |
| rolling_24h | double | Moyenne des vingt-quatre heures précédentes |
| hist_avg_cafe | double | Moyenne historique du café, passé uniquement |
| hist_avg_cafe_hour | double | Moyenne historique du café à cette heure, passé uniquement |
| computed_at | timestamp | Calcul de la ligne (UTC) |

## gold.gold_predictions

Prévisions et retour sur la période de test.

- **Source** : Modèles Spark MLlib
- **Clé** : cafe_id + business_date + target_hour + model_name + prediction_type
- **Contraintes** : Prévision >= 0
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Comparaison au réel
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du café |
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| target_hour | int | Heure prévue |
| model_name | string | Nom du modèle |
| prediction_type | string | test (évaluation) ou prochaîne_heure |
| predicted_drinks | double | Demande prévue |
| actual_drinks | double | Demande réelle |
| is_champion | boolean | Vrai pour le modèle retenu |
| training_id | string | Identifiant de l'entraînement |
| predicted_at | timestamp | Date du calcul de la prévision (UTC) |

## gold.gold_kpi_summary

Indicateurs clés par café et pour la chaîne (ALL).

- **Source** : Tables Gold
- **Clé** : cafe_id
- **Contraintes** : Une ligne par café + ALL
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Scenario métier teste
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| cafe_id | string | Identifiant du café |
| served_drinks | bigint | Boissons servies vues par la caméra |
| billed_drinks | bigint | Boissons facturées |
| offered_drinks | bigint | Boissons offertes enregistrées |
| revenue | decimal(16,2) | Chiffre d'affaires net (MAD) |
| tickets | bigint | Nombre de tickets valides |
| active_days | bigint | Jours avec activité |
| gap_drinks | bigint | Écart en nombre de boissons |
| comparable_served | bigint | Boissons servies dans les heures comparables |
| gap_windows | bigint | Nombre de fenêtres café-heure avec écart |
| estimated_loss | double | Estimation au prix moyen du café ce jour-la (produit inconnu) |
| estimated_loss_low | double | Estimation basse au premier quartile des prix |
| estimated_loss_high | double | Estimation haute au troisieme quartile des prix |
| anomalies | bigint | Nombre d'anomalies |
| peak_hour | int | Heure locale la plus chargée |
| top_product_id | string | Produit le plus vendu |
| gap_rate_pct | double | Écart / boissons servies x 100, NULL si aucune boisson servie |
| avg_basket | decimal(17,2) | Chiffre d'affaires / tickets valides (MAD) |
| revenue_per_day | decimal(17,2) | Chiffre d'affaires moyen par jour actif (MAD) |
| computed_at | timestamp | Calcul de la ligne (UTC) |

## gold.gold_lambda_overlap

Recouvrement des chemins batch et streaming.

- **Source** : gold.fact_sales + gold.fact_services
- **Clé** : business_date + lambda_origin + fact
- **Contraintes** : Comptages
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Technique
- **Règles de qualité** : Sans objet
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| business_date | string | Date locale Africa/Casablanca (AAAA-MM-JJ) |
| lambda_origin | string | Chemin d'origine - batch, stream ou both |
| row_count | bigint | Nombre de lignes intégrées |
| fact | string | Fait agrégé dans la cellule du cube |

## gold.cube_sales

Cube GROUPING SETS temps x géographie x produit.

- **Source** : gold.fact_sales + dimensions
- **Clé** : niveaux + colonnes de niveau
- **Contraintes** : 54 regroupements
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Totaux compares aux faits
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| time_level | string | Niveau de la hiérarchie temporelle |
| geo_level | string | Niveau de la hiérarchie géographique |
| product_level | string | Niveau de la hiérarchie produit |
| year | int | Année |
| month | int | Mois |
| iso_year | int | Année ISO |
| iso_week | int | Semaine ISO |
| full_date | date | Date |
| hour | int | Heure locale de 0 à 23 |
| city | string | Ville |
| cafe_id | string | Identifiant du café |
| cafe_name | string | Nom du café |
| category | string | Catégorie du produit |
| product_id | string | Identifiant du produit |
| product_name | string | Nom du produit |
| billed_drinks | bigint | Boissons facturées |
| revenue | decimal(16,2) | Chiffre d'affaires net (MAD) |
| tickets | bigint | Nombre de tickets valides |

## gold.cube_city_category_month

CUBE ville x catégorie x mois.

- **Source** : gold.fact_sales + dimensions
- **Clé** : city + category + year_month + grouping_level
- **Contraintes** : 8 regroupements
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Totaux compares aux faits
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| city | string | Ville |
| category | string | Catégorie du produit |
| year_month | string | Année et mois (AAAA-MM) |
| grouping_level | bigint | Valeur de GROUPING_ID |
| billed_drinks | bigint | Boissons facturées |
| revenue | decimal(16,2) | Chiffre d'affaires net (MAD) |
| tickets | bigint | Nombre de tickets valides |

## gold.rollup_time

ROLLUP année > mois > jour > heure.

- **Source** : gold.fact_sales + dimensions
- **Clé** : year + month + full_date + hour + grouping_level
- **Contraintes** : 5 niveaux
- **Mise à jour** : Après chaque lot Silver
- **Sensibilité** : Interne
- **Règles de qualité** : Totaux compares aux faits
- **Conservation proposée** : 3 ans (agrégats)

| Colonne | Type | Description |
|---|---|---|
| year | int | Année |
| month | int | Mois |
| full_date | date | Date |
| hour | int | Heure locale de 0 à 23 |
| grouping_level | bigint | Valeur de GROUPING_ID |
| billed_drinks | bigint | Boissons facturées |
| revenue | decimal(16,2) | Chiffre d'affaires net (MAD) |
| tickets | bigint | Nombre de tickets valides |
