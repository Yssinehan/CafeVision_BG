"""PostgreSQL, Kafka, Debezium, MLflow, Airflow et dashboard, sur les services reels."""
import json
import os
import subprocess
import time
import uuid
from datetime import datetime, timezone

import psycopg2
import pytest
import requests

from configs import ROOT
from configs.kafka_config import TOPICS
from ingestion.kafka_consumer import consume
from tests.integration.conftest import cursor


# --- PostgreSQL ------------------------------------------------------------------
@pytest.mark.parametrize("role", ["pos", "analytics", "dashboard"])
def test_postgres_connection(role):
    with cursor(role) as cur:
        cur.execute("SELECT current_database()")
        assert cur.fetchone()[0].startswith("cafevision_")


def test_roles_are_restricted():
    with pytest.raises(psycopg2.errors.InsufficientPrivilege), cursor("dashboard") as cur:
        cur.execute("DELETE FROM monitoring.pipeline_runs")
    with pytest.raises(psycopg2.errors.InsufficientPrivilege), cursor("dashboard") as cur:
        cur.execute("CREATE TABLE gold.intrus (a int)")
    with pytest.raises(psycopg2.OperationalError):
        from configs import pg_params
        psycopg2.connect(**{**pg_params("pos"), "dbname": "cafevision_analytics"}, connect_timeout=5)


def test_published_tables_are_consistent():
    with cursor("dashboard") as cur:
        cur.execute("SELECT served_drinks, billed_drinks, revenue FROM gold.gold_kpi_summary WHERE cafe_id='ALL'")
        kpi = cur.fetchone()
        cur.execute("SELECT sum(served_drinks), sum(billed_drinks) FROM gold.gold_transaction_reconciliation")
        assert cur.fetchone() == kpi[:2]
        cur.execute("SELECT sum(revenue) FROM gold.gold_daily_sales")
        assert cur.fetchone()[0] == kpi[2]
        cur.execute("SELECT count(*), count(DISTINCT event_id) FROM dw.fact_services")
        n, distinct = cur.fetchone()
        assert n == distinct == kpi[0] > 0


# --- Kafka et Debezium ---------------------------------------------------------------
def event(**kw):
    return {"event_id": f"EVT_TEST_{uuid.uuid4().hex[:10]}", "cafe_id": "CAFE_003", "camera_id": "CAM_003", "session_id": "SESSION_TEST",
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"), "object_type": "cup", "track_id": 1, "confidence": 0.9,
            "direction": "return", "countable": False, "event_type": "object_crossing", "source": "test", **kw}


def test_kafka_producer_consumer():
    """Evenement non comptable : il traverse la chaine sans modifier les comptages."""
    from ingestion.kafka_producer import EventProducer
    p, e = EventProducer(), event()
    assert p.publish(e)
    p.flush()
    got = consume(TOPICS["camera"], 1, 30, lambda v: v.get("event_id") == e["event_id"])
    assert [g["value"] for g in got] == [e] and (p.sent, p.failed) == (1, 0)


def test_invalid_event_goes_to_dead_letter():
    from ingestion.kafka_producer import EventProducer
    p, e = EventProducer(), event(confidence="abc")
    assert not p.publish(e)
    p.flush()
    got = consume(TOPICS["dead_letter"], 1, 30, lambda v: (v.get("payload") or {}).get("event_id") == e["event_id"] if isinstance(v.get("payload"), dict) else False)
    assert got and got[0]["value"]["errors"]


def test_connector_is_running():
    s = requests.get(f"{os.environ['CONNECT_URL']}/connectors/cafevision-pos-connector/status", timeout=10).json()
    assert s["connector"]["state"] == "RUNNING" and [t["state"] for t in s["tasks"]] == ["RUNNING"]


