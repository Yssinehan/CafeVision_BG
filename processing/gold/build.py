"""Couche Gold : agregats metier calcules a partir des faits reconcilies."""
from datetime import datetime, timezone

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from configs import settings
from configs.logging_config import get_logger
from processing import lake
from processing.reconciliation.unify import lambda_overlap

log = get_logger("gold")
TZ = settings()["project"]["timezone"]
R = settings()["reconciliation"]
HOUR = ["cafe_id", "business_date", "business_hour"]
DAY = ["cafe_id", "business_date"]


def service_counts(services: DataFrame) -> DataFrame:
    return services.groupBy(*HOUR, "object_type").agg(F.count("*").alias("served_drinks"), F.round(F.avg("confidence"), 4).alias("avg_confidence"),
                                                      F.sum(F.col("is_late").cast("int")).alias("late_events"))


def sales(facts: DataFrame, keys: list[str]) -> DataFrame:
    """Le panier moyen est calcule au niveau du ticket : la jointure ticket/lignes ne le fausse pas."""
    tickets = facts.where("is_valid").groupBy(*keys, "transaction_id").agg(F.sum("net_amount").alias("net")).where("net > 0") \
        .groupBy(*keys).agg(F.count("*").alias("tickets"))
    base = facts.groupBy(*keys).agg(
        F.sum("billed_quantity").alias("billed_drinks"), F.sum("offered_quantity").alias("offered_drinks"),
        F.sum("cancelled_quantity").alias("cancelled_drinks"), F.sum("net_amount").cast("decimal(14,2)").alias("revenue"),
        F.countDistinct("transaction_id").alias("all_tickets"),
        F.countDistinct(F.when(F.col("status") == "cancelled", F.col("transaction_id"))).alias("cancelled_tickets"))
    return (base.join(tickets, keys, "left").withColumn("tickets", F.coalesce("tickets", F.lit(0)))
            .withColumn("avg_basket", F.when(F.col("tickets") > 0, F.round(F.col("revenue") / F.col("tickets"), 2))))


def product_performance(facts: DataFrame, products: DataFrame) -> DataFrame:
    return (facts.groupBy(*DAY, "product_id").agg(F.sum("billed_quantity").alias("billed_drinks"), F.sum("net_amount").cast("decimal(14,2)").alias("revenue"))
            .join(F.broadcast(products.select("product_id", "product_name", "category")), "product_id"))


