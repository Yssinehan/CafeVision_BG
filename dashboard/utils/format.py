"""Formats francais : espaces fines pour les milliers, virgule decimale, montants en MAD."""
import math

NBSP = "\u202f"


def number(v, digits: int = 0) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "n. d."
    return f"{v:,.{digits}f}".replace(",", NBSP).replace(".", ",")


def mad(v, digits: int = 0) -> str:
    return number(v, digits) + (f"{NBSP}MAD" if number(v) != "n. d." else "")


def pct(v, digits: int = 1) -> str:
    return number(v, digits) + (f"{NBSP}%" if number(v) != "n. d." else "")


LABELS = {"ecart_positif": "Servies > facturées", "ecart_negatif": "Facturées > servies", "panne_camera_suspectee": "Panne de caméra suspectée",
          "taux_annulation_eleve": "Taux d'annulation élevé", "random_forest": "Random Forest", "gbt": "Gradient Boosted Trees",
          "moyenne_historique": "Référence : moyenne historique", "semaine_precedente": "Référence : semaine précédente",
          "camera_events": "Événements caméra", "transactions": "Tickets de caisse", "transaction_items": "Lignes de ticket",
          "confirme": "Confirmé", "provisoire": "Provisoire", "batch": "Batch", "stream": "Streaming", "both": "Les deux chemins"}


def label(v: str) -> str:
    return LABELS.get(v, v)
