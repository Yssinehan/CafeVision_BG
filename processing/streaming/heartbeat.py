"""Healthcheck Docker : la boucle de streaming a-t-elle donne signe de vie depuis moins d'une minute ?"""
import sys
import time
from pathlib import Path

HEARTBEAT = Path("/tmp/cafevision_stream_heartbeat")
sys.exit(0 if HEARTBEAT.exists() and time.time() - HEARTBEAT.stat().st_mtime < 60 else 1)
