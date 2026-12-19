"""Couche Bronze : donnees brutes conservees telles que recues, avec leurs metadonnees d'ingestion.

Une table par entite, meme schema pour le batch et le streaming :
  payload (JSON d'origine), op, lsn, source_ts + ingestion_timestamp, source_system, source_type, event_timestamp,
  kafka_topic, kafka_partition, kafka_offset, batch_id, schema_version
"""
import json
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from configs import ROOT, settings
from configs.kafka_config import TOPICS
from configs.logging_config import get_logger
from processing import lake
from processing.schemas import ENTITIES

log = get_logger("bronze")
RAW = ROOT / "data" / "raw"
EVENT_TS = {"camera_events": "timestamp", "transactions": "transaction_ts", "transaction_items": "updated_at"}
COLUMNS = ["bronze_id", "payload", "op", "lsn", "source_ts", "event_timestamp", "ingestion_timestamp", "source_system",
           "source_type", "kafka_topic", "kafka_partition", "kafka_offset", "batch_id", "schema_version"]


def _finish(df: DataFrame, entity: str) -> DataFrame:
    return (df.withColumn("event_timestamp", F.to_timestamp(F.get_json_object("payload", f"$.{EVENT_TS[entity]}")))
            .withColumn("ingestion_timestamp", F.current_timestamp())
            .withColumn("schema_version", F.lit(settings()["project"]["schema_version"]))
            .select(*COLUMNS))


def from_files(spark: SparkSession, entity: str, base: Path, days: list[str], version: str) -> DataFrame:
    """Partitions journalieres `days` d'une entite, lues en une fois. batch_id = version du dataset, entite et jour."""
    raw = spark.read.option("basePath", str(base)).parquet(*[str(base / f"business_date={d}") for d in days])
    fields = [c for c in raw.columns if c != "business_date"]
    df = raw.select(F.to_json(F.struct(*fields), {"ignoreNullFields": "false"}).alias("payload"),
                    F.concat(F.lit(f"{version}:{entity}:"), F.date_format("business_date", "yyyy-MM-dd")).alias("batch_id"))
    # Un doublon technique garde sa propre identite Bronze : il est conserve ici et dedoublonne en Silver
    occurrence = F.row_number().over(Window.partitionBy("batch_id", "payload").orderBy("payload"))
    df = (df.withColumn("bronze_id", F.sha2(F.concat_ws("|", "batch_id", "payload", occurrence), 256))
          .withColumn("op", F.lit("r")).withColumn("lsn", F.lit(0).cast("long"))
          .withColumn("source_ts", F.lit(None).cast("timestamp"))
          .withColumn("source_system", F.lit("camera" if entity == "camera_events" else "pos"))
          .withColumn("source_type", F.lit("batch")).withColumn("kafka_topic", F.lit(None).cast("string"))
          .withColumn("kafka_partition", F.lit(None).cast("int")).withColumn("kafka_offset", F.lit(None).cast("long")))
    return _finish(df, entity)


def from_kafka(kafka_df: DataFrame, entity: str, batch_id: str) -> DataFrame:
    """Messages Kafka d'une entite. Les enveloppes Debezium {before, after, source, op, ts_ms} sont depliees."""
    df = (kafka_df.where((F.col("topic") == _topic(entity)) & F.col("value").isNotNull())  # tombstones ignores
          .withColumn("v", F.col("value").cast("string")))
    if entity == "camera_events":
        df = (df.withColumn("payload", F.col("v")).withColumn("op", F.lit("c"))
              .withColumn("lsn", F.lit(0).cast("long")).withColumn("source_ts", F.col("timestamp"))
              .withColumn("source_system", F.lit("camera")))
    else:
        g = lambda p: F.get_json_object("v", p)  # noqa: E731
        df = (df.withColumn("op", g("$.op"))
              # DELETE : seule l'image `before` decrit la ligne supprimee (REPLICA IDENTITY FULL)
              .withColumn("payload", F.when(F.col("op") == "d", g("$.before")).otherwise(g("$.after")))
              .withColumn("payload", F.coalesce("payload", "v"))
              .withColumn("lsn", F.coalesce(g("$.source.lsn").cast("long"), F.lit(0).cast("long")))
              .withColumn("source_ts", (g("$.source.ts_ms").cast("double") / 1000).cast("timestamp"))
              .withColumn("source_system", F.lit("pos")))
    df = (df.withColumn("bronze_id", F.sha2(F.concat_ws("|", "topic", "partition", "offset"), 256))
          .withColumn("source_type", F.lit("stream")).withColumn("batch_id", F.lit(batch_id))
          .withColumnRenamed("topic", "kafka_topic").withColumnRenamed("partition", "kafka_partition")
          .withColumnRenamed("offset", "kafka_offset"))
    return _finish(df, entity)


def _topic(entity: str) -> str:
    return TOPICS[{"camera_events": "camera", "transactions": "transactions", "transaction_items": "items"}[entity]]


def manifest() -> dict:
    f = RAW / "_manifest.json"
    if not f.exists():
        raise SystemExit("Aucun dataset dans data/raw : lancer python -m generators.generate_historical_data")
    return json.loads(f.read_text(encoding="utf-8"))


def ingest_history(spark: SparkSession, raw: Path = RAW, version: str | None = None) -> dict[str, int]:
    """Charge les partitions journalieres pas encore presentes dans Bronze (registre = batch_id)."""
    version = version or manifest()["dataset_version"]
    counts = {}
    for entity in ENTITIES:
        done: set[str] = set()
        if lake.exists(spark, "bronze", entity):
            done = {r[0] for r in lake.read(spark, "bronze", entity).where("source_type='batch'").select("batch_id").distinct().collect()}
            others = {b.split(":")[0] for b in done} - {version}
            if others:
                raise SystemExit(f"Le lakehouse contient un autre dataset ({others}). Executer d'abord : "
                                 "python -m processing.pipeline reset-lake --yes")
        days = sorted(d.name.split("=")[1] for d in (raw / entity).glob("business_date=*"))
        todo = [d for d in days if f"{version}:{entity}:{d}" not in done]
        n = 0
        for i in range(0, len(todo), 100):  # lots bornes : plan Spark et memoire maitrises (profil bigdata)
            df = from_files(spark, entity, raw / entity, todo[i:i + 100], version).persist()
            n += df.count()
            lake.append(df, "bronze", entity, partition="source_type")
            df.unpersist()
        counts[entity] = n
        log.info("Bronze %s : %s partitions, %s lignes ajoutees", entity, len(todo), n)
    return counts
