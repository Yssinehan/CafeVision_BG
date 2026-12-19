"""Tests sur la plateforme demarree. Lancement : .\\scripts\\run_tests.ps1 -Suite integration"""
import contextlib
import time
import uuid

import psycopg2
import pytest

from tests.conftest import in_compose


def pytest_collection_modifyitems(items):
    for item in items:
        if "integration" in str(item.fspath):
            item.add_marker(pytest.mark.integration)
            if not in_compose():
                item.add_marker(pytest.mark.skip(reason="services Docker absents"))


@contextlib.contextmanager
def cursor(role: str):
    from configs import pg_params
    conn = psycopg2.connect(**pg_params(role), connect_timeout=5)
    try:
        with conn, conn.cursor() as cur:
            yield cur
    finally:
        conn.close()


def wait_for(check, timeout: float, what: str, pause: float = 3):
    """Attend une valeur vraie ; l'echec indique ce qui manquait."""
    end = time.time() + timeout
    while time.time() < end:
        if value := check():
            return value
        time.sleep(pause)
    raise AssertionError(f"Delai de {timeout:.0f} s depasse : {what}")


@pytest.fixture
def sale():
    """Insere une vraie vente dans la base de caisse puis la supprime a la fin du test."""
    tx = f"TX_TEST_{uuid.uuid4().hex[:10]}"
    with cursor("pos") as cur:
        cur.execute("INSERT INTO pos.transactions (transaction_id,cafe_id,transaction_ts,status,total_amount,payment_method) VALUES (%s,'CAFE_003',now(),'paid',45,'cash')", (tx,))
        cur.execute("INSERT INTO pos.transaction_items (item_id,transaction_id,product_id,quantity,unit_price,line_amount) VALUES (%s,%s,'P001',3,15,45)", (tx.replace("TX", "IT"), tx))
    yield tx
    with cursor("pos") as cur:
        cur.execute("DELETE FROM pos.transactions WHERE transaction_id=%s", (tx,))