def test_cdc_insert_update_delete(sale):
    """PostgreSQL -> WAL -> Debezium -> Kafka : creation, correction puis suppression d'une vente."""
    with cursor("pos") as cur:
        cur.execute("UPDATE pos.transactions SET status='cancelled' WHERE transaction_id=%s", (sale,))
    with cursor("pos") as cur:
        cur.execute("DELETE FROM pos.transactions WHERE transaction_id=%s", (sale,))
    got = consume(TOPICS["transactions"], 3, 60, lambda v: ((v.get("after") or v.get("before")) or {}).get("transaction_id") == sale)
    assert [g["value"]["op"] for g in got] == ["c", "u", "d"]
    c, u, d = (g["value"] for g in got)
    assert c["after"]["status"] == "paid" and (u["before"]["status"], u["after"]["status"]) == ("paid", "cancelled") and d["after"] is None
    lsn = [g["value"]["source"]["lsn"] for g in got]
    assert lsn == sorted(lsn)
    items = consume(TOPICS["items"], 2, 30, lambda v: ((v.get("after") or v.get("before")) or {}).get("transaction_id") == sale)
    assert [g["value"]["op"] for g in items] == ["c", "d"]  # suppression en cascade


# --- MLflow ------------------------------------------------------------------------------
def test_mlflow_tracks_comparable_runs():
    import mlflow
    c = mlflow.MlflowClient()
    exp = c.get_experiment_by_name("CafeVision_Demand_Forecasting")
    assert exp, "aucun entrainement journalise"
    runs = c.search_runs(exp.experiment_id, max_results=50)
    with_metrics = [r for r in runs if any("rmse" in k for k in r.data.metrics)]
    assert len(with_metrics) >= 4  # deux references, Random Forest, GBT
    assert any(c.list_artifacts(r.info.run_id) for r in with_metrics)


# --- Airflow -----------------------------------------------------------------------------
@pytest.mark.skipif(not os.path.exists("/opt/airflow/bin/python"), reason="image Airflow requise")
def test_airflow_dags_load():
    code = """import json
from airflow.models import DagBag
b = DagBag('/app/orchestration/dags', include_examples=False)
d = b.dags['cafevision_end_to_end_pipeline']
print('RESULT' + json.dumps({'errors': b.import_errors, 'dags': sorted(b.dags), 'tasks': [t.task_id for t in d.topological_sort()],
  'timeouts': all(t.execution_timeout for t in d.tasks), 'retries': min(t.retries for t in d.tasks)}))"""
    out = subprocess.run(["/opt/airflow/bin/python", "-c", code], capture_output=True, text=True, timeout=180)
    line = next((x for x in out.stdout.splitlines() if x.startswith("RESULT")), None)
    assert line, out.stderr[-2000:]
    r = json.loads(line[6:])
    assert r["errors"] == {} and r["dags"] == ["cafevision_data_quality", "cafevision_end_to_end_pipeline"]
    assert len(r["tasks"]) == 18 and r["tasks"][0] == "verifier_services" and r["tasks"][-1] == "generer_rapport"
    assert r["timeouts"] and r["retries"] >= 1


# --- Dashboard ---------------------------------------------------------------------------
PAGES = sorted(p.stem for p in (ROOT / "dashboard" / "pages").glob("*.py") if not p.stem.startswith("_"))


def test_dashboard_is_served():
    for _ in range(20):
        try:
            if requests.get("http://dashboard:8501/_stcore/health", timeout=5).text == "ok":
                return
        except requests.RequestException:
            time.sleep(3)
    pytest.fail("le dashboard ne repond pas")


@pytest.mark.parametrize("page", PAGES)
def test_dashboard_page_renders(page):
    """Chaque page s'execute avec les donnees publiees, sans exception."""
    from streamlit.testing.v1 import AppTest
    script = f"import runpy\nfrom dashboard.components import ui\nui.sidebar_filters()\nrunpy.run_path(r'{ROOT}/dashboard/pages/{page}.py')\n"
    at = AppTest.from_string(script, default_timeout=90).run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.title) == 1


def test_csv_export(tmp_path):
    """Export identique au contenu de la table publiee."""
    import pandas as pd

    from dashboard.utils.db import query
    df = query("SELECT * FROM gold.gold_daily_sales ORDER BY cafe_id, business_date")
    f = tmp_path / "ventes.csv"
    f.write_bytes(df.to_csv(index=False).encode("utf-8-sig"))
    back = pd.read_csv(f)
    assert len(back) == len(df) > 0 and back.revenue.sum() == pytest.approx(float(df.revenue.sum()))
