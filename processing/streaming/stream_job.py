"""Chemin temps reel : Kafka -> Spark Structured Streaming -> Bronze -> Great Expectations -> Silver -> Gold -> PostgreSQL.

    --mode continuous   service permanent (conteneur `streaming`)
    --mode available    traite tout ce qui est disponible puis s'arrete (demonstration orchestree, tests)

Garantie : Kafka est relu depuis le checkpoint apres un arret ; Bronze ignore un micro-batch deja ecrit (txnVersion),
Silver procede par MERGE et Gold remplace des journees entieres. Un micro-batch rejoue ne compte donc rien deux fois.
"""
import argparse
import json
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from configs import env, lake_root
from configs.kafka_config import TOPICS, bootstrap
from configs.logging_config import get_logger
from configs.spark_config import get_spark
from processing import lake
from processing.bronze.ingest import from_kafka
from processing.gold.build import build_gold
from processing.metrics import new_run_id, stage
from processing.reconciliation.unify import build_unified
from processing.schemas import ENTITIES
from processing.silver.transform import ensure_tables, process
from quality.validations.report import publish as publish_quality
from warehouse.facts.build import build as build_facts
from warehouse.publish import publish

log = get_logger("streaming")
HEARTBEAT = Path("/tmp/cafevision_stream_heartbeat")


def affected_dates(spark: SparkSession, batches: dict[str, DataFrame]) -> list[str]:
    """Journees metier touchees par le micro-batch, y compris par une ligne de ticket ou une correction tardive."""
    ids = []
    if "camera_events" in batches:
        ids.append(lake.read(spark, "silver", "camera_events").where("lambda_path='stream'").join(
            batches["camera_events"].select("bronze_id"), "bronze_id", "left_semi").select("business_date"))
    tx_ids = [batches[e].select(F.get_json_object("payload", "$.transaction_id").alias("transaction_id")) for e in ("transactions", "transaction_items") if e in batches]
    for t in tx_ids:
        ids.append(lake.read(spark, "silver", "transactions").join(t.distinct(), "transaction_id", "left_semi").select("business_date"))
    out: set[str] = set()
    for d in ids:
        out |= {r[0] for r in d.distinct().collect() if r[0]}
    return sorted(out)


class MicroBatch:
    def __init__(self, stream_id: str):
        self.stream_id, self.run_id, self.announced = stream_id, new_run_id("stream"), set()

    def __call__(self, kafka_df: DataFrame, epoch: int) -> None:
        spark = kafka_df.sparkSession
        kafka_df = kafka_df.persist()
        try:
            n = kafka_df.count()
            if n == 0:
                return
            with stage(self.run_id, "stream_microbatch") as info, lake.lake_lock():
                info["rows_out"] = n
                batch_id, batches, stats = f"stream-{self.stream_id}-{epoch}", {}, []
                for entity in ENTITIES:
                    df = from_kafka(kafka_df, entity, batch_id).persist()
                    if df.isEmpty():
                        df.unpersist()
                        continue
                    lake.append(df, "bronze", entity, txn=(f"{self.stream_id}-{entity}", epoch), partition="source_type")
                    s = process(spark, df, entity, "stream", batch_id)
                    if s:
                        stats.append(s)
                    batches[entity] = df
                dates = affected_dates(spark, batches)
                if dates:
                    build_unified(spark, dates)
                    build_gold(spark, dates)
                    build_facts(spark, dates)
                    publish(spark, dates)
                publish_quality(stats)
                self.emit(spark, batch_id, dates, batches)
                info["message"] = json.dumps({"epoch": epoch, "dates": dates, **{s.entity: [s.accepted, s.rejected] for s in stats}})
                for df in batches.values():
                    df.unpersist()
        finally:
            kafka_df.unpersist()

    def emit(self, spark: SparkSession, batch_id: str, dates: list[str], batches: dict[str, DataFrame]) -> None:
        """Diffuse services valides, rejets et nouvelles anomalies (livraison au moins une fois, cle stable)."""
        def send(df: DataFrame, topic: str, key: str) -> None:
            (df.select(F.col(key).cast("string").alias("key"), F.to_json(F.struct(*df.columns)).alias("value"))
             .write.format("kafka").option("kafka.bootstrap.servers", bootstrap()).option("topic", topic).save())

        if "camera_events" in batches:
            sv = lake.read(spark, "silver", "camera_events").where((F.col("batch_id") == batch_id) & F.col("is_service"))
            send(sv.select("event_id", "cafe_id", "camera_id", "event_ts", "object_type", "confidence"), TOPICS["services"], "event_id")
        if lake.exists(spark, "quarantine", "rejected_records"):
            q = lake.read(spark, "quarantine", "rejected_records").where(F.col("batch_id") == batch_id)
            send(q.select("bronze_id", "entity", "record_key", "payload", "reject_reasons"), TOPICS["dead_letter"], "bronze_id")
        if dates:
            a = lake.read(spark, "gold", "gold_anomalies").where(F.col("business_date").isin(dates))
            new = [r[0] for r in a.select("anomaly_id").collect() if r[0] not in self.announced]
            if new:
                send(a.where(F.col("anomaly_id").isin(new)).select("anomaly_id", "cafe_id", "business_date", "business_hour", "anomaly_type", "priority", "magnitude", "gap_status"),
                     TOPICS["anomalies"], "anomaly_id")
                self.announced |= set(new)


@contextmanager
def single_stream():
    """Un checkpoint ne supporte qu'un seul flux : le second lancement renonce au lieu de le corrompre."""
    import fcntl
    with open(Path(lake_root()) / ".stream.lock", "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield True


def run(mode: str, spark: SparkSession | None = None, max_offsets: int = 20000) -> str:
    with single_stream() as free:
        if not free:
            log.info("Un flux utilise deja ce checkpoint : rien a faire")
            return "flux continu deja actif"
        _run(mode, spark or get_spark("cafevision-streaming"), max_offsets)
        return "messages en attente traites"


def _run(mode: str, spark: SparkSession, max_offsets: int) -> None:
    checkpoint = Path(lake_root()) / "checkpoints" / "lambda_stream"
    checkpoint.mkdir(parents=True, exist_ok=True)
    id_file = checkpoint.parent / "lambda_stream.id"
    if not any(checkpoint.iterdir()):  # nouveau checkpoint = nouvelle numerotation des micro-batchs
        id_file.write_text(uuid.uuid4().hex[:8])
    with lake.lake_lock():
        ensure_tables(spark)
    reader = (spark.readStream.format("kafka").option("kafka.bootstrap.servers", bootstrap())
              .option("subscribe", ",".join(TOPICS[k] for k in ("camera", "transactions", "items")))
              .option("startingOffsets", "earliest").option("maxOffsetsPerTrigger", max_offsets).option("failOnDataLoss", "false").load())
    writer = reader.writeStream.foreachBatch(MicroBatch(id_file.read_text())).option("checkpointLocation", str(checkpoint))
    if mode == "available":
        writer.trigger(availableNow=True).start().awaitTermination()
        return
    query = writer.trigger(processingTime=f"{env('STREAM_TRIGGER_SECONDS', '20')} seconds").start()
    log.info("Flux continu demarre (checkpoint %s)", checkpoint)
    while query.isActive:
        HEARTBEAT.write_text(datetime.now(timezone.utc).isoformat())
        query.awaitTermination(10)
        time.sleep(0.1)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mode", choices=["continuous", "available"], default="available")
    run(p.parse_args().mode)
