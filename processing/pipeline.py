"""Point d'entree des traitements batch, utilise par les scripts et par Airflow.

    python -m processing.pipeline batch        chaine complete dans une seule session Spark
    python -m processing.pipeline <etape>      une etape seule (une tache Airflow)
"""
import argparse
import json
import os
import socket
from pathlib import Path

from configs import ROOT, env, lake_root, settings
from configs.logging_config import get_logger
from processing.metrics import new_run_id, pg, stage, upsert

log = get_logger("pipeline")


def s_check(spark, info):
    """Services indispensables, et Kafka / MLflow a titre indicatif."""
    with pg() as cur:
        cur.execute("SELECT 1")
    status = {"postgres": "ok"}
    for name, target in (("kafka", env("KAFKA_BOOTSTRAP", "localhost:9092")), ("mlflow", env("MLFLOW_TRACKING_URI", "http://localhost:5000").split("//")[1])):
        host, port = target.split(":")
        try:
            socket.create_connection((host, int(port)), 3).close()
            status[name] = "ok"
        except OSError:
            status[name] = "indisponible"
    info["message"] = json.dumps(status)


def s_generate(spark, info):
    from generators.generate_historical_data import generate
    m = generate(env("DATA_PROFILE", "demo"))
    info["rows_out"], info["message"] = sum(m["rows"].values()), m["dataset_version"]


def s_sources(spark, info):
    from processing.bronze.ingest import RAW, manifest
    from processing.schemas import ENTITIES
    m = manifest()
    missing = [e for e in ENTITIES if not any((RAW / e).glob("business_date=*/part.parquet"))]
    if missing:
        raise SystemExit(f"Sources absentes : {missing}")
    info["message"] = f"{m['dataset_version']} : {m['start']} -> {m['end']}"


def s_load_pos(spark, info):
    from generators.load_pos import load
    info["rows_out"] = load()["transactions"]


def s_bronze(spark, info):
    from processing.bronze.ingest import ingest_history
    c = ingest_history(spark)
    info["rows_out"], info["message"] = sum(c.values()), json.dumps(c)


def s_quality(spark, info):
    from processing.silver.transform import check_bronze, load_references
    load_references(spark)
    reports = check_bronze(spark)
    bad = {r.entity: sum(not x["success"] for x in r.results) for r in reports}
    info["rows_out"], info["message"] = sum(r.total for r in reports), f"controles en echec a traiter en Silver : {bad or 'aucun lot en attente'}"


def s_silver(spark, info):
    from processing.silver.transform import ensure_tables, load_references, process_pending_history
    from quality.validations.report import publish, write_html
    load_references(spark)
    ensure_tables(spark)
    stats = process_pending_history(spark)
    publish(stats)
    write_html(stats, "rapport_qualite_batch")
    info["rows_out"] = sum(x.accepted for x in stats)


def s_stream_once(spark, info):
    """Execution bornee du streaming : traite les messages Kafka en attente puis s'arrete."""
    host, port = env("KAFKA_BOOTSTRAP", "localhost:9092").split(":")
    try:
        socket.create_connection((host, int(port)), 3).close()
    except OSError:
        info["message"] = "Kafka indisponible : etape ignoree, le chemin batch continue"
        return
    from processing.streaming.stream_job import run as stream
    info["message"] = stream("available", spark)


def s_quality_audit(spark, info):
    """Controle tout Bronze et echoue si la conformite mesuree passe sous le seuil d'alerte."""
    from processing.silver.transform import check_bronze
    reports = check_bronze(spark, everything=True)
    with pg() as cur:
        cur.execute("SELECT entity, 100.0*sum(accepted)/nullif(sum(total_rows),0) FROM monitoring.quality_summary GROUP BY 1")
        rates = {e: round(float(r), 3) for e, r in cur.fetchall() if r is not None}
    info["rows_out"], info["message"] = sum(r.total for r in reports), json.dumps(rates)
    limit = settings()["quality"]["alert_conformity_pct"]
    if low := {k: v for k, v in rates.items() if v < limit}:
        raise RuntimeError(f"Conformite sous le seuil de {limit} % : {low}")


def s_reconcile(spark, info):
    from processing.reconciliation.unify import build_unified, lambda_overlap
    build_unified(spark)
    o = lambda_overlap(spark).groupBy("fact", "lambda_origin").sum("row_count").collect()
    info["message"] = json.dumps({f"{r[0]}/{r[1]}": r[2] for r in o})


def s_gold(spark, info):
    from processing.gold.build import build_gold
    from warehouse.dimensions.build import build as dims
    from warehouse.facts.build import build as facts
    build_gold(spark)
    dims(spark)
    facts(spark)


def s_cube(spark, info):
    from processing import lake
    from warehouse.cubes.build import build
    build(spark)
    info["rows_out"] = lake.read(spark, "gold", "cube_sales").count()


def s_features(spark, info):
    from machine_learning.feature_engineering import build
    info["rows_out"] = build(spark)


def s_train(spark, info):
    from machine_learning.train_model import train
    info["message"] = json.dumps(train(spark))


def s_evaluate(spark, info):
    from machine_learning.evaluate_model import evaluate_champion
    from machine_learning.model_card import update
    info["message"] = json.dumps(evaluate_champion(spark))
    update()


def s_predict(spark, info):
    from machine_learning.predict import predict
    from warehouse.facts.build import build as facts
    info["rows_out"] = predict(spark)
    facts(spark)


def s_publish(spark, info):
    from governance.catalog import publish_catalog
    from warehouse.publish import publish
    info["rows_out"] = len(publish(spark))
    publish_catalog(spark)