def reconcile(services: DataFrame, facts: DataFrame, as_of: datetime | None = None) -> DataFrame:
    """Compare boissons servies et facturees par cafe et heure locale.

    gap = servies - facturees ; unexplained_gap retire les boissons offertes enregistrees en caisse.
    L'ecart est `provisoire` tant que la fin de la fenetre + tolerance n'est pas depassee.
    """
    served = services.groupBy(*HOUR).agg(F.count("*").alias("served_drinks"))
    price = facts.where("billed_quantity > 0").groupBy(*DAY).agg(
        (F.sum("net_amount") / F.sum("billed_quantity")).cast("double").alias("p_avg"),
        F.expr("percentile_approx(double(unit_price), 0.25)").alias("p_low"), F.expr("percentile_approx(double(unit_price), 0.75)").alias("p_high"))
    df = served.join(sales(facts, HOUR), HOUR, "full").join(price, DAY, "left")
    df = df.fillna(0, ["served_drinks", "billed_drinks", "offered_drinks", "cancelled_drinks", "tickets", "all_tickets", "cancelled_tickets"])
    end = F.to_utc_timestamp(F.to_timestamp(F.concat_ws(" ", "business_date", F.format_string("%02d:00:00", "business_hour")), "yyyy-MM-dd HH:mm:ss"), TZ)
    now = F.lit(as_of or datetime.now(timezone.utc)).cast("timestamp")
    lost = F.greatest(F.col("unexplained_gap"), F.lit(0))
    return (df.withColumn("window_start_utc", end).withColumn("window_end_utc", end + F.expr("INTERVAL 1 HOUR"))
            .withColumn("gap", F.col("served_drinks") - F.col("billed_drinks"))
            .withColumn("gap_rate_pct", F.when(F.col("served_drinks") > 0, F.round(100 * F.col("gap") / F.col("served_drinks"), 2)))
            .withColumn("unexplained_gap", F.col("gap") - F.col("offered_drinks"))
            # Ventes sans aucun service observé : camera probablement indisponible, l'ecart n'a pas de sens
            .withColumn("is_comparable", ~((F.col("served_drinks") == 0) & (F.col("billed_drinks") + F.col("offered_drinks") >= R["min_gap_units"])))
            .withColumn("gap_status", F.when(now >= F.col("window_end_utc") + F.expr(f"INTERVAL {R['tolerance_minutes']} MINUTES"), "confirme").otherwise("provisoire"))
            # Produit inconnu : estimation au prix moyen du cafe ce jour-la, bornee par les quartiles de prix
            .withColumn("estimated_loss", F.when(F.col("is_comparable"), F.round(lost * F.col("p_avg"), 2)))
            .withColumn("estimated_loss_low", F.when(F.col("is_comparable"), F.round(lost * F.col("p_low"), 2)))
            .withColumn("estimated_loss_high", F.when(F.col("is_comparable"), F.round(lost * F.col("p_high"), 2)))
            .withColumn("computed_at", F.current_timestamp())
            .select(*HOUR, "window_start_utc", "window_end_utc", "served_drinks", "billed_drinks", "offered_drinks", "cancelled_drinks", "tickets", "all_tickets",
                    "cancelled_tickets", F.coalesce("revenue", F.lit(0)).cast("decimal(14,2)").alias("revenue"), "gap", "gap_rate_pct", "unexplained_gap",
                    "is_comparable", "gap_status", "estimated_loss", "estimated_loss_low", "estimated_loss_high", "computed_at"))


REASONS = {
    "ecart_positif": "Facturation tardive ou oubliée ; boisson offerte non saisie ; annulation après service ; fausse détection. À verifier, ne constitue pas une fraude avérée.",
    "ecart_negatif": "Boisson non détectée (occlusion, angle mort) ; vente à emporter hors champ ; commande saisie avant le service.",
    "panne_camera_suspectee": "Ventes enregistrées sans aucun service observé : caméra arrêtée, déplacée ou obstruée.",
    "taux_annulation_eleve": "Erreurs de saisie ; formation du personnel ; rupture de stock ; annulations à examiner.",
}


def anomalies(rec: DataFrame) -> DataFrame:
    """Ecarts a verifier. L'identifiant depend de (cafe, fenetre, type) : un recalcul ne cree pas de doublon."""
    u = F.col("unexplained_gap")
    mag = F.abs(u)
    base = F.greatest("served_drinks", "billed_drinks")
    hourly = rec.withColumn("anomaly_type", F.when(~F.col("is_comparable"), "panne_camera_suspectee")
                            .when((mag >= R["min_gap_units"]) & (mag >= R["min_gap_rate"] * base), F.when(u > 0, "ecart_positif").otherwise("ecart_negatif")))
    hourly = hourly.where("anomaly_type IS NOT NULL").select(
        *HOUR, "anomaly_type", F.col("unexplained_gap").cast("double").alias("magnitude"), "served_drinks", "billed_drinks", "offered_drinks",
        "estimated_loss", "estimated_loss_low", "estimated_loss_high", "gap_status",
        F.when(F.col("anomaly_type") == "panne_camera_suspectee", "haute").when(mag >= R["high_gap_units"], "haute")
        .when(mag >= R["medium_gap_units"], "moyenne").otherwise("basse").alias("priority"))
    daily = rec.groupBy(*DAY).agg(F.sum("all_tickets").alias("t"), F.sum("cancelled_tickets").alias("c"), F.sum("served_drinks").alias("served_drinks"),
                                  F.sum("billed_drinks").alias("billed_drinks"), F.sum("offered_drinks").alias("offered_drinks"),
                                  F.when(F.max(F.when(F.col("gap_status") == "provisoire", 1).otherwise(0)) == 1, "provisoire").otherwise("confirme").alias("gap_status"))
    daily = daily.where((F.col("t") >= R["cancel_min_tickets"]) & (F.col("c") / F.col("t") >= R["cancel_rate_alert"])).select(
        *DAY, F.lit(None).cast("int").alias("business_hour"), F.lit("taux_annulation_eleve").alias("anomaly_type"),
        F.round(100 * F.col("c") / F.col("t"), 2).alias("magnitude"), "served_drinks", "billed_drinks", "offered_drinks",
        *[F.lit(None).cast("double").alias(c) for c in ("estimated_loss", "estimated_loss_low", "estimated_loss_high")], "gap_status", F.lit("moyenne").alias("priority"))
    causes = F.create_map(*[F.lit(x) for kv in REASONS.items() for x in kv])
    return (hourly.unionByName(daily)
            .withColumn("anomaly_id", F.substring(F.sha2(F.concat_ws("|", "cafe_id", "business_date", F.coalesce("business_hour", F.lit(-1)), "anomaly_type"), 256), 1, 20))
            .withColumn("possible_causes", causes[F.col("anomaly_type")]).withColumn("computed_at", F.current_timestamp()))


