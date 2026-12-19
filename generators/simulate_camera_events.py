"""Publie en temps reel des evenements de service simules dans Kafka (cafevision.camera.events)."""
from generators.live import cli

if __name__ == "__main__":
    cli(__doc__, camera=True, pos=False)
