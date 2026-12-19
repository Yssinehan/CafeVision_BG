"""Demonstration : des donnees volontairement incorrectes sont detectees et motivees, sans ecrire dans le lakehouse.

    python -m quality.demo_invalid_data
"""
import json
from datetime import datetime, timezone

from pyspark.sql import functions as F

from configs.spark_config import get_spark
from processing.silver.transform import type_entity
from quality.expectations.suites import rules
from quality.validations.validator import reasons, validate

CAFES, PRODUCTS = ["CAFE_001"], ["P001"]
OK = {"event_id": "E1", "cafe_id": "CAFE_001", "camera_id": "CAM_001", "session_id": "S1", "timestamp": "2026-12-01T10:00:00Z", "object_type": "cup",
      "track_id": 1, "confidence": 0.9, "direction": "service", "countable": True, "event_type": "drink_served", "source": "demo"}
BAD = [OK, {**OK}, {**OK, "event_id": "E2", "confidence": 1.7}, {**OK, "event_id": "E3", "cafe_id": "CAFE_999"},
       {**OK, "event_id": "E4", "timestamp": "pas-une-date"}, {**OK, "event_id": "E5", "object_type": "chair"},
       {**OK, "event_id": None}, {**OK, "event_id": "E6", "timestamp": "2099-01-01T00:00:00Z"}]


def bronze_frame(spark, payloads: list[dict], source_type: str = "batch"):
    now = datetime.now(timezone.utc)
    rows = [(f"B{i}", p.pop("_op", "c") if "_op" in p else "c", int(p.pop("_lsn", 0)) if "_lsn" in p else 0, now, source_type, "demo", now, json.dumps(p))
            for i, p in enumerate(dict(x) for x in payloads)]
    return spark.createDataFrame(rows, "bronze_id string, op string, lsn long, source_ts timestamp, source_type string, batch_id string, "
                                       "ingestion_timestamp timestamp, payload string")


def main() -> None:
    spark = get_spark("demo-qualite")
    df = type_entity(bronze_frame(spark, BAD), "camera_events").persist()
    suite = rules("camera_events", CAFES, PRODUCTS)
    rep = validate(df, "camera_events", suite)
    print(f"\n{'REGLE':<26}{'SEVERITE':<10}{'STATUT':<9}LIGNES EN ECHEC")
    for r in rep.results:
        print(f"{r['rule']:<26}{r['severity']:<10}{'OK' if r['success'] else 'ECHEC':<9}{r['unexpected']}")
    df.select("event_id", "cafe_id", "confidence", "object_type", reasons(suite).alias("motifs_de_rejet")).show(truncate=False)
    n = df.where(F.size(reasons(suite)) > 0).count()
    print(f"{n} lignes sur {rep.total} partiraient en quarantaine ; le doublon E1 est dedoublonne.")


if __name__ == "__main__":
    main()
