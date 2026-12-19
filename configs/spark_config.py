"""Session Spark locale configuree pour Delta Lake, Kafka et PostgreSQL."""
import os

from pyspark.sql import SparkSession


def get_spark(app: str = "cafevision") -> SparkSession:
    memory = os.environ.get("SPARK_DRIVER_MEMORY", "1536m")
    low_latency = os.environ.get("SPARK_LOW_LATENCY", "0") == "1"
    # C1 seul : la JVM chauffe plus vite, ce qui domine sur de petits lots
    java = "-XX:+UseSerialGC -XX:TieredStopAtLevel=1" if low_latency else "-XX:+UseParallelGC"
    # Doit etre defini avant le lancement de la JVM
    os.environ.setdefault("PYSPARK_SUBMIT_ARGS", f'--driver-memory {memory} --driver-java-options "{java}" pyspark-shell')
    builder = (
        SparkSession.builder.appName(app)
        .master(os.environ.get("SPARK_MASTER", "local[2]"))
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", os.environ.get("SPARK_SHUFFLE_PARTITIONS", "4"))
        .config("spark.databricks.delta.snapshotPartitions", "2")
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.sql.warehouse.dir", "/tmp/spark-warehouse")
        .config("spark.ui.enabled", os.environ.get("SPARK_UI", "false"))
        .config("spark.ui.showConsoleProgress", "false")
    )
    if low_latency:
        # Micro-lots : planifier et compiler coute plus cher que calculer. On supprime la generation de code,
        # l'optimisation adaptative et les statistiques de fichiers.
        for key, value in {"spark.sql.codegen.wholeStage": "false", "spark.sql.codegen.factoryMode": "NO_CODEGEN", "spark.sql.adaptive.enabled": "false",
                           "spark.sql.shuffle.partitions": "1", "spark.databricks.delta.snapshotPartitions": "1",
                           "spark.databricks.delta.stats.collect": "false", "spark.default.parallelism": "2"}.items():
            builder = builder.config(key, value)
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark
