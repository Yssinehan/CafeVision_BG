"""Metriques techniques reelles ecrites dans PostgreSQL (schema monitoring), lues par Grafana et le dashboard."""
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

import psycopg2
from psycopg2.extras import execute_values

from configs import pg_params
from configs.logging_config import get_logger

log = get_logger("metrics")


@contextmanager
def pg(role: str = "analytics"):
    conn = psycopg2.connect(**pg_params(role), connect_timeout=10)
    try:
        with conn, conn.cursor() as cur:
            yield cur
    finally:
        conn.close()


def upsert(table: str, rows: list[dict], keys: list[str]) -> None:
    if not rows:
        return
    cols = list(rows[0])
    updates = ",".join(f"{c}=EXCLUDED.{c}" for c in cols if c not in keys)
    action = f"DO UPDATE SET {updates}" if updates else "DO NOTHING"
    with pg() as cur:
        execute_values(cur, f"INSERT INTO {table} ({','.join(cols)}) VALUES %s ON CONFLICT ({','.join(keys)}) {action}",
                       [[r[c] for c in cols] for r in rows])


def new_run_id(prefix: str = "run") -> str:
    return f"{prefix}-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:6]}"


@contextmanager
def stage(run_id: str, name: str):
    """Trace le debut, la fin, la duree et l'erreur eventuelle d'une etape."""
    start, t0 = datetime.now(timezone.utc), time.time()
    info: dict = {"rows_out": None, "message": None}

    def save(status: str):
        upsert("monitoring.pipeline_runs", [{
            "run_id": run_id, "stage": name, "status": status, "started_at": start,
            "ended_at": None if status == "running" else datetime.now(timezone.utc),
            "duration_s": None if status == "running" else round(time.time() - t0, 3),
            "rows_out": info["rows_out"], "message": str(info["message"])[:2000] if info["message"] else None}],
            ["run_id", "stage", "started_at"])

    save("running")
    log.info("[%s] %s : debut", run_id, name)
    try:
        yield info
    except BaseException as e:
        info["message"] = f"{type(e).__name__}: {e}"
        save("failed")
        log.error("[%s] %s : echec : %s", run_id, name, info["message"][:500])
        raise
    save("success")
    log.info("[%s] %s : termine en %.1f s", run_id, name, time.time() - t0)
