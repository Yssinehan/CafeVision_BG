"""Catalogue de metadonnees : descriptions (catalog.yaml) + schemas reels des tables Delta.

Produit governance/data_dictionary.md et alimente catalog.data_dictionary dans PostgreSQL.
    python -m governance.catalog
"""
import yaml
from pyspark.sql import SparkSession

from configs import ROOT
from configs.logging_config import get_logger
from processing import lake

log = get_logger("catalog")


def entries(spark: SparkSession) -> list[dict]:
    meta = yaml.safe_load((ROOT / "governance" / "catalog.yaml").read_text(encoding="utf-8"))
    rows = []
    for full, (desc, source, key, constraints, sensitivity, quality) in meta["tables"].items():
        layer, table = full.split(".", 1)
        if not lake.exists(spark, layer, table):
            continue
        for f in lake.read(spark, layer, table).schema.fields:
            rows.append({"layer": layer, "table_name": table, "description": desc, "source": source, "primary_key": key, "constraints": constraints,
                         "refresh": meta["defaults"]["refresh"][layer], "sensitivity": sensitivity, "quality_rules": quality,
                         "retention": meta["defaults"]["retention"][layer], "column_name": f.name, "data_type": f.dataType.simpleString(),
                         "column_description": meta["columns"].get(f.name)})
    return rows


def write_markdown(rows: list[dict]) -> None:
    out, seen = ["# Dictionnaire de données", "", "Généré par `python -m governance.catalog` à partir des schémas réels des tables Delta.", ""], None
    for r in rows:
        if (r["layer"], r["table_name"]) != seen:
            seen = (r["layer"], r["table_name"])
            out += ["", f"## {r['layer']}.{r['table_name']}", "", r["description"] + ".", "", f"- **Source** : {r['source']}", f"- **Clé** : {r['primary_key']}",
                    f"- **Contraintes** : {r['constraints']}", f"- **Mise à jour** : {r['refresh']}", f"- **Sensibilité** : {r['sensitivity']}",
                    f"- **Règles de qualité** : {r['quality_rules']}", f"- **Conservation proposée** : {r['retention']}", "", "| Colonne | Type | Description |", "|---|---|---|"]
        out.append(f"| {r['column_name']} | {r['data_type']} | {r['column_description'] or ''} |")
    (ROOT / "governance" / "data_dictionary.md").write_text("\n".join(out) + "\n", encoding="utf-8")


def publish_catalog(spark: SparkSession) -> int:
    from processing.metrics import pg, upsert
    rows = entries(spark)
    with pg() as cur:
        cur.execute("DELETE FROM catalog.data_dictionary")
    upsert("catalog.data_dictionary", rows, ["layer", "table_name", "column_name"])
    write_markdown(rows)
    log.info("Catalogue : %s colonnes decrites", len(rows))
    return len(rows)


if __name__ == "__main__":
    from configs.spark_config import get_spark
    print(publish_catalog(get_spark("catalog")))
