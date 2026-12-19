#!/bin/bash
# Demarrage leger : migration, compte administrateur, scheduler et webserver dans un seul conteneur
set -euo pipefail
airflow db migrate
airflow users create --role Admin --username "$AIRFLOW_ADMIN_USER" --password "$AIRFLOW_ADMIN_PASSWORD" \
  --firstname Cafe --lastname Vision --email admin@example.com 2>&1 | tail -1 || true
rm -f /airflow/*.pid
airflow scheduler &
airflow webserver --port 8080 --workers 1 &
# Si l'un des deux processus s'arrete, le conteneur s'arrete (et Docker le relance)
wait -n
