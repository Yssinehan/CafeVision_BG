#!/bin/bash
# Creation idempotente des topics applicatifs
set -euo pipefail
create() {
  /opt/kafka/bin/kafka-topics.sh --bootstrap-server "$BOOTSTRAP" --create --if-not-exists \
    --topic "$1" --partitions "$2" --replication-factor 1
}
create cafevision.camera.events 3
create cafevision.services 3
# Noms produits par Debezium : <topic.prefix>.<schema>.<table>
create cafevision.pos.transactions 1
create cafevision.pos.transaction_items 1
create cafevision.anomalies 1
create cafevision.dead-letter 1
/opt/kafka/bin/kafka-topics.sh --bootstrap-server "$BOOTSTRAP" --list
