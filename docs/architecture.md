# Architecture

![Architecture Lambda et Médaillon](images/architecture.png)

Version modifiable : [docs/diagrams/build_diagrams.py](diagrams/build_diagrams.py) et le schéma Mermaid ci-dessous.

```mermaid
flowchart LR
  subgraph Sources
    H[Historique simulé<br/>Parquet]
    P[(Caisse<br/>PostgreSQL)]
    C[Caméra CaféVision<br/>CSV, direct, simulation]
  end
  subgraph Ingestion
    D[Debezium<br/>Kafka Connect]
    A[Adaptateur et<br/>producteur Python]
    K{{Kafka KRaft}}
  end
  subgraph Lambda
    B[Spark batch]
    S[Structured Streaming<br/>micro-lots]
  end
  subgraph Lakehouse[Lakehouse Delta Lake]
    BR[(Bronze)] -->|Great Expectations| SI[(Silver)]
    BR -.->|rejets| Q[(Quarantaine)]
    SI -->|réconciliation batch / streaming| GO[(Gold)]
  end
  H --> B --> BR
  P --> D --> K
  C --> A --> K
  K --> S --> BR
  GO <--> ML[Spark MLlib]
  ML --> MF[MLflow]
  GO --> PG[(PostgreSQL Analytics)]
  PG --> ST[Streamlit]
  PG --> GR[Grafana]
  AF[Airflow] -. orchestre .-> B
```

## Les deux chemins Lambda

| | Batch | Streaming |
|---|---|---|
| Source | Fichiers Parquet de l'historique | Topics Kafka : caméra, tickets, lignes de ticket |
| Moteur | Spark batch | Spark Structured Streaming, `foreachBatch`, déclenché au plus toutes les 20 s |
| Rôle | Historique complet, recalculable à tout moment | Faible latence, corrections et suppressions au fil de l'eau |
| Reprise | Registre des lots déjà intégrés (`silver._ledger`) | Checkpoint Spark et écriture Delta transactionnelle |
| Marqueur | `lambda_path = batch` | `lambda_path = stream` |

Les deux chemins partagent le **même code** Silver et Gold. C'est ce qui évite le défaut classique de l'architecture Lambda : deux implémentations qui finissent par diverger.

## Réconciliation

Les deux derniers jours d'historique sont volontairement présents dans les deux chemins : ils sont chargés par le batch et capturés par Debezium. La fusion ([processing/reconciliation/unify.py](../processing/reconciliation/unify.py)) applique ces règles :

1. Une clé métier (`event_id`, `transaction_id`, `item_id`) compte une seule fois, quel que soit le nombre de chemins.
2. La version la plus récente gagne : horodatage de version, puis position dans le journal PostgreSQL (LSN).
3. `lambda_origin` vaut `batch`, `stream` ou `both`, ce qui rend le recouvrement mesurable (requête `q17_recouvrement_lambda`).

## Couches Médaillon

| Couche | Contenu | Garanties |
|---|---|---|
| Bronze | Charge utile JSON d'origine et métadonnées (topic, partition, offset, lot, heure d'arrivée) | Ajout seul, rejouable |
| Quarantaine | Lignes rejetées et motifs | Rien n'est perdu en silence |
| Silver | Types stricts, UTC et heure locale, valeurs standardisées | Une ligne par clé et par chemin ; `MERGE` qui ne remplace que par une version plus récente |
| Gold | Faits, dimensions, KPI, anomalies, cube, variables ML, prévisions | Recalcul par journée avec `replaceWhere` |

## Idempotence, retards et corrections

- **Relance** : un lot batch déjà inscrit au registre est ignoré. Un micro-lot rejoué après une panne est reconnu par Delta (`txnAppId`, `txnVersion`).
- **Doublon technique** : l'identifiant d'un événement est stable, le `MERGE` le compte une fois.
- **Donnée tardive** : elle rejoint sa journée d'origine et seules les journées touchées sont recalculées.
- **Annulation, remboursement, suppression** : Debezium transmet `u` et `d` ; Gold est recalculé pour la journée concernée.
- **Facturation tardive** : un écart reste `provisoire` pendant 120 minutes (réglable), puis devient `confirme`.

## Fuseau horaire

Les instants sont stockés en UTC. La journée et l'heure métier sont calculées pour `Africa/Casablanca` à partir de la base des fuseaux, jamais avec un décalage fixe. C'est nécessaire : le Maroc est revenu de UTC+1 à UTC+0 le 20 septembre 2026. Un test vérifie les deux périodes.

## Écritures concurrentes

Le batch et le streaming s'exécutent dans deux conteneurs et écrivent dans le même volume Docker. Sur un système de fichiers local, Delta Lake ne garantit pas l'atomicité des validations entre plusieurs machines virtuelles Java. Un verrou de fichier partagé sérialise donc les écritures. En production, un stockage objet avec un service de verrouillage remplacerait ce mécanisme.

## Avantages, limites et risques

**Avantages** : historique recalculable, corrections visibles en quelques minutes, traçabilité de Bronze à Gold, code partagé entre les deux chemins.

**Limites**
- Une seule machine : un seul broker Kafka, Spark en mode local, aucune tolérance à la perte du poste.
- Le schéma Lambda demande deux modes d'exécution à surveiller. Une architecture Kappa serait plus simple si tout l'historique tenait dans Kafka.
- La latence de bout en bout dépend de la durée d'un micro-lot, dominée sur ce portable par les validations Delta.

**Risques et parades**

| Risque | Parade |
|---|---|
| Le journal PostgreSQL grossit si Debezium reste arrêté | `max_slot_wal_keep_size=1GB` ; au-delà, un nouveau snapshot est nécessaire |
| Mémoire insuffisante | Profils Compose, limites par conteneur, exécution séquentielle |
| Arrêt pendant une écriture | Transactions Delta et PostgreSQL, checkpoint |
| Deux flux sur le même checkpoint | Verrou exclusif : le second lancement s'arrête de lui-même |
