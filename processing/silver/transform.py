"""Couche Silver : typage, controle Great Expectations, quarantaine, deduplication, derniere version.

Chaque table Silver conserve separement la vue batch et la vue streaming (colonne `lambda_path`).
Leur fusion est faite plus loin, dans processing/reconciliation.
"""
import hashlib
from dataclasses import asdict, dataclass

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from configs import settings
from configs.logging_config import get_logger
from processing import lake
from processing.bronze.ingest import RAW
from processing.schemas import ENTITIES, KEYS, PAYLOADS
from quality.expectations.suites import rules
from quality.validations.validator import Report, reasons, validate

log = get_logger("silver")
TZ = settings()["project"]["timezone"]
Q = settings()["quality"]
META = ["bronze_id", "op", "lsn", "source_ts", "source_type", "batch_id", "ingestion_timestamp", "payload"]


@dataclass
class Stats:
    batch_id: str
    entity: str
    source_type: str
    received: int
    accepted: int
    rejected: int
    duplicates: int
    missing_pct: float
    latency_avg_s: float | None
    latency_p95_s: float | None
    reports: list[Report]

    def as_row(self) -> dict:
        return {k: v for k, v in asdict(self).items() if k not in ("reports", "missing_pct")}


# --- Referentiels -------------------------------------------------------------------
def load_references(spark: SparkSession, raw=RAW) -> None:
    cafes = spark.read.csv(str(raw / "cafes.csv"), header=True, schema=(
        "cafe_id string, cafe_name string, city string, region string, latitude double, longitude double, "
        "opening_hour int, closing_hour int, camera_id string"))
    products = spark.read.csv(str(raw / "products.csv"), header=True,
                              schema="product_id string, product_name string, category string, unit_price double")
    lake.overwrite(cafes, "silver", "ref_cafes")
    lake.overwrite(products, "silver", "ref_products")


def references(spark: SparkSession) -> tuple[list[str], list[str]]:
    if not lake.exists(spark, "silver", "ref_cafes"):
        load_references(spark)
    return ([r[0] for r in lake.read(spark, "silver", "ref_cafes").select("cafe_id").collect()],
            [r[0] for r in lake.read(spark, "silver", "ref_products").select("product_id").collect()])


# --- Typage ---------------------------------------------------------------------------
def _local(df: DataFrame) -> DataFrame:
    """Reference en UTC (event_ts) ; date et heure metier dans le fuseau marocain."""
    loc = F.from_utc_timestamp("event_ts", TZ)
    return df.withColumn("business_date", F.date_format(loc, "yyyy-MM-dd")).withColumn("business_hour", F.hour(loc))


