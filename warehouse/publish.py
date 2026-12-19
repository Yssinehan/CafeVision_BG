"""Publication Gold -> PostgreSQL (base cafevision_analytics), seule source du dashboard.

Chaque table est ecrite dans une table de travail puis basculee dans une transaction : les lecteurs ne voient jamais
un etat partiel, et publier deux fois donne le meme contenu.
"""
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from configs import pg_params
from configs.logging_config import get_logger
from processing import lake
from processing.gold.build import DAILY_TABLES, GLOBAL_TABLES
from processing.metrics import pg
from warehouse.cubes.build import TABLES as CUBES
from warehouse.dimensions.build import TABLES as DIMS
from warehouse.facts.build import TABLES as FACTS

log = get_logger("publish")
DATED = [*DAILY_TABLES, "fact_sales", "fact_services", "fact_reconciliation", "fact_anomalies"]


def schema_of(table: str) -> str:
    return "cube" if table in CUBES else "dw" if table in (*DIMS, *FACTS) else "gold"


def publish_table(df: DataFrame, table: str, dates: list[str] | None = None) -> None:
    p, schema = pg_params("analytics"), schema_of(table)
    staging = f"_stg_{table}"
    with pg() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {schema}.{staging}")
    if dates is not None:
        df = df.where(F.col("business_date").isin(dates))
    (df.coalesce(1).write.mode("append").format("jdbc")
     .options(url=f"jdbc:postgresql://{p['host']}:{p['port']}/{p['dbname']}", dbtable=f"{schema}.{staging}", user=p["user"],
              password=p["password"], driver="org.postgresql.Driver", batchsize="5000", reWriteBatchedInserts="true").save())
    with pg() as cur:
        # Spark ecrit en UTC sans fuseau : le type timestamptz rend l'instant explicite
        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name=%s AND data_type='timestamp without time zone'", (schema, staging))
        if ts := [c for c, in cur.fetchall()]:
            cur.execute(f"ALTER TABLE {schema}.{staging} " + ", ".join(f"ALTER {c} TYPE timestamptz USING {c} AT TIME ZONE 'UTC'" for c in ts))
        cur.execute("SELECT table_name, array_agg(column_name || ':' || data_type ORDER BY column_name) FROM information_schema.columns "
                    "WHERE table_schema=%s AND table_name IN (%s,%s) GROUP BY 1", (schema, table, staging))
        shapes = dict(cur.fetchall())
        if table in shapes and shapes[table] == shapes[staging]:
            cols = ",".join(c.split(":")[0] for c in shapes[table])
            if dates is None:
                cur.execute(f"DELETE FROM {schema}.{table}")
            else:
                cur.execute(f"DELETE FROM {schema}.{table} WHERE business_date = ANY(%s)", (dates,))
            cur.execute(f"INSERT INTO {schema}.{table} ({cols}) SELECT {cols} FROM {schema}.{staging}")
            cur.execute(f"DROP TABLE {schema}.{staging}")
        else:  # premiere publication ou evolution de schema
            cur.execute(f"DROP TABLE IF EXISTS {schema}.{table}")
            cur.execute(f"ALTER TABLE {schema}.{staging} RENAME TO {table}")
            if "business_date:text" in shapes[staging]:
                cur.execute(f"CREATE INDEX ON {schema}.{table} (business_date)")


def publish(spark: SparkSession, dates: list[str] | None = None) -> list[str]:
    """Publication complete, ou limitee aux journees `dates` (streaming)."""
    tables = [*DATED, *GLOBAL_TABLES] if dates is not None else [*DIMS, *FACTS, *DAILY_TABLES, *GLOBAL_TABLES, *CUBES, "gold_predictions", "gold_demand_features"]
    done = [t for t in tables if lake.exists(spark, "gold", t)]
    if missing := set(tables) - set(done):
        log.warning("Tables Gold absentes, publication ignoree : %s", sorted(missing))
    lake.parallel([lambda t=t: publish_table(lake.read(spark, "gold", t), t, dates if t in DATED else None) for t in done])
    log.info("PostgreSQL Analytics : %s tables publiees (%s)", len(done), "complet" if dates is None else dates)
    return done
