"""Generateur, adaptateur CafeVision, schemas et depliage Debezium (sans service externe)."""
import json
from datetime import date, datetime, timezone

import pandas as pd
import pytest

from generators.generate_historical_data import generate
from ingestion.cafevision_adapter import read_rows, to_event
from ingestion.schema import schema_errors, stable_event_id


@pytest.fixture(scope="module")
def raw(tmp_path_factory):
    from configs import settings
    settings()["generator"]["profiles"]["tiny"] = {"cafes": 2, "days": 14, "drinks_per_day": 200}
    out = tmp_path_factory.mktemp("raw")
    return out, generate("tiny", date(2026, 12, 18), out=out)


def load(out, name):
    return pd.concat([pd.read_parquet(f) for f in sorted(out.glob(f"{name}/*/part.parquet"))], ignore_index=True)


def test_generation_is_reproducible(raw, tmp_path):
    out, m = raw
    again = generate("tiny", date(2026, 12, 18), out=tmp_path)
    assert again["rows"] == m["rows"] and again["dataset_version"] == m["dataset_version"]
    pd.testing.assert_frame_equal(load(out, "camera_events"), load(tmp_path, "camera_events"))


def test_volume_and_relations(raw):
    out, _ = raw
    sv, tx, it = (load(out, n) for n in ("services", "transactions", "transaction_items"))
    assert 0.7 < len(sv) / (2 * 14 * 200) < 1.3
    assert set(it.transaction_id) <= set(tx.transaction_id)
    assert set(sv.transaction_id.dropna()) <= set(tx.transaction_id)
    assert {"paid", "cancelled"} <= set(tx.status.dropna())
    hours = pd.to_datetime(tx.transaction_ts, utc=True, format="ISO8601").dt.tz_convert("Africa/Casablanca").dt.hour
    assert hours.min() >= 7 and hours.max() <= 22  # aucune vente cafe ferme


def test_controlled_defects_exist(raw):
    out, _ = raw
    cam = load(out, "camera_events")
    assert cam.event_id.duplicated().sum() > 0
    assert (cam.confidence > 1).sum() + cam.isna().any(axis=1).sum() > 0
    assert (~cam.countable).sum() > 0


def test_existing_dataset_is_protected(raw):
    out, _ = raw
    with pytest.raises(SystemExit, match="--force"):
        generate("tiny", date(2026, 12, 17), out=out)


def test_live_simulation_is_shared_between_scripts():
    from generators.live import LiveSimulator
    a, b = LiveSimulator(False, False), LiveSimulator(False, False)
    slot = 179000000
    orders = [o for s in range(slot, slot + 30) for o in a.orders("CAFE_001", s, 6)]
    assert orders and orders == [o for s in range(slot, slot + 30) for o in b.orders("CAFE_001", s, 6)]
    assert schema_errors(a.event(orders[0], 0, "cup")) == []


def test_adapter_maps_cafevision_export():
    from configs import ROOT
    rows = list(read_rows(ROOT / "data" / "samples" / "cafevision_events_exemple.csv"))
    start = datetime.fromisoformat("2026-12-18T09:00:00+01:00")
    ev = [to_event(r, "CAFE_001", "CAM_001", "S1", start) for r in rows]
    assert [e["direction"] for e in ev] == ["service", "service", "return", "service"]
    assert ev[0]["timestamp"] == "2026-12-18T08:00:08.200Z" and not ev[2]["countable"]
    assert all(schema_errors(e) == [] for e in ev) and "beverage_hint" not in ev[0]
    with pytest.raises(ValueError, match="fuseau"):
        to_event(rows[0], "CAFE_001", "CAM_001", "S1", datetime(2026, 12, 18))


def test_adapter_rejects_unknown_csv(tmp_path):
    f = tmp_path / "x.csv"
    f.write_text("a,b\n1,2\n")
    with pytest.raises(ValueError, match="non reconnu"):
        list(read_rows(f))


def test_event_id_survives_tracker_restart():
    a = stable_event_id("CAFE_001", "CAM_001", "S1", 1, "t")
    assert a == stable_event_id("CAFE_001", "CAM_001", "S1", 1, "t") and a != stable_event_id("CAFE_001", "CAM_001", "S2", 1, "t")


def test_schema_errors():
    assert "champ manquant : event_id" in schema_errors({"cafe_id": "X"})


def test_debezium_envelopes(spark):
    """Creation, suppression et tombstone d'une enveloppe Debezium."""
    from processing.bronze.ingest import from_kafka
    row = {"transaction_id": "T1", "cafe_id": "CAFE_001", "transaction_ts": "2026-12-18T10:00:00Z", "updated_at": "2026-12-18T10:00:00Z"}
    src = {"lsn": 77, "ts_ms": 1766052000000}
    now = datetime.now(timezone.utc)
    msgs = [json.dumps({"before": None, "after": row, "op": "c", "source": src}), json.dumps({"before": row, "after": None, "op": "d", "source": src}), None]
    df = spark.createDataFrame([(b"k", m.encode() if m else None, "cafevision.pos.transactions", 0, i, now) for i, m in enumerate(msgs)],
                               "key binary, value binary, topic string, partition int, offset long, timestamp timestamp")
    out = from_kafka(df, "transactions", "b").orderBy("kafka_offset").collect()
    assert [r.op for r in out] == ["c", "d"] and all(json.loads(r.payload)["transaction_id"] == "T1" for r in out)
    assert out[0].lsn == 77 and out[0].source_type == "stream" and out[0].event_timestamp is not None


def test_bronze_history_is_idempotent(spark, lake_dir, raw):
    from processing import lake
    from processing.bronze.ingest import ingest_history
    out, m = raw
    first = ingest_history(spark, out, m["dataset_version"])
    second = ingest_history(spark, out, m["dataset_version"])
    assert first["camera_events"] == m["rows"]["camera_events"] and set(second.values()) == {0}
    assert lake.read(spark, "bronze", "camera_events").count() == m["rows"]["camera_events"]
