"""Insere en temps reel des transactions simulees dans PostgreSQL ; Debezium les transmet a Kafka."""
from generators.live import cli

if __name__ == "__main__":
    cli(__doc__, camera=False, pos=True)
