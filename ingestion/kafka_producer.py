"""Producteur Kafka des evenements camera.

Rejeu d'un fichier JSONL : python -m ingestion.kafka_producer --file evenements.jsonl
Rejeu du dernier jour d'historique (recouvrement batch/streaming) : python -m ingestion.kafka_producer --replay-last-day
"""
import argparse
import json
from datetime import datetime, timezone

from confluent_kafka import Producer

from configs.kafka_config import TOPICS, producer_config
from configs.logging_config import get_logger
from ingestion.schema import schema_errors

log = get_logger("producer")


class EventProducer:
    def __init__(self):
        self.producer = Producer(producer_config())
        self.sent = self.failed = self.rejected = 0

    def _delivered(self, err, msg):
        if err:
            self.failed += 1
            log.error("Echec de livraison : %s", err)
        else:
            self.sent += 1

    def publish(self, event: dict) -> bool:
        """Publie un evenement conforme ; sinon l'envoie dans la dead-letter queue avec le motif."""
        errors = schema_errors(event)
        if errors:
            self.rejected += 1
            self._send(TOPICS["dead_letter"], event.get("event_id"), {
                "origin": "producer", "errors": errors, "payload": event, "rejected_at": datetime.now(timezone.utc).isoformat()})
            return False
        self._send(TOPICS["camera"], event["cafe_id"], event)  # cle = cafe : ordre garanti par etablissement
        return True

    def _send(self, topic, key, value):
        data = json.dumps(value, ensure_ascii=False).encode()
        while True:
            try:
                self.producer.produce(topic, data, key=key, on_delivery=self._delivered)
                break
            except BufferError:  # file locale pleine : on laisse partir des messages puis on reessaie
                self.producer.poll(0.5)
        self.producer.poll(0)

    def flush(self, timeout: float = 30) -> None:
        if self.producer.flush(timeout):
            raise RuntimeError("Des messages n'ont pas ete acquittes par Kafka")


def replay_last_day() -> list[dict]:
    import pandas as pd

    from generators.generate_historical_data import RAW
    df = pd.read_parquet(sorted(RAW.glob("camera_events/*"))[-1] / "part.parquet")
    return json.loads(df.to_json(orient="records"))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--file")
    g.add_argument("--replay-last-day", action="store_true")
    a = p.parse_args()
    if a.file:
        with open(a.file, encoding="utf-8") as f:
            events = [json.loads(line) for line in f if line.strip()]
    else:
        events = replay_last_day()
    prod = EventProducer()
    for e in events:
        prod.publish(e)
    prod.flush()
    print({"sent": prod.sent, "rejected": prod.rejected, "failed": prod.failed})


if __name__ == "__main__":
    main()