def type_entity(bronze: DataFrame, entity: str) -> DataFrame:
    df = bronze.select(*META, F.from_json("payload", PAYLOADS[entity]).alias("p")).select(*META, "p.*")
    plausible = ((F.col("event_ts") >= F.lit("2020-01-01").cast("timestamp"))
                 & (F.col("event_ts") <= F.col("ingestion_timestamp") + F.expr(f"INTERVAL {Q['max_future_minutes']} MINUTES")))
    if entity == "camera_events":
        df = (df.withColumn("event_ts", F.to_timestamp("timestamp"))
              .withColumn("object_type", F.lower(F.trim("object_type")))
              .withColumn("direction", F.coalesce(F.lower(F.trim("direction")), F.lit("unknown")))
              .withColumn("countable", F.coalesce("countable", F.lit(False)))
              .withColumn("ts_plausible", plausible)
              # Regle metier : une boisson servie = un franchissement valide, jamais une detection par image
              .withColumn("is_service", F.col("countable") & (F.col("direction") == "service")
                          & (F.col("event_type") == "drink_served") & (F.col("confidence") >= Q["min_confidence"]))
              .withColumn("is_late", F.coalesce(F.to_timestamp("received_at"), F.col("ingestion_timestamp")).cast("long")
                          - F.col("event_ts").cast("long") > 3600)
              .withColumn("version_ts", F.col("event_ts")))
        return _local(df).drop("timestamp", "received_at")
    version = F.when(F.col("op") == "d", F.greatest(F.to_timestamp("updated_at"), "source_ts")).otherwise(F.to_timestamp("updated_at"))
    df = df.withColumn("version_ts", version).withColumn("is_deleted", F.col("op") == "d")
    money = lambda c: F.col(c).cast("decimal(12,2)")  # noqa: E731
    if entity == "transactions":
        df = (df.withColumn("event_ts", F.to_timestamp("transaction_ts")).withColumn("status", F.lower(F.trim("status")))
              .withColumn("currency", F.upper(F.coalesce(F.trim("currency"), F.lit("MAD"))))
              .withColumn("currency", F.when(F.col("currency").isin("DH", "DHS"), "MAD").otherwise(F.col("currency")))
              .withColumn("payment_method", F.coalesce("payment_method", F.lit("unknown")))
              .withColumn("total_amount", money("total_amount")).withColumn("refund_amount", F.coalesce(money("refund_amount"), F.lit(0).cast("decimal(12,2)")))
              .withColumn("refund_ok", F.col("refund_amount") <= F.col("total_amount"))
              .withColumn("ts_plausible", plausible)
              .withColumn("is_late", F.to_timestamp("updated_at").cast("long") - F.col("event_ts").cast("long") > 1800))
        return _local(df).drop("transaction_ts", "updated_at")
    return (df.withColumn("quantity", F.col("quantity").cast("int"))
            .withColumn("unit_price", money("unit_price")).withColumn("line_amount", money("line_amount"))
            .withColumn("discount_amount", F.coalesce(money("discount_amount"), F.lit(0).cast("decimal(12,2)")))
            .withColumn("is_offered", F.coalesce("is_offered", F.lit(False)))
            .withColumn("amount_ok", F.abs(F.col("quantity") * F.col("unit_price") - F.col("discount_amount") - F.col("line_amount")) <= 0.02)
            .drop("updated_at"))


def _silver_shape(df: DataFrame, source_type: str) -> DataFrame:
    return (df.drop("payload", "ts_plausible", "refund_ok", "amount_ok").withColumn("lambda_path", F.lit(source_type))
            .withColumn("processed_at", F.current_timestamp()))


def ensure_tables(spark: SparkSession) -> None:
    """Cree les tables Silver vides manquantes : le streaming peut demarrer avant le premier batch."""
    empty = spark.createDataFrame([], "bronze_id string, op string, lsn long, source_ts timestamp, source_type string, batch_id string, "
                                      "ingestion_timestamp timestamp, payload string")
    for entity in ENTITIES:
        if not lake.exists(spark, "silver", entity):
            _silver_shape(type_entity(empty, entity), "batch").write.format("delta").partitionBy("lambda_path").save(lake.path("silver", entity))


