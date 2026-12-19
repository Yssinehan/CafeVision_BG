# Lignage des données

```mermaid
flowchart LR
  subgraph Sources
    raw_cam[data/raw/camera_events]
    raw_tx[data/raw/transactions<br/>data/raw/transaction_items]
    pos[(pos.transactions<br/>pos.transaction_items)]
    cam[Événements caméra]
  end
  cam --> kc{{cafevision.camera.events}}
  pos -->|Debezium| kt{{cafevision.pos.*}}
  raw_cam --> b1[(bronze.camera_events)]
  kc --> b1
  raw_tx --> b2[(bronze.transactions<br/>bronze.transaction_items)]
  kt --> b2
  b1 --> s1[(silver.camera_events)]
  b2 --> s2[(silver.transactions<br/>silver.transaction_items)]
  b1 -.-> q[(quarantine.rejected_records)]
  b2 -.-> q
  s1 --> f1[(fact_services)]
  s2 --> f2[(fact_sales)]
  f1 --> r[(gold_transaction_reconciliation)]
  f2 --> r
  f1 --> sc[(gold_service_counts)]
  f2 --> hs[(gold_hourly_sales<br/>gold_daily_sales<br/>gold_product_performance)]
  f2 --> cube[(cube_sales)]
  r --> an[(gold_anomalies)]
  r --> kpi[(gold_kpi_summary<br/>gold_cafe_performance)]
  r --> fe[(gold_demand_features)]
  fe --> ml[Spark MLlib] --> pr[(gold_predictions)]
  kpi --> pg[(PostgreSQL Analytics)]
  an --> pg
  pr --> pg
  cube --> pg
  hs --> pg
  pg --> dash[Dashboard Streamlit]
```

## Lignage des principaux indicateurs

| Indicateur | Formule | Table Gold | Origine |
|---|---|---|---|
| Boissons servies | Nombre d'`event_id` distincts, franchissement valide, confiance ≥ 0,50 | `fact_services` | Caméra |
| Boissons facturées | Somme des quantités hors offertes, annulées et remboursées en totalité | `fact_sales` | Caisse |
| Chiffre d'affaires net | Somme de `line_amount` × part non remboursée, tickets payés ou remboursés en partie | `fact_sales` | Caisse |
| Écart | Servies − facturées, sur les heures comparables | `gold_transaction_reconciliation` | Les deux |
| Taux d'écart | Écart ÷ servies × 100 ; `NULL` si rien n'a été servi | `gold_transaction_reconciliation` | Les deux |
| Perte potentielle | Écart non expliqué × prix moyen du café ce jour-là, avec une fourchette | `gold_transaction_reconciliation` | Les deux |
| Prévision | Random Forest sur les variables horaires | `gold_predictions` | Les deux |

## Remonter à la source d'une ligne

Chaque ligne Silver garde son `batch_id` et son `bronze_id`. Bronze conserve la charge utile d'origine avec le topic, la partition et l'offset Kafka :

```sql
SELECT b.kafka_topic, b.kafka_partition, b.kafka_offset, b.ingestion_timestamp, b.payload
FROM silver.camera_events s JOIN bronze.camera_events b USING (bronze_id)
WHERE s.event_id = '...';
```