def cafe_performance(rec: DataFrame, cafes: DataFrame) -> DataFrame:
    ok = F.col("is_comparable")
    g = rec.groupBy("cafe_id").agg(
        F.sum("revenue").cast("decimal(16,2)").alias("revenue"), F.sum("tickets").alias("tickets"), F.sum("served_drinks").alias("served_drinks"),
        F.sum("billed_drinks").alias("billed_drinks"), F.sum("offered_drinks").alias("offered_drinks"), F.countDistinct("business_date").alias("active_days"),
        F.sum(F.when(ok, F.col("gap")).otherwise(0)).alias("gap"), F.sum(F.when(ok, F.col("served_drinks")).otherwise(0)).alias("_s"),
        F.round(F.sum("estimated_loss"), 2).alias("estimated_loss"))
    return (g.withColumn("gap_rate_pct", F.when(F.col("_s") > 0, F.round(100 * F.col("gap") / F.col("_s"), 2))).drop("_s")
            .withColumn("avg_basket", F.when(F.col("tickets") > 0, F.round(F.col("revenue") / F.col("tickets"), 2)))
            .withColumn("revenue_per_day", F.round(F.col("revenue") / F.col("active_days"), 2))
            .withColumn("revenue_rank", F.rank().over(Window.orderBy(F.desc("revenue"))))
            .join(F.broadcast(cafes.select("cafe_id", "cafe_name", "city", "region", "latitude", "longitude")), "cafe_id"))


