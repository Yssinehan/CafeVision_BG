"""Enregistre (ou met a jour) le connecteur Debezium puis attend qu'il soit RUNNING."""
import json
import sys
import time
from pathlib import Path

import requests

from configs import env
from configs.logging_config import get_logger

log = get_logger("debezium")
NAME = "cafevision-pos-connector"


def config() -> dict:
    cfg = json.loads((Path(__file__).parent / "connector.json").read_text(encoding="utf-8"))
    cfg["database.hostname"] = env("PG_HOST", "postgres")
    cfg["database.password"] = env("DEBEZIUM_PASSWORD")
    return cfg


def status(url: str) -> dict:
    r = requests.get(f"{url}/connectors/{NAME}/status", timeout=10)
    return r.json() if r.ok else {}


def register(timeout: float = 120) -> dict:
    url = env("CONNECT_URL", "http://localhost:8083")
    r = requests.put(f"{url}/connectors/{NAME}/config", json=config(), timeout=60)  # PUT : idempotent
    if not r.ok:
        raise SystemExit(f"Enregistrement refuse ({r.status_code}) : {r.text}")
    deadline, st = time.time() + timeout, {}
    while time.time() < deadline:
        st = status(url)
        states = [st.get("connector", {}).get("state")] + [t["state"] for t in st.get("tasks", [])]
        if len(states) > 1 and set(states) == {"RUNNING"}:
            log.info("Connecteur %s RUNNING", NAME)
            return st
        if "FAILED" in states:  # reprise automatique d'une tache en echec
            requests.post(f"{url}/connectors/{NAME}/restart?includeTasks=true&onlyFailed=true", timeout=30)
        time.sleep(2)
    raise SystemExit(f"Connecteur non operationnel : {json.dumps(st)}")


if __name__ == "__main__":
    json.dump(register(), sys.stdout, indent=2)
