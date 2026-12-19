"""Cube analytique Spark SQL : GROUPING SETS, CUBE et ROLLUP sur fact_sales.

cube_sales croise six niveaux de temps, trois de geographie et trois de produit (54 regroupements).
Les colonnes time_level / geo_level / product_level designent le niveau de chaque ligne : les operations OLAP se
reduisent alors a un filtre (slice, dice) ou a un changement de niveau (drill-down, roll-up).
"""
from pyspark.sql import SparkSession

from processing import lake

TIME = {"total": [], "annee": ["year"], "mois": ["year", "month"], "semaine": ["iso_year", "iso_week"], "jour": ["full_date"], "heure": ["hour"]}
GEO = {"total": [], "ville": ["city"], "cafe": ["city", "cafe_id", "cafe_name"]}
PRODUCT = {"total": [], "categorie": ["category"], "produit": ["category", "product_id", "product_name"]}
TABLES = ["cube_sales", "cube_city_category_month", "rollup_time"]

ENRICHED = """CREATE OR REPLACE TEMP VIEW sales_enriched AS
SELECT s.transaction_id, s.billed_quantity, s.net_amount, s.is_valid, d.year, d.month, d.year_month, d.iso_year, d.iso_week, d.full_date, t.hour,
       l.city, c.cafe_id, c.cafe_name, p.category, p.product_id, p.product_name
FROM fact_sales s
JOIN dim_date d USING (date_key) JOIN dim_time t USING (time_key) JOIN dim_cafe c USING (cafe_id)
JOIN dim_location l USING (location_id) JOIN dim_product p USING (product_id)"""

MEASURES = """SUM(billed_quantity) AS billed_drinks, CAST(SUM(net_amount) AS DECIMAL(16,2)) AS revenue,
       COUNT(DISTINCT CASE WHEN is_valid AND net_amount > 0 THEN transaction_id END) AS tickets"""


def register_views(spark: SparkSession) -> None:
    """Expose toutes les tables Gold sous leur nom, pour Spark SQL."""
    from pathlib import Path

    from configs import lake_root
    for d in Path(lake_root(), "gold").glob("*"):
        if (d / "_delta_log").is_dir():
            lake.read(spark, "gold", d.name).createOrReplaceTempView(d.name)
    spark.sql(ENRICHED)


def cube_sql() -> str:
    cols = list(dict.fromkeys(c for dim in (TIME, GEO, PRODUCT) for lv in dim.values() for c in lv))

    def level(dim: dict) -> str:
        # GROUPING(col) = 0 si la colonne participe au regroupement ; on teste du niveau le plus fin au plus large
        others = [(n, c) for n, c in dim.items() if c]
        return "CASE " + " ".join(f"WHEN GROUPING({c[-1]}) = 0 THEN '{n}'" for n, c in sorted(others, key=lambda x: -len(x[1]))) + " ELSE 'total' END"

    sets = ",\n  ".join("(" + ", ".join(t + g + p) + ")" for t in TIME.values() for g in GEO.values() for p in PRODUCT.values())
    return (f"SELECT {level(TIME)} AS time_level, {level(GEO)} AS geo_level, {level(PRODUCT)} AS product_level,\n       {', '.join(cols)},\n       {MEASURES}\n"
            f"FROM sales_enriched\nGROUP BY GROUPING SETS (\n  {sets})")


def build(spark: SparkSession) -> None:
    register_views(spark)
    lake.overwrite(spark.sql(cube_sql()).coalesce(2), "gold", "cube_sales")
    lake.overwrite(spark.sql(f"SELECT city, category, year_month, GROUPING_ID(city, category, year_month) AS grouping_level, {MEASURES} "
                             "FROM sales_enriched GROUP BY CUBE (city, category, year_month)").coalesce(1), "gold", "cube_city_category_month")
    lake.overwrite(spark.sql(f"SELECT year, month, full_date, hour, GROUPING_ID(year, month, full_date, hour) AS grouping_level, {MEASURES} "
                             "FROM sales_enriched GROUP BY ROLLUP (year, month, full_date, hour)").coalesce(1), "gold", "rollup_time")
