"""Journalisation homogene : console et fichier tournant (logs/cafevision.log)."""
import logging
from logging.handlers import RotatingFileHandler

from configs import ROOT


def get_logger(name: str) -> logging.Logger:
    root = logging.getLogger("cafevision")
    if not root.handlers:
        fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s | %(message)s")
        handlers: list[logging.Handler] = [logging.StreamHandler()]
        try:
            handlers.append(RotatingFileHandler(ROOT / "logs" / "cafevision.log", maxBytes=5_000_000,
                                                backupCount=3, encoding="utf-8"))
        except OSError:
            pass  # systeme de fichiers en lecture seule : la console suffit
        for h in handlers:
            h.setFormatter(fmt)
            root.addHandler(h)
        root.setLevel(logging.INFO)
        root.propagate = False
    return root.getChild(name)
