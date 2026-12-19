-- Base de restitution : alimentee exclusivement par la couche Gold (Spark)
CREATE SCHEMA gold AUTHORIZATION analytics_writer;        -- agregats metier
CREATE SCHEMA dw AUTHORIZATION analytics_writer;          -- modele en etoile
CREATE SCHEMA cube AUTHORIZATION analytics_writer;        -- cube OLAP
CREATE SCHEMA monitoring AUTHORIZATION analytics_writer;  -- metriques techniques
CREATE SCHEMA catalog AUTHORIZATION analytics_writer;     -- gouvernance

GRANT USAGE ON SCHEMA gold, dw, cube, monitoring, catalog TO dashboard_ro;
GRANT USAGE ON SCHEMA monitoring TO grafana_ro;
ALTER DEFAULT PRIVILEGES FOR ROLE analytics_writer IN SCHEMA gold, dw, cube, monitoring, catalog
  GRANT SELECT ON TABLES TO dashboard_ro;
ALTER DEFAULT PRIVILEGES FOR ROLE analytics_writer IN SCHEMA monitoring GRANT SELECT ON TABLES TO grafana_ro;

SET ROLE analytics_writer;

CREATE TABLE monitoring.pipeline_runs (
  run_id text NOT NULL, stage text NOT NULL, status text NOT NULL,
  started_at timestamptz NOT NULL, ended_at timestamptz, duration_s double precision,
  rows_out bigint, message text, PRIMARY KEY (run_id, stage, started_at));
CREATE INDEX ON monitoring.pipeline_runs (started_at);

CREATE TABLE monitoring.ingestion_metrics (
  batch_id text NOT NULL, entity text NOT NULL, source_type text NOT NULL,
  measured_at timestamptz NOT NULL DEFAULT now(),
  received bigint NOT NULL, accepted bigint NOT NULL, rejected bigint NOT NULL, duplicates bigint NOT NULL,
  latency_avg_s double precision, latency_p95_s double precision,
  PRIMARY KEY (batch_id, entity));
CREATE INDEX ON monitoring.ingestion_metrics (measured_at);

CREATE TABLE monitoring.quality_results (
  batch_id text NOT NULL, entity text NOT NULL, phase text NOT NULL, rule text NOT NULL, expectation text NOT NULL,
  column_name text, severity text NOT NULL, success boolean NOT NULL,
  evaluated bigint, unexpected bigint, unexpected_pct double precision,
  measured_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (batch_id, entity, phase, rule));

CREATE TABLE monitoring.quality_summary (
  batch_id text NOT NULL, entity text NOT NULL, source_type text NOT NULL,
  measured_at timestamptz NOT NULL DEFAULT now(), total_rows bigint, accepted bigint, rejected bigint, duplicates bigint,
  conformity_pct double precision, missing_pct double precision, checks_passed int, checks_failed int,
  PRIMARY KEY (batch_id, entity));

CREATE TABLE monitoring.lake_volume (
  measured_at timestamptz NOT NULL DEFAULT now(), layer text NOT NULL, table_name text NOT NULL,
  row_count bigint, size_bytes bigint, n_files bigint, last_update timestamptz, PRIMARY KEY (measured_at, layer, table_name));

CREATE TABLE monitoring.ml_runs (
  run_id text PRIMARY KEY, trained_at timestamptz NOT NULL DEFAULT now(), model_name text NOT NULL, algorithm text NOT NULL,
  is_champion boolean NOT NULL, mae double precision, rmse double precision, r2 double precision,
  val_rmse double precision, train_duration_s double precision, train_rows bigint, test_rows bigint,
  train_start text, train_end text, test_start text, test_end text,
  dataset_version text, hyperparameters text, features text, training_id text);

CREATE TABLE monitoring.feature_importance (
  training_id text NOT NULL, model_name text NOT NULL, feature text NOT NULL, importance double precision NOT NULL,
  PRIMARY KEY (training_id, model_name, feature));

CREATE TABLE catalog.data_dictionary (
  layer text NOT NULL, table_name text NOT NULL, description text, source text, primary_key text, constraints text,
  refresh text, sensitivity text, quality_rules text, retention text, column_name text NOT NULL, data_type text,
  column_description text, PRIMARY KEY (layer, table_name, column_name));
RESET ROLE;
