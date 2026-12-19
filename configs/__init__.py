"""Configuration centralisee : YAML pour le metier, variables d'environnement pour les secrets."""
import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


@lru_cache
def settings() -> dict:
    return yaml.safe_load((ROOT / "configs" / "application.yaml").read_text(encoding="utf-8"))


def lake_root() -> str:
    return os.environ.get("LAKE_ROOT", str(ROOT / "data"))


def env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if value is None:
        raise RuntimeError(f"Variable d'environnement manquante : {name} (voir .env.example)")
    return value


# role applicatif -> (base, utilisateur, variable du mot de passe)
_PG = {
    "pos": ("cafevision_pos", "pos_app", "POS_APP_PASSWORD"),
    "analytics": ("cafevision_analytics", "analytics_writer", "ANALYTICS_WRITER_PASSWORD"),
    "dashboard": ("cafevision_analytics", "dashboard_ro", "DASHBOARD_RO_PASSWORD"),
}


def pg_params(role: str) -> dict:
    db, user, var = _PG[role]
    return {"host": env("PG_HOST", "localhost"), "port": int(env("PG_PORT", "5432")),
            "dbname": db, "user": user, "password": env(var)}
