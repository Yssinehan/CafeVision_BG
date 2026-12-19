"""Simulation temps reel coherente entre la camera et la caisse.

Le temps est decoupe en creneaux de 10 s. Les commandes d'un creneau ne dependent que de (graine, cafe, creneau) :
les scripts camera et caisse, meme lances separement, simulent donc les memes commandes avec les memes identifiants.
"""
import time
import uuid
from datetime import datetime, timezone

import numpy as np

from configs import pg_params, settings
from configs.logging_config import get_logger
from generators import reference as ref

log = get_logger("live")
SLOT = 10


def utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class LiveSimulator:
    def __init__(self, camera: bool = True, pos: bool = True):
        self.seed = settings()["generator"]["seed"]
        self.producer = self.conn = None
        if camera:
            from ingestion.kafka_producer import EventProducer
            self.producer = EventProducer()
        if pos:
            import psycopg2
            self.conn = psycopg2.connect(**pg_params("pos"))

    # --- generation -----------------------------------------------------------
    def orders(self, cafe_id: str, slot: int, rate_per_min: float) -> list[dict]:
        rng = np.random.default_rng([self.seed, int(cafe_id.split("_")[1]), slot])
        out = []
        for k in range(rng.poisson(rate_per_min * SLOT / 60)):
            lines: dict[int, int] = {}
            for _ in range(int(rng.choice([1, 2, 3], p=[0.6, 0.3, 0.1]))):
                i = int(rng.integers(len(ref.PRODUCTS)))
                lines[i] = lines.get(i, 0) + 1
            u = rng.random()
            out.append({"id": f"{cafe_id[5:]}_{slot}_{k}", "cafe_id": cafe_id, "ts": slot * SLOT + float(rng.uniform(0, SLOT)),
                        "lines": lines, "unbilled": u < 0.04, "cancelled": 0.04 <= u < 0.06,
                        "conf": rng.uniform(0.75, 0.98, 8).round(3).tolist()})
        return out

    @staticmethod
    def event(order: dict, n: int, object_type: str) -> dict:
        num = order["cafe_id"][5:]
        return {"event_id": f"EVT_LIVE_{order['id']}_{n}", "cafe_id": order["cafe_id"], "camera_id": f"CAM_{num}",
                "session_id": f"SESSION_LIVE_{num}_{int(order['ts'] // 3600)}", "timestamp": utc(order["ts"]),
                "object_type": object_type, "track_id": int(order["ts"]) % 3600 * 10 + n, "confidence": order["conf"][n % 8],
                "direction": "service", "countable": True, "event_type": "drink_served", "source": "simulation"}

    # --- emission ---------------------------------------------------------------
    def send_camera(self, order: dict) -> int:
        n = 0
        for i, qty in order["lines"].items():
            for _ in range(qty):
                self.producer.publish(self.event(order, n, ref.PRODUCTS[i][4]))
                n += 1
        return n

    def send_pos(self, order: dict) -> str | None:
        if order["unbilled"]:
            return None
        tx_id = f"TX_LIVE_{order['id']}"
        lines = [(f"IT_LIVE_{order['id']}_{i}", tx_id, ref.PRODUCTS[i][0], q, ref.PRODUCTS[i][3], q * ref.PRODUCTS[i][3])
                 for i, q in order["lines"].items()]
        with self.conn, self.conn.cursor() as cur:
            cur.execute("INSERT INTO pos.transactions (transaction_id,cafe_id,transaction_ts,status,total_amount,payment_method) "
                        "VALUES (%s,%s,%s,'paid',%s,'cash') ON CONFLICT DO NOTHING RETURNING 1",
                        (tx_id, order["cafe_id"], utc(order["ts"]), sum(x[5] for x in lines)))
            if cur.fetchone():
                cur.executemany("INSERT INTO pos.transaction_items (item_id,transaction_id,product_id,quantity,unit_price,line_amount) "
                                "VALUES (%s,%s,%s,%s,%s,%s)", lines)
        if order["cancelled"]:
            self.cancel(tx_id)
        return tx_id

    def cancel(self, tx_id: str) -> int:
        with self.conn, self.conn.cursor() as cur:
            cur.execute("UPDATE pos.transactions SET status='cancelled' WHERE transaction_id=%s", (tx_id,))
            return cur.rowcount

    def run(self, cafes: list[str], rate: float, duration: float | None) -> dict:
        stats = {"orders": 0, "events": 0, "transactions": 0}
        start, slot = time.time(), int(time.time() // SLOT)
        while duration is None or time.time() - start < duration:
            for cafe in cafes:
                for order in self.orders(cafe, slot, rate):
                    stats["orders"] += 1
                    if self.producer:
                        stats["events"] += self.send_camera(order)
                    if self.conn and self.send_pos(order):
                        stats["transactions"] += 1
            if self.producer:
                self.producer.flush()
            log.info("Creneau %s : %s", slot, stats)
            slot += 1
            time.sleep(max(0.0, slot * SLOT - time.time()))
        return stats

    def inject_gap(self, cafe_id: str, served: int, billed: int, product: int = 3) -> dict:
        """Scenario controle : `served` boissons observees, `billed` facturees, identifiants uniques."""
        tag, now = f"{cafe_id[5:]}_GAP{uuid.uuid4().hex[:8]}", time.time()
        order = {"id": tag, "cafe_id": cafe_id, "ts": now, "lines": {product: served}, "conf": [0.9] * 8,
                 "unbilled": False, "cancelled": False}
        self.send_camera(order)
        self.producer.flush()
        tx = self.send_pos({**order, "lines": {product: billed}}) if billed else None
        return {"cafe_id": cafe_id, "served": served, "billed": billed, "transaction_id": tx, "timestamp": utc(now)}


def cli(description: str, camera: bool, pos: bool) -> None:
    import argparse
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--cafes", default="CAFE_001,CAFE_002,CAFE_003")
    p.add_argument("--rate", type=float, default=6, help="commandes par minute et par cafe")
    p.add_argument("--duration", type=float, help="duree en secondes (illimite par defaut)")
    p.add_argument("--both", action="store_true", help="emet camera et caisse depuis ce processus")
    a = p.parse_args()
    try:
        print(LiveSimulator(camera or a.both, pos or a.both).run(a.cafes.split(","), a.rate, a.duration))
    except KeyboardInterrupt:
        print("Simulation arretee")
