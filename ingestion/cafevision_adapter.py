"""Adaptateur entre les exports de CafeVision (YOLO26n + ByteTrack) et le schema evenementiel.

CafeVision ecrit une ligne de events.csv par franchissement valide de la ligne virtuelle, jamais par image :
    event_id,track_id,timestamp_s,beverage_type,object_type,confidence[,direction],source,model_name

Mode 1, import d'un CSV :
    python -m ingestion.cafevision_adapter --csv events.csv --cafe CAFE_001 --camera CAM_001 --start 2026-12-18T09:00:00+00:00 --publish
Mode 2, evenements reels au fil de l'eau (le CSV est suivi pendant que CafeVision l'alimente) :
    ... --follow --publish
CafeVision peut aussi publier directement avec ingestion.kafka_producer.EventProducer.
"""
import argparse
import csv
import json
import time
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

from configs import settings
from ingestion.schema import stable_event_id

COLUMNS = {"track_id", "timestamp_s", "object_type", "confidence"}


def to_event(row: dict, cafe_id: str, camera_id: str, session_id: str, start: datetime) -> dict:
    """Convertit une ligne de CafeVision. `timestamp_s` est relatif au debut de la video."""
    if start.tzinfo is None:
        raise ValueError("L'heure de debut doit comporter un fuseau horaire")
    ts = (start + timedelta(seconds=float(row["timestamp_s"]))).astimezone(timezone.utc)
    stamp = ts.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    direction = settings()["adapter"]["direction_map"].get((row.get("direction") or "").strip(), "unknown")
    served = direction == "service"
    track = int(float(row["track_id"]))
    event = {"event_id": stable_event_id(cafe_id, camera_id, session_id, track, stamp), "cafe_id": cafe_id, "camera_id": camera_id,
             "session_id": session_id, "timestamp": stamp, "object_type": row["object_type"].strip().lower(), "track_id": track,
             "confidence": float(row["confidence"]), "direction": direction, "countable": served,
             "event_type": "drink_served" if served else "object_crossing", "source": "cafevision",
             "source_event_id": row.get("event_id"), "model_name": row.get("model_name")}
    # beverage_type est transmis comme simple indication : jamais converti en produit de caisse
    hint = (row.get("beverage_type") or "").strip().lower()
    if hint and hint != "indetermine":
        event["beverage_hint"] = hint
    return event


def read_rows(path: Path, follow: bool = False, idle_timeout: float | None = None) -> Iterator[dict]:
    """Lit les lignes ; en mode suivi, attend les nouvelles lignes completes ajoutees au fichier."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        header = next(csv.reader([f.readline()]), [])
        if missing := COLUMNS - set(header):
            raise ValueError(f"Export CafeVision non reconnu, colonnes absentes : {sorted(missing)}")
        buffer, idle = "", time.time()
        while True:
            chunk = f.readline()
            if chunk:
                buffer += chunk
                if buffer.endswith("\n") or not follow:
                    if buffer.strip():
                        yield dict(zip(header, next(csv.reader([buffer]))))
                    buffer, idle = "", time.time()
            elif not follow or (idle_timeout is not None and time.time() - idle > idle_timeout):
                return
            else:
                time.sleep(0.5)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--csv", type=Path, required=True)
    p.add_argument("--cafe", required=True)
    p.add_argument("--camera", required=True)
    p.add_argument("--start", required=True, type=datetime.fromisoformat, help="debut de la video, ISO 8601 avec fuseau")
    p.add_argument("--session", help="par defaut : derive de la camera et de l'heure de debut")
    p.add_argument("--follow", action="store_true")
    p.add_argument("--publish", action="store_true", help="publie dans Kafka ; sinon ecrit du JSONL sur la sortie standard")
    a = p.parse_args()
    if a.start.tzinfo is None:
        p.error("--start doit comporter un fuseau, par exemple 2026-12-18T09:00:00+00:00")
    session = a.session or f"SESSION_{a.camera}_{a.start.astimezone(timezone.utc):%Y%m%dT%H%M%S}"
    producer = None
    if a.publish:
        from ingestion.kafka_producer import EventProducer
        producer = EventProducer()
    n = 0
    for row in read_rows(a.csv, a.follow):
        event = to_event(row, a.cafe, a.camera, session, a.start)
        n += 1
        if producer:
            producer.publish(event)
            if a.follow:
                producer.flush()
        else:
            print(json.dumps(event, ensure_ascii=False))
    if producer:
        producer.flush()
        print({"lus": n, "publies": producer.sent, "rejetes": producer.rejected})


if __name__ == "__main__":
    main()
