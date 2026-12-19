"""Contrat d'un evenement camera et controle a la production."""
import uuid

REQUIRED = {"event_id": str, "cafe_id": str, "camera_id": str, "session_id": str, "timestamp": str, "object_type": str,
            "track_id": int, "confidence": (int, float), "direction": str, "countable": bool, "event_type": str, "source": str}
NAMESPACE = uuid.UUID("6f1c2a3e-6c55-4c55-9d0e-0caf00d15100")


def stable_event_id(cafe_id: str, camera_id: str, session_id: str, track_id: int, crossing_ts: str) -> str:
    """Identifiant deterministe : la session rend le couple unique meme si track_id repart de 1."""
    return "EVT_" + uuid.uuid5(NAMESPACE, f"{cafe_id}|{camera_id}|{session_id}|{track_id}|{crossing_ts}").hex


def schema_errors(event: dict) -> list[str]:
    errors = []
    for field, kind in REQUIRED.items():
        value = event.get(field)
        if value is None:
            errors.append(f"champ manquant : {field}")
        elif not isinstance(value, kind) or (kind is not bool and isinstance(value, bool)):
            errors.append(f"type invalide : {field}")
    return errors
