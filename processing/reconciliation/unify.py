"""Reconciliation Lambda : fusionne la vue batch et la vue streaming en faits uniques.

Un evenement present dans les deux chemins est compte une fois. Pour la caisse, la version la plus recente l'emporte
(updated_at puis LSN PostgreSQL), quel que soit le chemin par lequel elle est arrivee.
`lambda_origin` vaut batch, stream ou both et permet de mesurer le recouvrement.
"""
from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from configs.logging_config import get_logger
from processing import lake

log = get_logger("reconciliation")


def unify(df: DataFrame, key: str) -> DataFrame:
    w = Window.partitionBy(key)
    latest = w.orderBy(F.desc("version_ts"), F.desc("lsn"), F.desc("lambda_path"))
    return (df.withColumn("_paths", F.size(F.collect_set("lambda_path").over(w))).withColumn("_rn", F.row_number().over(latest)).where("_rn = 1")
            .withColumn("lambda_origin", F.when(F.col("_paths") > 1, "both").otherwise(F.col("lambda_path"))).drop("_paths", "_rn"))


def _scope(df: DataFrame, dates: list[str] | None) -> DataFrame:
    return df if dates is None else df.where(F.col("business_date").isin(dates))


def _keys(df: DataFrame) -> DataFrame:
    return (df.withColumn("date_key", F.regexp_replace("business_date", "-", "").cast("int")).withColumn("time_key", F.col("business_hour")))


def fact_services(camera: DataFrame) -> DataFrame:
    """Grain : une ligne par boisson servie observee (franchissement valide)."""
    u = unify(camera, "event_id").where("is_service")
    return _keys(u).select("event_id", "date_key", "time_key", "cafe_id", "camera_id", "business_date", "business_hour", "event_ts", "object_type",
                           "session_id", "track_id", "confidence", "source", "is_late", "lambda_origin", "processed_at")


def fact_sales(transactions: DataFrame, items: DataFrame) -> DataFrame:
    """Grain : une ligne de ticket. Montants nets des remises, annulations et remboursements."""
    tx = unify(transactions, "transaction_id").where("NOT is_deleted")
    it = unify(items, "item_id").where("NOT is_deleted").select("item_id", "transaction_id", "product_id", "quantity", "unit_price",
                                                                 "discount_amount", "line_amount", "is_offered", F.col("lambda_origin").alias("item_origin"))
    # Jointure N-1 (item -> ticket) : ne peut pas multiplier les lignes
    s = tx.join(it, "transaction_id")
    full_refund = (F.col("status") == "refunded") & (F.col("refund_amount") >= F.col("total_amount"))
    billed = F.col("status").isin("paid", "refunded") & ~full_refund
    keep = F.when(F.col("total_amount") > 0, 1 - F.col("refund_amount") / F.col("total_amount")).otherwise(F.lit(0))
    s = (s.withColumn("is_valid", billed)
         .withColumn("billed_quantity", F.when(billed & ~F.col("is_offered"), F.col("quantity")).otherwise(0))
         .withColumn("offered_quantity", F.when(billed & F.col("is_offered"), F.col("quantity")).otherwise(0))
         .withColumn("cancelled_quantity", F.when((F.col("status") == "cancelled") | full_refund, F.col("quantity")).otherwise(0))
         .withColumn("net_amount", F.when(billed, F.round(F.col("line_amount") * keep, 2)).otherwise(0).cast("decimal(12,2)")))
    return _keys(s).select("item_id", "transaction_id", "date_key", "time_key", "cafe_id", "product_id", "business_date", "business_hour",
                           F.col("event_ts").alias("transaction_ts"), "status", "payment_method", "quantity", "billed_quantity", "offered_quantity",
                           "cancelled_quantity", "unit_price", "discount_amount", "line_amount", "net_amount", "is_valid", "is_late", "lambda_origin", "processed_at")


def build_unified(spark: SparkSession, dates: list[str] | None = None) -> None:
    """Reconstruit les faits (tout, ou seulement les journees touchees par un micro-batch)."""
    services = fact_services(_scope(lake.read(spark, "silver", "camera_events"), dates))
    sales = fact_sales(_scope(lake.read(spark, "silver", "transactions"), dates), lake.read(spark, "silver", "transaction_items"))
    lake.parallel([lambda: lake.overwrite(services, "gold", "fact_services", dates, "business_date"),
                   lambda: lake.overwrite(sales, "gold", "fact_sales", dates, "business_date")])


def lambda_overlap(spark: SparkSession) -> DataFrame:
    """Controle de la fusion : volumes propres a chaque chemin et recouvrement."""
    parts = [lake.read(spark, "gold", t).groupBy("business_date", "lambda_origin").count().withColumn("fact", F.lit(t)) for t in ("fact_services", "fact_sales")]
    return parts[0].unionByName(parts[1]).withColumnRenamed("count", "row_count")
