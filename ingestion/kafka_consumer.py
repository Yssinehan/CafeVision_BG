"""Consommateur de diagnostic : lit des messages sans modifier les offsets de Spark.

    python -m ingestion.kafka_consumer --topic cafevision.pos.transactions --max 5
"""
import argparse
import json
import time
import uuid
from collections.abc import Callable

from confluent_kafka import Consumer

from configs.kafka_config import consumer_config


def consume(topic: str, max_messages: int = 10, timeout: float = 30, match: Callable[[dict], bool] | None = None,
            offset: str = "earliest") -> list[dict]:
    """Lit jusqu'a `max_messages` messages JSON satisfaisant `match`, dans la limite de `timeout` secondes."""
    consumer = Consumer(consumer_config(f"cafevision-inspect-{uuid.uuid4().hex[:8]}", offset))
    consumer.subscribe([topic])
    out, deadline = [], time.time() + timeout
    try:
        while len(out) < max_messages and time.time() < deadline:
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                raise RuntimeError(msg.error())
            if msg.value() is None:  # tombstone emis apres un DELETE
                continue
            value = json.loads(msg.value())
            if match is None or match(value):
                out.append({"topic": msg.topic(), "partition": msg.partition(), "offset": msg.offset(), "value": value})
    finally:
        consumer.close()
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--topic", required=True)
    p.add_argument("--max", type=int, default=5)
    p.add_argument("--timeout", type=float, default=20)
    p.add_argument("--latest", action="store_true")
    a = p.parse_args()
    for m in consume(a.topic, a.max, a.timeout, offset="latest" if a.latest else "earliest"):
        print(json.dumps(m, ensure_ascii=False, indent=2))