# --- Traitement d'un lot ------------------------------------------------------------------
def process(spark: SparkSession, bronze: DataFrame, entity: str, source_type: str, batch_id: str) -> Stats | None:
    """Valide un lot Bronze puis l'integre dans Silver. Rejouable sans effet supplementaire."""
    cafes, products = references(spark)
    suite = rules(entity, cafes, products)
    key = KEYS[entity]
    typed = type_entity(bronze, entity).persist()
    try:
        if typed.isEmpty():
            return None
        entry = validate(typed, entity, suite)
        flagged = typed.withColumn("reject_reasons", reasons(suite)).persist()
        bad, good = flagged.where(F.size("reject_reasons") > 0), flagged.where(F.size("reject_reasons") == 0).drop("reject_reasons")

        w = Window.partitionBy(key).orderBy(F.desc("version_ts"), F.desc("lsn"), "bronze_id")
        latest = _silver_shape(good.withColumn("_rn", F.row_number().over(w)).where("_rn = 1").drop("_rn"), source_type).persist()
        # Barriere : aucune ligne non conforme ne doit entrer dans Silver. Ce second passage est reserve au batch :
        # en streaming, le filtre ci-dessus applique deja les memes regles et la latence compte
        gate = None if source_type == "stream" else validate(latest.withColumn("ts_plausible", F.lit(True)).withColumn("refund_ok", F.lit(True)).withColumn("amount_ok", F.lit(True)),
                        entity, suite, phase="sortie_silver")
        if gate and not (gate.critical_ok and gate.unexpected(f"{key}_unique") == 0):
            failed = [r for r in gate.results if not r["success"]]
            raise RuntimeError(f"Barriere qualite Silver franchie par des donnees invalides : {failed}")

        a = flagged.agg(
            F.count("*").alias("n"), F.sum((F.size("reject_reasons") > 0).cast("int")).alias("bad"),
            F.countDistinct(F.when(F.size("reject_reasons") == 0, F.struct(key, "version_ts", "lsn"))).alias("versions"),
            F.avg(F.expr("CASE WHEN source_type='stream' THEN double(ingestion_timestamp) - double(source_ts) END")).alias("lat"),
            F.expr("percentile_approx(CASE WHEN source_type='stream' THEN double(ingestion_timestamp) - double(source_ts) END, 0.95)").alias("p95")).first()
        checks = [r for r in entry.results if r["expectation"] == "ExpectColumnValuesToNotBeNull"]
        missing = 100 * sum(r["unexpected"] for r in checks) / max(1, a.n * len(checks))

        lake.merge_latest(latest, "silver", entity, ["lambda_path", key], ["version_ts", "lsn"], partition="lambda_path")
        if a.bad:
            q = bad.select("bronze_id", F.lit(entity).alias("entity"), F.col(key).alias("record_key"), "payload", "reject_reasons",
                           "source_type", "batch_id", F.current_timestamp().alias("quarantined_at"))
            lake.merge_latest(q, "quarantine", "rejected_records", ["bronze_id"], ["quarantined_at"])
        latest.unpersist()
        flagged.unpersist()
        return Stats(batch_id, entity, source_type, a.n, a.n - a.bad, a.bad, a.n - a.bad - a.versions, round(missing, 4), a.lat, a.p95, [r for r in (entry, gate) if r])
    finally:
        typed.unpersist()


def _pending(spark: SparkSession, entity: str) -> tuple[DataFrame, list[str]]:
    b = lake.read(spark, "bronze", entity).where("source_type = 'batch'")
    ids = {r[0] for r in b.select("batch_id").distinct().collect()}
    if lake.exists(spark, "silver", "_ledger"):
        ids -= {r[0] for r in lake.read(spark, "silver", "_ledger").where(F.col("entity") == entity).select("batch_id").collect()}
    return b, sorted(ids)


def check_bronze(spark: SparkSession, everything: bool = False) -> list[Report]:
    """Controle Great Expectations seul, sans ecriture : partitions en attente, ou tout Bronze."""
    cafes, products = references(spark)
    out = []
    for entity in ENTITIES:
        b, ids = _pending(spark, entity)
        df = lake.read(spark, "bronze", entity) if everything else b.where(F.col("batch_id").isin(ids))
        if everything or ids:
            typed = type_entity(df, entity).persist()
            out.append(validate(typed, entity, rules(entity, cafes, products), "controle_bronze"))
            typed.unpersist()
    return out


def process_pending_history(spark: SparkSession) -> list[Stats]:
    """Traite les partitions Bronze batch qui ne figurent pas encore dans le registre Silver."""
    out = []
    for entity in ENTITIES:
        b, ids = _pending(spark, entity)
        if not ids:
            log.info("Silver %s : rien de nouveau", entity)
            continue
        for i in range(0, len(ids), 100):
            part = ids[i:i + 100]
            group = f"batch-{entity}-{hashlib.sha256('|'.join(part).encode()).hexdigest()[:12]}"
            stats = process(spark, b.where(F.col("batch_id").isin(part)), entity, "batch", group)
            lake.append(spark.createDataFrame([(entity, x) for x in part], "entity string, batch_id string"), "silver", "_ledger")
            if stats:
                out.append(stats)
                log.info("Silver %s : recus=%s acceptes=%s rejetes=%s doublons=%s", entity, stats.received, stats.accepted, stats.rejected, stats.duplicates)
    return out
