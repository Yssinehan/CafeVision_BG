"""Execute les requetes metier (warehouse/sql/business_queries.sql) avec Spark SQL.

    python -m warehouse.run_queries [--only q09]
"""
import argparse
import re

from configs import ROOT

FILE = ROOT / "warehouse" / "sql" / "business_queries.sql"


def queries() -> dict[str, tuple[str, str]]:
    """nom -> (description, SQL)"""
    out = {}
    for block in re.split(r"^-- name: ", FILE.read_text(encoding="utf-8"), flags=re.M)[1:]:
        name, desc, sql = block.split("\n", 2)
        out[name.strip()] = (desc.lstrip("- ").strip(), sql.strip().rstrip(";"))
    return out


def main() -> None:
    from configs.spark_config import get_spark
    from warehouse.cubes.build import register_views
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--only", default="", help="prefixe du nom, par exemple q09")
    a = p.parse_args()
    spark = get_spark("requetes")
    register_views(spark)
    for name, (desc, sql) in queries().items():
        if name.startswith(a.only):
            print(f"\n=== {name} : {desc}")
            spark.sql(sql).show(12, truncate=50)


if __name__ == "__main__":
    main()