def s_metrics(spark, info):
    from processing import lake
    rows = lake.volume(spark)
    upsert("monitoring.lake_volume", [{"measured_at": new_ts, **r} for new_ts in [_now()] for r in rows], ["measured_at", "layer", "table_name"])
    info["rows_out"] = sum(r["row_count"] for r in rows)


def _now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc)


def s_report(spark, info):
    """Rapport d'execution Markdown construit a partir des metriques enregistrees."""
    with pg() as cur:
        cur.execute("SELECT stage, status, duration_s, rows_out, message FROM monitoring.pipeline_runs WHERE run_id=%s ORDER BY started_at", (RUN["id"],))
        steps = cur.fetchall()
        cur.execute("SELECT served_drinks, billed_drinks, revenue, gap_rate_pct, anomalies FROM gold.gold_kpi_summary WHERE cafe_id='ALL'")
        k = cur.fetchone()
    lines = [f"# Exécution {RUN['id']}", "", "Données synthétiques.", "", "| Étape | Statut | Durée (s) | Lignes | Détail |", "|---|---|---|---|---|"]
    lines += [f"| {a} | {b} | {c or ''} | {d if d is not None else ''} | {(e or '').replace('|', '/')[:200]} |" for a, b, c, d, e in steps]
    lines += ["", f"Boissons servies : {k[0]} ; facturées : {k[1]} ; chiffre d'affaires : {k[2]} MAD ; taux d'écart : {k[3]} % ; anomalies : {k[4]}", ""]
    out = ROOT / "reports" / "runtime"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{RUN['id'].replace(':', '-').replace('+', '_')}.md").write_text("\n".join(lines), encoding="utf-8")
    info["message"] = f"{len(steps)} etapes"


def s_retention(spark, info):
    """Supprime de facon controlee les donnees plus anciennes que les durees de application.yaml."""
    from delta.tables import DeltaTable

    from processing import lake
    r, n = settings()["retention"], 0
    for layer, table, col, days in [*[("bronze", e, "ingestion_timestamp", r["bronze_days"]) for e in ("camera_events", "transactions", "transaction_items")],
                                    ("quarantine", "rejected_records", "quarantined_at", r["quarantine_days"])]:
        if lake.exists(spark, layer, table):
            t = DeltaTable.forPath(spark, lake.path(layer, table))
            t.delete(f"{col} < current_timestamp() - INTERVAL {int(days)} DAYS")
            t.vacuum()  # delai Delta par defaut : 7 jours
            n += 1
    with pg() as cur:
        for table, col in (("pipeline_runs", "started_at"), ("ingestion_metrics", "measured_at"), ("quality_results", "measured_at"), ("lake_volume", "measured_at")):
            cur.execute(f"DELETE FROM monitoring.{table} WHERE {col} < now() - make_interval(days => %s)", (r["monitoring_days"],))
    info["message"] = f"{n} tables Delta traitees"


NO_SPARK = {"check", "generate", "sources", "load_pos", "report"}
STAGES = {"check": s_check, "generate": s_generate, "sources": s_sources, "load_pos": s_load_pos, "bronze": s_bronze, "quality": s_quality,
          "quality_audit": s_quality_audit, "silver": s_silver, "stream_once": s_stream_once, "reconcile": s_reconcile, "gold": s_gold, "cube": s_cube, "features": s_features, "train": s_train,
          "evaluate": s_evaluate, "predict": s_predict, "publish": s_publish, "metrics": s_metrics, "report": s_report, "retention": s_retention}
BATCH = ["check", "generate", "sources", "load_pos", "bronze", "silver", "reconcile", "gold", "cube", "features", "train", "evaluate", "predict",
         "publish", "metrics", "report"]
# Etapes qui ecrivent dans le lakehouse : serialisees avec le streaming
LOCKED = {"bronze", "silver", "reconcile", "gold", "cube", "features", "predict", "publish", "retention", "quality", "quality_audit"}
RUN = {"id": ""}


def run(stages: list[str], run_id: str) -> None:
    from contextlib import nullcontext
    RUN["id"], spark = run_id, None
    for name in stages:
        if spark is None and name not in NO_SPARK:
            from configs.spark_config import get_spark
            spark = get_spark(f"cafevision-{name if len(stages) == 1 else 'batch'}")
        from processing.lake import lake_lock
        with stage(run_id, name) as info, (lake_lock() if name in LOCKED else nullcontext()):
            STAGES[name](spark, info)
    if spark:
        spark.stop()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("stage", choices=["batch", "refresh", "ml", "reset-lake", *STAGES])
    p.add_argument("--run-id", default=os.environ.get("PIPELINE_RUN_ID"))
    p.add_argument("--no-train", action="store_true", help="avec batch : reutilise le dernier modele ; entraine seulement s'il n'en existe aucun")
    p.add_argument("--yes", action="store_true", help="confirme reset-lake")
    a = p.parse_args()
    if a.stage == "reset-lake":
        if not a.yes:
            p.error("reset-lake vide le lakehouse du projet : ajouter --yes pour confirmer")
        from processing.lake import lake_lock, reset
        with lake_lock():
            reset()
        return
    stages = {"batch": BATCH, "refresh": ["reconcile", "gold", "cube", "publish", "metrics"],
              "ml": ["features", "train", "evaluate", "predict", "publish"]}.get(a.stage, [a.stage])
    if a.no_train and (Path(lake_root()) / "models" / "champion.json").exists():
        stages = [x for x in stages if x not in ("train", "evaluate")]
    run(stages, a.run_id or new_run_id(a.stage))


if __name__ == "__main__":
    main()
