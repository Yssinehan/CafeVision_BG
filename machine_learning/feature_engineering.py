"""Variables de prevision : nombre de boissons servies pendant une heure cible, par cafe.

Chaque variable n'utilise que des heures strictement anterieures a l'heure cible (aucune fuite).
La grille horaire est complete (24 h par jour) et distingue :
  observe       heure d'ouverture avec donnees (zero = vraie absence de service)
  ferme         hors horaires d'ouverture
  sans_donnees  journee sans collecte, camera en panne, ou trois heures d'ouverture consecutives sans aucune donnee
  futur         heure non terminee ou posterieure aux donnees
"""
from datetime import datetime, timezone

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from configs.logging_config import get_logger
from processing import lake

log = get_logger("features")
NUMERIC = ["target_hour", "day_of_week", "day_of_month", "month", "is_weekend", "hour_sin", "hour_cos", "dow_sin", "dow_cos", "served_lag_1", "served_lag_24",
           "served_lag_168", "billed_lag_1", "billed_lag_24", "rolling_3h", "rolling_24h", "hist_avg_cafe", "hist_avg_cafe_hour"]
TARGET = "served_drinks"


def make_features(rec: DataFrame, cafes: DataFrame, as_of: datetime | None = None) -> DataFrame:
    """`rec` : gold_transaction_reconciliation ; `cafes` : referentiel avec horaires d'ouverture."""
    now = F.lit(as_of or datetime.now(timezone.utc)).cast("timestamp")
    span = rec.agg(F.to_date(F.min("business_date")).alias("a"), F.date_add(F.to_date(F.max("business_date")), 1).alias("b"))
    grid = (cafes.select("cafe_id", "opening_hour", "closing_hour").crossJoin(F.broadcast(span.select(F.explode(F.expr("sequence(a, b)")).alias("d"))))
            .crossJoin(F.broadcast(rec.sparkSession.range(24).select(F.col("id").cast("int").alias("target_hour")))))
    last = rec.where(F.col("window_end_utc") <= now).groupBy("cafe_id").agg(F.max(F.datediff(F.to_date("business_date"), F.lit("2020-01-01")) * 24 + F.col("business_hour")).alias("last_idx"))
    df = (grid.withColumn("business_date", F.date_format("d", "yyyy-MM-dd")).withColumn("idx", F.datediff("d", F.lit("2020-01-01")) * 24 + F.col("target_hour"))
          .join(rec.select("cafe_id", "business_date", F.col("business_hour").alias("target_hour"), F.col("served_drinks").alias("s"),
                           F.col("billed_drinks").alias("b"), "is_comparable"), ["cafe_id", "business_date", "target_hour"], "left")
          .join(F.broadcast(last), "cafe_id", "left"))
    by = Window.partitionBy("cafe_id").orderBy("idx")
    df = (df.withColumn("is_open", (F.col("target_hour") >= F.col("opening_hour")) & (F.col("target_hour") < F.col("closing_hour")))
          .withColumn("_has", F.col("s").isNotNull()).withColumn("_silent", (F.col("is_open") & ~F.col("_has")).cast("int"))
          # Plus longue serie silencieuse contenant l'heure : au moins 3 heures consecutives
          .withColumn("_run", F.greatest(*[F.sum("_silent").over(by.rowsBetween(a, a + 2)) for a in (-2, -1, 0)]))
          .withColumn("data_status", F.when(F.col("idx") > F.coalesce("last_idx", F.lit(-1)), "futur").when(~F.col("is_open"), "ferme")
                      .when(~F.coalesce("is_comparable", F.lit(True)) | ((F.col("_silent") == 1) & (F.col("_run") >= 3)), "sans_donnees").otherwise("observe"))
          .withColumn(TARGET, F.when(F.col("data_status").isin("observe", "ferme"), F.coalesce("s", F.lit(0))).cast("double"))
          .withColumn("_billed", F.when(F.col("data_status").isin("observe", "ferme"), F.coalesce("b", F.lit(0))).cast("double"))
          # Une heure fermee vaut 0 meme dans le futur : connu d'avance grace aux horaires
          .withColumn("_s", F.when(~F.col("is_open") & F.col(TARGET).isNull(), 0.0).otherwise(F.col(TARGET))))
    dow = F.weekday("d") + 1
    df = (df.withColumn("day_of_week", dow).withColumn("day_of_month", F.dayofmonth("d")).withColumn("month", F.month("d"))
          .withColumn("is_weekend", (dow >= 6).cast("int"))
          .withColumn("hour_sin", F.sin(2 * F.pi() * F.col("target_hour") / 24)).withColumn("hour_cos", F.cos(2 * F.pi() * F.col("target_hour") / 24))
          .withColumn("dow_sin", F.sin(2 * F.pi() * dow / 7)).withColumn("dow_cos", F.cos(2 * F.pi() * dow / 7)))
    same = Window.partitionBy("cafe_id", "target_hour", "is_weekend").orderBy("idx").rowsBetween(Window.unboundedPreceding, -1)
    past = by.rowsBetween(Window.unboundedPreceding, -1)
    df = (df.withColumn("hist_avg_cafe", F.avg(F.when(F.col("is_open"), F.col(TARGET))).over(past))
          .withColumn("hist_avg_cafe_hour", F.coalesce(F.avg(TARGET).over(same), "hist_avg_cafe"))
          .withColumn("rolling_3h", F.avg("_s").over(by.rowsBetween(-3, -1))).withColumn("rolling_24h", F.avg("_s").over(by.rowsBetween(-24, -1))))
    for n in (1, 24, 168):
        df = df.withColumn(f"served_lag_{n}", F.lag("_s", n).over(by))
    df = df.withColumn("billed_lag_1", F.lag("_billed", 1).over(by)).withColumn("billed_lag_24", F.lag("_billed", 24).over(by))
    df = df.withColumn("has_full_history", F.row_number().over(by) > 168)
    # Retard inconnu (panne) : moyenne historique du meme creneau, elle aussi connue avant l'heure cible
    for c in ("served_lag_1", "served_lag_24", "served_lag_168", "billed_lag_1", "billed_lag_24", "rolling_3h", "rolling_24h"):
        df = df.withColumn(c, F.coalesce(c, "hist_avg_cafe_hour"))
    return df.withColumn("is_weekend", F.col("is_weekend").cast("double")).select(
        "cafe_id", "business_date", "idx", "data_status", "is_open", "has_full_history", TARGET, *NUMERIC, F.current_timestamp().alias("computed_at"))


