"""Transaction PostgreSQL -> Debezium -> Kafka -> Bronze -> Silver -> Gold -> PostgreSQL Analytics.

Si le service `streaming` tourne, il traite la vente ; sinon un flux borne est lance ici.
"""
import subprocess
import sys

import pytest

from tests.integration.conftest import cursor, wait_for

SQL = """SELECT coalesce(sum(billed_drinks),0), coalesce(sum(revenue),0) FROM gold.gold_hourly_sales WHERE cafe_id='CAFE_003'"""


def totals():
    with cursor("dashboard") as cur:
        cur.execute(SQL)
        return cur.fetchone()


def fact(tx):
    with cursor("dashboard") as cur:
        cur.execute("SELECT status, sum(billed_quantity), sum(net_amount), min(lambda_origin) FROM dw.fact_sales WHERE transaction_id=%s GROUP BY 1", (tx,))
        return cur.fetchone()


def stream():
    out = subprocess.run([sys.executable, "-m", "processing.streaming.stream_job", "--mode", "available"], capture_output=True, text=True, timeout=800,
                         env={**__import__("os").environ, "SPARK_LOW_LATENCY": "1", "SPARK_DRIVER_MEMORY": "1g"})
    assert out.returncode == 0, out.stderr[-3000:]


@pytest.mark.timeout(1800)
def test_sale_reaches_gold_then_is_corrected(sale):
    before = None
    stream()
    f = wait_for(lambda: fact(sale), 300, "la vente n'est pas arrivee dans dw.fact_sales")
    assert (f[0], int(f[1]), float(f[2]), f[3]) == ("paid", 3, 45.0, "stream")
    before = totals()

    with cursor("pos") as cur:
        cur.execute("UPDATE pos.transactions SET status='cancelled' WHERE transaction_id=%s", (sale,))
    stream()
    wait_for(lambda: (fact(sale) or [None])[0] == "cancelled", 300, "l'annulation n'est pas propagee")
    after = totals()
    assert (before[0] - after[0], float(before[1] - after[1])) == (3, 45.0)
