"""Faits derives. fact_sales et fact_services sont produits par processing/reconciliation.

Granularites :
  fact_sales           une ligne de ticket (item_id)
  fact_services        une boisson servie observee (event_id)
  fact_reconciliation  un cafe x une heure locale
  fact_anomalies       une anomalie (anomaly_id)
  fact_predictions     un cafe x une heure cible x un modele x un type de prediction
"""
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from processing import lake

TABLES = ["fact_sales", "fact_services", "fact_reconciliation", "fact_anomalies", "fact_predictions"]
def date_key():
    """Fonction et non constante : une expression Spark ne peut pas etre creee a l'import, avant la session."""
    return F.regexp_replace("business_date", "-", "").cast("int").alias("date_key")


def build(spark: SparkSession, dates: list[str] | None = None) -> None:
    sources = {"fact_reconciliation": ("gold_transaction_reconciliation", [
                   "served_drinks", "billed_drinks", "offered_drinks", "cancelled_drinks", "revenue", "gap", "unexplained_gap", "is_comparable", "gap_status", "estimated_loss"]),
               "fact_anomalies": ("gold_anomalies", ["anomaly_id", "anomaly_type", "priority", "magnitude", "estimated_loss", "gap_status"])}
    for name, (src, cols) in sources.items():
        df = lake.read(spark, "gold", src)
        if dates is not None:
            df = df.where(F.col("business_date").isin(dates))
        lake.overwrite(df.select(date_key(), F.col("business_hour").alias("time_key"), "cafe_id", "business_date", *cols), "gold", name, dates, "business_date")
    if lake.exists(spark, "gold", "gold_predictions"):
        df = lake.read(spark, "gold", "gold_predictions")
        lake.overwrite(df.select(date_key(), F.col("target_hour").alias("time_key"), "cafe_id", "model_name", "prediction_type", "predicted_drinks", "actual_drinks", "training_id"),
                       "gold", "fact_predictions")