def build(spark: SparkSession) -> int:
    df = make_features(lake.read(spark, "gold", "gold_transaction_reconciliation"), lake.read(spark, "silver", "ref_cafes"))
    lake.overwrite(df, "gold", "gold_demand_features")
    return lake.read(spark, "gold", "gold_demand_features").count()


def training_rows(spark: SparkSession) -> DataFrame:
    """Heures observees avec 7 jours d'historique, limitees a la periode consolidee par le chemin batch."""
    last_batch = lake.read(spark, "gold", "fact_services").where("lambda_origin <> 'stream'").agg(F.max("business_date")).first()[0]
    return lake.read(spark, "gold", "gold_demand_features").where(
        (F.col("data_status") == "observe") & F.col("is_open") & F.col("has_full_history") & (F.col("business_date") <= last_batch))


def chronological_split(df: DataFrame, train: float, validation: float) -> tuple[DataFrame, DataFrame, DataFrame, list[int]]:
    """Coupe selon le temps (index horaire commun aux cafes) : aucun evenement futur dans le passe."""
    hours = [r[0] for r in df.select("idx").distinct().orderBy("idx").collect()]
    if len(hours) < 30:
        raise ValueError(f"Historique insuffisant pour entrainer un modele : {len(hours)} heures exploitables")
    a, b = hours[int(len(hours) * train)], hours[int(len(hours) * (train + validation))]
    return df.where(F.col("idx") < a), df.where((F.col("idx") >= a) & (F.col("idx") < b)), df.where(F.col("idx") >= b), [a, b]
