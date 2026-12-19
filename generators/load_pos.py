"""Charge les referentiels et les derniers jours d'historique dans la base de caisse (idempotent).

Ces jours existent aussi dans les fichiers batch : ce recouvrement volontaire permet de verifier que
la reconciliation Lambda ne compte rien deux fois.
"""
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

from configs import pg_params, settings
from configs.logging_config import get_logger
from generators.generate_historical_data import RAW

log = get_logger("load_pos")


def load() -> dict:
    cafes, products = pd.read_csv(RAW / "cafes.csv"), pd.read_csv(RAW / "products.csv")
    days = sorted(RAW.glob("transactions/*"))[-settings()["generator"]["pos_history_days"]:]
    tx = pd.concat([pd.read_parquet(d / "part.parquet") for d in days])
    it = pd.concat([pd.read_parquet(RAW / "transaction_items" / d.name / "part.parquet") for d in days])
    # La base de caisse impose ses contraintes : les lignes volontairement invalides n'y entrent pas
    tx = tx[tx.cafe_id.isin(cafes.cafe_id) & tx.status.isin(["paid", "cancelled", "refunded"])].drop_duplicates("transaction_id")
    it = it[it.product_id.isin(products.product_id) & (it.unit_price >= 0) & it.transaction_id.isin(tx.transaction_id)].drop_duplicates("item_id")

    def put(cur, table, df, cols):
        execute_values(cur, f"INSERT INTO pos.{table} ({','.join(cols)}) VALUES %s ON CONFLICT DO NOTHING",
                       df[cols].astype(object).values.tolist(), page_size=1000)

    conn = psycopg2.connect(**pg_params("pos"))
    with conn, conn.cursor() as cur:
        put(cur, "cafes", cafes, ["cafe_id", "cafe_name", "city", "opening_hour", "closing_hour"])
        put(cur, "products", products, ["product_id", "product_name", "category", "unit_price"])
        put(cur, "transactions", tx, ["transaction_id", "cafe_id", "transaction_ts", "status", "total_amount", "refund_amount",
                                      "currency", "payment_method", "updated_at"])
        put(cur, "transaction_items", it, ["item_id", "transaction_id", "product_id", "quantity", "unit_price", "discount_amount",
                                           "line_amount", "is_offered", "updated_at"])
    conn.close()
    res = {"transactions": len(tx), "transaction_items": len(it), "days": [d.name for d in days]}
    log.info("Base de caisse : %s", res)
    return res


if __name__ == "__main__":
    print(load())
