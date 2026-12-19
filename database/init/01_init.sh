#!/bin/bash
# Cree les bases, les roles a droits limites et les schemas (execute une seule fois, volume vide)
set -euo pipefail
run() { psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" "$@"; }

run --dbname postgres \
  -v pos="$POS_APP_PASSWORD" -v dbz="$DEBEZIUM_PASSWORD" -v aw="$ANALYTICS_WRITER_PASSWORD" \
  -v dash="$DASHBOARD_RO_PASSWORD" -v graf="$GRAFANA_RO_PASSWORD" \
  -v mlf="$MLFLOW_DB_PASSWORD" -v air="$AIRFLOW_DB_PASSWORD" <<'SQL'
CREATE ROLE pos_app LOGIN PASSWORD :'pos';
CREATE ROLE debezium LOGIN REPLICATION PASSWORD :'dbz';
CREATE ROLE analytics_writer LOGIN PASSWORD :'aw';
CREATE ROLE dashboard_ro LOGIN PASSWORD :'dash';
CREATE ROLE grafana_ro LOGIN PASSWORD :'graf';
CREATE ROLE mlflow LOGIN PASSWORD :'mlf';
CREATE ROLE airflow LOGIN PASSWORD :'air';
CREATE DATABASE cafevision_pos;
CREATE DATABASE cafevision_analytics;
CREATE DATABASE mlflow OWNER mlflow;
CREATE DATABASE airflow OWNER airflow;
REVOKE CONNECT ON DATABASE cafevision_pos, cafevision_analytics, mlflow, airflow FROM PUBLIC;
GRANT CONNECT ON DATABASE cafevision_pos TO pos_app, debezium;
GRANT CONNECT ON DATABASE cafevision_analytics TO analytics_writer, dashboard_ro, grafana_ro;
SQL
run --dbname cafevision_pos -f /schemas/pos.sql
run --dbname cafevision_analytics -f /schemas/analytics.sql