def kpi_summary(rec: DataFrame, anom: DataFrame, facts: DataFrame) -> DataFrame:
    """KPI par cafe et pour la chaine (cafe_id = ALL). Le taux d'ecart est nul (NULL) si aucune boisson n'a ete servie."""
    ok = F.col("is_comparable")
    aggs = [F.sum("served_drinks").alias("served_drinks"), F.sum("billed_drinks").alias("billed_drinks"), F.sum("offered_drinks").alias("offered_drinks"),
            F.sum("revenue").cast("decimal(16,2)").alias("revenue"), F.sum("tickets").alias("tickets"), F.countDistinct("business_date").alias("active_days"),
            F.sum(F.when(ok, F.col("gap")).otherwise(0)).alias("gap_drinks"), F.sum(F.when(ok, F.col("served_drinks")).otherwise(0)).alias("comparable_served"),
            F.sum((ok & (F.col("gap") != 0)).cast("int")).alias("gap_windows"), F.round(F.sum("estimated_loss"), 2).alias("estimated_loss"),
            F.round(F.sum("estimated_loss_low"), 2).alias("estimated_loss_low"), F.round(F.sum("estimated_loss_high"), 2).alias("estimated_loss_high")]
    base = rec.groupBy("cafe_id").agg(*aggs).unionByName(rec.agg(*aggs).withColumn("cafe_id", F.lit("ALL")))
    n_anom = anom.groupBy("cafe_id").count().unionByName(anom.agg(F.count("*").alias("count")).withColumn("cafe_id", F.lit("ALL")))

    def top(df: DataFrame, value: str, name: str, by: list[str]) -> DataFrame:
        w = Window.partitionBy("cafe_id").orderBy(F.desc("_v"), by[0])
        each = df.groupBy("cafe_id", *by).agg(F.sum(value).alias("_v"))
        every = df.groupBy(*by).agg(F.sum(value).alias("_v")).withColumn("cafe_id", F.lit("ALL"))
        return each.unionByName(every).withColumn("_r", F.row_number().over(w)).where("_r = 1").select("cafe_id", F.col(by[0]).alias(name))

    return (base.join(n_anom.withColumnRenamed("count", "anomalies"), "cafe_id", "left").fillna(0, ["anomalies"])
            .join(top(rec, "served_drinks", "peak_hour", ["business_hour"]), "cafe_id", "left")
            .join(top(facts, "billed_quantity", "top_product_id", ["product_id"]), "cafe_id", "left")
            .withColumn("gap_rate_pct", F.when(F.col("comparable_served") > 0, F.round(100 * F.col("gap_drinks") / F.col("comparable_served"), 2)))
            .withColumn("avg_basket", F.when(F.col("tickets") > 0, F.round(F.col("revenue") / F.col("tickets"), 2)))
            .withColumn("revenue_per_day", F.round(F.col("revenue") / F.col("active_days"), 2)).withColumn("computed_at", F.current_timestamp()))


# Tables partitionnees par jour (recalcul limite aux journees touchees) et tables globales
DAILY_TABLES = ["gold_service_counts", "gold_hourly_sales", "gold_daily_sales", "gold_product_performance", "gold_transaction_reconciliation", "gold_anomalies"]
GLOBAL_TABLES = ["gold_cafe_performance", "gold_kpi_summary", "gold_lambda_overlap"]


def build_gold(spark: SparkSession, dates: list[str] | None = None, as_of: datetime | None = None) -> None:
    def scoped(t: str) -> DataFrame:
        df = lake.read(spark, "gold", t)
        return df if dates is None else df.where(F.col("business_date").isin(dates))

    sv, fs = scoped("fact_services").persist(), scoped("fact_sales").persist()
    cafes, products = lake.read(spark, "silver", "ref_cafes"), lake.read(spark, "silver", "ref_products")
    rec = reconcile(sv, fs, as_of).persist()
    frames = {"gold_service_counts": service_counts(sv), "gold_hourly_sales": sales(fs, HOUR), "gold_daily_sales": sales(fs, DAY),
              "gold_product_performance": product_performance(fs, products), "gold_transaction_reconciliation": rec, "gold_anomalies": anomalies(rec)}
    rec.count()  # materialise le cache avant les ecritures paralleles
    lake.parallel([lambda n=name, d=df: lake.overwrite(d, "gold", n, dates, "business_date") for name, df in frames.items()])
    full, anom = lake.read(spark, "gold", "gold_transaction_reconciliation").persist(), lake.read(spark, "gold", "gold_anomalies")
    full.count()
    lake.parallel([lambda: lake.overwrite(cafe_performance(full, cafes), "gold", "gold_cafe_performance"),
                   lambda: lake.overwrite(kpi_summary(full, anom, lake.read(spark, "gold", "fact_sales")), "gold", "gold_kpi_summary"),
                   lambda: lake.overwrite(lambda_overlap(spark), "gold", "gold_lambda_overlap")])
    for df in (sv, fs, rec, full):
        df.unpersist()
    log.info("Gold construit (%s)", "complet" if dates is None else f"journees {dates}")
