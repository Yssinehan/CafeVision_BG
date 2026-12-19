"""Acces au lakehouse Delta : chemins, ecritures idempotentes et verrou inter-processus."""
import shutil
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

from delta.tables import DeltaTable
from pyspark.sql import DataFrame, SparkSession

from configs import lake_root
from configs.logging_config import get_logger

log = get_logger("lake")
LAYERS = ("bronze", "silver", "gold", "quarantine", "checkpoints")


def path(layer: str, table: str) -> str:
    return f"{lake_root()}/{layer}/{table}"


def exists(spark: SparkSession, layer: str, table: str) -> bool:
    return DeltaTable.isDeltaTable(spark, path(layer, table))


def read(spark: SparkSession, layer: str, table: str) -> DataFrame:
    return spark.read.format("delta").load(path(layer, table))


def append(df: DataFrame, layer: str, table: str, txn: tuple[str, int] | None = None, partition: str | None = None) -> None:
    """Ajout ; avec `txn`=(application, version) Delta ignore la reecriture d'un micro-batch deja valide."""
    w = df.write.format("delta").mode("append")
    if txn:
        w = w.option("txnAppId", txn[0]).option("txnVersion", txn[1])
    if partition:
        w = w.partitionBy(partition)
    w.save(path(layer, table))


def overwrite(df: DataFrame, layer: str, table: str, dates: list[str] | None = None, partition: str | None = None) -> None:
    """Remplace la table, ou seulement les journees `dates` : relancer le traitement donne le meme etat."""
    spark = df.sparkSession
    w = df.write.format("delta").mode("overwrite")
    if partition:
        w = w.partitionBy(partition)
    if dates is not None and exists(spark, layer, table):
        if not dates:
            return
        quoted = ",".join(f"'{d}'" for d in dates)
        w = w.option("replaceWhere", f"{partition} IN ({quoted})")
    else:
        w = w.option("overwriteSchema", "true")
    w.save(path(layer, table))


def merge_latest(df: DataFrame, layer: str, table: str, keys: list[str], order: list[str], partition: str | None = None) -> None:
    """Upsert : une ligne existante n'est remplacee que par une version strictement plus recente."""
    spark = df.sparkSession
    if not exists(spark, layer, table):
        w = df.limit(0).write.format("delta")
        (w.partitionBy(partition) if partition else w).save(path(layer, table))
    newer, equal = [], []
    for c in order:  # comparaison lexicographique (version, lsn)
        newer.append("(" + " AND ".join([*equal, f"s.{c} > t.{c}"]) + ")")
        equal.append(f"s.{c} = t.{c}")
    (DeltaTable.forPath(spark, path(layer, table)).alias("t")
     .merge(df.alias("s"), " AND ".join(f"t.{k} = s.{k}" for k in keys))
     .whenMatchedUpdateAll(condition=" OR ".join(newer))
     .whenNotMatchedInsertAll().execute())


def parallel(tasks: list, workers: int = 4) -> list:
    """Execute des ecritures de tables distinctes en parallele : la planification Spark, cote driver, domine sur de petits volumes."""
    with ThreadPoolExecutor(workers) as pool:
        return [f.result() for f in [pool.submit(t) for t in tasks]]


@contextmanager
def lake_lock():
    """Serialise les ecritures batch et streaming (conteneurs distincts, meme volume Docker).

    Sur un systeme de fichiers local, Delta ne garantit pas l'atomicite des commits entre plusieurs JVM.
    """
    root = Path(lake_root())
    root.mkdir(parents=True, exist_ok=True)
    with open(root / ".writer.lock", "w") as f:
        try:
            import fcntl
        except ImportError:  # Windows natif : un seul processus attendu
            yield
            return
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def reset() -> None:
    """Vide uniquement les couches du lakehouse de ce projet."""
    root = Path(lake_root())
    for layer in LAYERS:
        for child in (root / layer).glob("*"):
            if child.is_dir():
                shutil.rmtree(child)
    log.warning("Lakehouse %s reinitialise", root)


def volume(spark: SparkSession) -> list[dict]:
    """Volumetrie reelle de chaque table Delta (lignes comptees, taille des fichiers actifs)."""
    def measure(layer: str, name: str) -> dict:
        det = DeltaTable.forPath(spark, path(layer, name)).detail().select("sizeInBytes", "numFiles", "lastModified").first()
        return {"layer": layer, "table_name": name, "row_count": read(spark, layer, name).count(),
                "size_bytes": det.sizeInBytes, "n_files": det.numFiles, "last_update": det.lastModified}

    found = [(layer, d.name) for layer in ("bronze", "silver", "gold", "quarantine") for d in sorted((Path(lake_root()) / layer).glob("*")) if (d / "_delta_log").is_dir()]
    return parallel([lambda t=t: measure(*t) for t in found], 6)
