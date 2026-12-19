#!/usr/bin/env bash
# Equivalent Linux / macOS / WSL des scripts PowerShell.
#   ./scripts/cafevision.sh setup | demo | full | batch | train | stream [secondes] | gap | quality | test [unit|integration] | health | stop
set -euo pipefail
cd "$(dirname "$0")/.."
DC="docker compose --profile full"
run() { docker compose run --rm -T spark python -m "$@"; }
wait_healthy() {
  for s in "$@"; do
    for _ in $(seq 1 120); do
      id=$($DC ps -q "$s"); state=$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$id" 2>/dev/null || true)
      [ "$state" = healthy ] && { echo "  [OK] $s"; continue 2; }
      sleep 3
    done
    echo "  [X] $s : $state" >&2; return 1
  done
}
setup() {
  if [ ! -f .env ]; then
    while IFS= read -r line; do
      case "$line" in *=CHANGE_ME) echo "${line%%=*}=$(od -An -N18 -tx1 /dev/urandom | tr -d ' \n')";; *) echo "$line";; esac
    done < .env.example > .env
    chmod 600 .env; echo ".env cree"
  fi
  docker compose build spark airflow
  $DC pull --ignore-buildable
}
demo() {
  [ -f .env ] || setup
  $DC up -d --no-build postgres kafka connect connect-init mlflow
  wait_healthy postgres kafka connect mlflow
  docker compose stop streaming
  run processing.pipeline batch --no-train
  run ingestion.kafka_producer --replay-last-day
  $DC up -d --no-build dashboard streaming
  wait_healthy dashboard streaming
}
case "${1:-}" in
  setup) setup ;;
  demo) demo ;;
  full) demo; $DC up -d --no-build airflow grafana; wait_healthy airflow grafana ;;
  batch) run processing.pipeline batch --no-train ;;
  train) $DC up -d --no-build postgres mlflow; wait_healthy postgres mlflow; run processing.pipeline ml ;;
  stream) $DC up -d --no-build streaming; wait_healthy streaming; run generators.simulate_pos_transactions --both --rate 30 --duration "${2:-180}" ;;
  gap) run generators.generate_anomalies --cafe CAFE_001 --served 10 --billed 4 ;;
  quality) run quality.demo_invalid_data; run processing.pipeline quality_audit ;;
  test)
    mkdir -p reports/tests
    if [ "${2:-unit}" = integration ]; then
      $DC run --rm -T --no-deps airflow python -m pytest -v tests/integration --junitxml=reports/tests/integration.xml
    else
      docker run --rm -e LAKE_ROOT=/tmp/lake -e SPARK_LOW_LATENCY=1 -e SPARK_DRIVER_MEMORY=1200m -v "$PWD:/app" \
        cafevision-bigdata/pipeline:1.0.0 python -m pytest -v tests/unit --junitxml=reports/tests/unit.xml
    fi ;;
  health) $DC ps ;;
  stop) $DC stop ;;
  *) sed -n '2,3p' "$0"; exit 1 ;;
esac
