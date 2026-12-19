"""Parametres des clients Kafka."""
from configs import env, settings

TOPICS = settings()["kafka"]["topics"]


def bootstrap() -> str:
    return env("KAFKA_BOOTSTRAP", "localhost:9092")


def producer_config() -> dict:
    # Producteur idempotent : pas de doublon cree par les reprises reseau
    return {"bootstrap.servers": bootstrap(), "enable.idempotence": True, "acks": "all",
            "compression.type": "gzip", "linger.ms": 20, "client.id": "cafevision-producer"}


def consumer_config(group: str, offset: str = "earliest") -> dict:
    return {"bootstrap.servers": bootstrap(), "group.id": group,
            "auto.offset.reset": offset, "enable.auto.commit": False}
