"""Dimensions du modele en etoile. Cles metier stables ; historisation SCD type 1 (derniere valeur)."""
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from processing import lake

TABLES = ["dim_date", "dim_time", "dim_cafe", "dim_product", "dim_location", "dim_camera"]


def build(spark: SparkSession) -> None:
    cafes, products = lake.read(spark, "silver", "ref_cafes"), lake.read(spark, "silver", "ref_products")
    loc = F.concat_ws("-", F.lit("LOC"), F.upper(F.regexp_replace("city", "[^A-Za-z]", "")))
    # Une annee de marge apres la derniere donnee : les evenements en direct trouvent toujours leur date
    b = lake.read(spark, "gold", "fact_sales").select("business_date").unionByName(lake.read(spark, "gold", "fact_services").select("business_date")) \
        .agg(F.min("business_date").alias("a"), F.max("business_date").alias("b"))
    d = b.select(F.explode(F.expr("sequence(trunc(to_date(a), 'YEAR'), add_months(to_date(b), 12), interval 1 day)")).alias("full_date"))
    dim_date = d.select(F.date_format("full_date", "yyyyMMdd").cast("int").alias("date_key"), "full_date", F.year("full_date").alias("year"),
                        F.quarter("full_date").alias("quarter"), F.month("full_date").alias("month"), F.date_format("full_date", "yyyy-MM").alias("year_month"),
                        F.weekofyear("full_date").alias("iso_week"), F.extract(F.lit("YEAROFWEEK"), "full_date").cast("int").alias("iso_year"),
                        F.dayofmonth("full_date").alias("day"), (F.weekday("full_date") + 1).alias("day_of_week"), (F.weekday("full_date") >= 5).alias("is_weekend"))
    dim_time = spark.range(24).select(F.col("id").cast("int").alias("time_key"), F.col("id").cast("int").alias("hour"),
                                      F.expr("CASE WHEN id < 7 THEN 'Nuit' WHEN id < 12 THEN 'Matin' WHEN id < 15 THEN 'Midi' WHEN id < 19 THEN 'Apres-midi' ELSE 'Soir' END").alias("day_part"))
    frames = {"dim_date": dim_date, "dim_time": dim_time,
              "dim_cafe": cafes.select("cafe_id", "cafe_name", loc.alias("location_id"), "opening_hour", "closing_hour"),
              "dim_product": products, "dim_camera": cafes.select("camera_id", "cafe_id"),
              "dim_location": cafes.select(loc.alias("location_id"), "city", "region", "latitude", "longitude").dropDuplicates(["location_id"])}
    for name, df in frames.items():
        lake.overwrite(df.coalesce(1), "gold", name)
