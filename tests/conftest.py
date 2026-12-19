"""Outils communs. Les tests unitaires utilisent un lakehouse temporaire, jamais celui de la plateforme."""
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone

import pytest

TMP_LAKE = tempfile.mkdtemp(prefix="cafevision-test-")


@pytest.fixture(scope="session")
def spark():
    from configs.spark_config import get_spark
    s = get_spark("tests")
    yield s
    s.stop()
    shutil.rmtree(TMP_LAKE, ignore_errors=True)


@pytest.fixture
def lake_dir(monkeypatch):
    """Lakehouse vide, propre a chaque test."""
    d = tempfile.mkdtemp(dir=TMP_LAKE)
    monkeypatch.setenv("LAKE_ROOT", d)
    return d


AS_OF = datetime(2026, 12, 20, tzinfo=timezone.utc)
BRONZE = ("bronze_id string, op string, lsn long, source_ts timestamp, source_type string, batch_id string, ingestion_timestamp timestamp, payload string")


class World:
    """Mini-plateforme : injecte des charges utiles dans un chemin Lambda puis recalcule Gold."""

    def __init__(self, spark):
        from processing import lake
        from processing.silver.transform import ensure_tables
        self.spark, self.lake, self.n = spark, lake, 0
        cafes = [("CAFE_001", "Cafe A", "Casablanca", "R", 33.5, -7.5, 7, 23, "CAM_001"), ("CAFE_002", "Cafe B", "Rabat", "R", 34.0, -6.8, 7, 23, "CAM_002")]
        lake.overwrite(spark.createDataFrame(cafes, "cafe_id string, cafe_name string, city string, region string, latitude double, longitude double, opening_hour int, closing_hour int, camera_id string"), "silver", "ref_cafes")
        lake.overwrite(spark.createDataFrame([("P001", "Espresso", "Cafe", 15.0), ("P002", "Eau", "Froid", 8.0)], "product_id string, product_name string, category string, unit_price double"), "silver", "ref_products")
        ensure_tables(spark)

    def feed(self, entity, payloads, path="batch", op="c", lsn=0, source_ts=AS_OF):
        from processing.silver.transform import process
        self.n += 1
        rows = [(f"{path}-{self.n}-{i}", op, lsn, source_ts, path, f"b{self.n}", AS_OF, json.dumps(p)) for i, p in enumerate(payloads)]
        return process(self.spark, self.spark.createDataFrame(rows, BRONZE), entity, path, f"b{self.n}")

    def gold(self, dates=None, as_of=AS_OF):
        from processing.gold.build import build_gold
        from processing.reconciliation.unify import build_unified
        build_unified(self.spark, dates)
        build_gold(self.spark, dates, as_of)

    def rec(self, cafe="CAFE_001", hour=10):
        return self.table("gold_transaction_reconciliation").where(f"cafe_id='{cafe}' AND business_hour={hour}").first()

    def kpi(self, cafe="ALL"):
        return self.table("gold_kpi_summary").where(f"cafe_id='{cafe}'").first()

    def table(self, name, layer="gold"):
        return self.lake.read(self.spark, layer, name)


@pytest.fixture
def world(spark, lake_dir):
    return World(spark)


# 10:05 UTC = 10 h a Casablanca : le Maroc est a UTC+0 depuis le 20 septembre 2026 (decret n. 2.26.530, tzdata 2026)
def service(i, cafe="CAFE_001", ts="2026-12-18T10:05:00.000Z", **kw):
    return {"event_id": f"EVT_{i}", "cafe_id": cafe, "camera_id": "CAM_001", "session_id": "S1", "timestamp": ts, "object_type": "cup", "track_id": i,
            "confidence": 0.9, "direction": "service", "countable": True, "event_type": "drink_served", "source": "test", **kw}


def ticket(i, total, cafe="CAFE_001", ts="2026-12-18T10:04:00.000Z", status="paid", refund=0.0, updated="2026-12-18T10:04:30.000Z", **kw):
    return {"transaction_id": f"TX_{i}", "cafe_id": cafe, "transaction_ts": ts, "status": status, "total_amount": total, "refund_amount": refund,
            "currency": "MAD", "payment_method": "cash", "updated_at": updated, **kw}


def line(i, tx, qty=1, price=15.0, discount=0.0, product="P001", offered=False, updated="2026-12-18T10:04:30.000Z", **kw):
    return {"item_id": f"IT_{i}", "transaction_id": f"TX_{tx}", "product_id": product, "quantity": qty, "unit_price": price, "discount_amount": discount,
            "line_amount": round(qty * price - discount, 2), "is_offered": offered, "updated_at": updated, **kw}


@pytest.fixture
def make():
    class M:
        pass
    M.service, M.ticket, M.line = staticmethod(service), staticmethod(ticket), staticmethod(line)
    return M


def in_compose() -> bool:
    return "PG_HOST" in os.environ and "ANALYTICS_WRITER_PASSWORD" in os.environ
