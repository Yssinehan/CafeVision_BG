"""Regles de qualite, source unique pour Great Expectations et pour la quarantaine ligne a ligne.

severity :
  critical -> une ligne en echec est mise en quarantaine
  warning  -> l'ecart est mesure et affiche, la ligne est conservee (exemple : doublon dedoublonne ensuite)
`bad` est la condition Spark SQL designant les lignes en echec ; elle doit rester equivalente a l'expectation
(un test compare les deux comptages sur des donnees incorrectes).
"""
from dataclasses import dataclass, field

import great_expectations.expectations as gxe

from configs import settings

Q = settings()["quality"]


@dataclass(frozen=True)
class Rule:
    name: str
    expectation: str
    bad: str
    severity: str = "critical"
    kwargs: dict = field(default_factory=dict)

    def build(self):
        return getattr(gxe, self.expectation)(**self.kwargs)


def not_null(col: str, severity: str = "critical") -> Rule:
    return Rule(f"{col}_present", "ExpectColumnValuesToNotBeNull", f"{col} IS NULL", severity, {"column": col})


def in_set(col: str, values: list, name: str | None = None) -> Rule:
    quoted = ",".join(f"'{v}'" for v in values)
    return Rule(name or f"{col}_autorise", "ExpectColumnValuesToBeInSet", f"{col} NOT IN ({quoted})", "critical",
                {"column": col, "value_set": list(values)})


def between(col: str, low=None, high=None, severity: str = "critical") -> Rule:
    parts = ([f"{col} < {low}"] if low is not None else []) + ([f"{col} > {high}"] if high is not None else [])
    return Rule(f"{col}_bornes", "ExpectColumnValuesToBeBetween", " OR ".join(parts), severity,
                {"column": col, "min_value": low, "max_value": high})


def unique(col: str) -> Rule:
    return Rule(f"{col}_unique", "ExpectColumnValuesToBeUnique", "", "warning", {"column": col})


def is_true(col: str, name: str) -> Rule:
    """Controle inter-colonnes calcule en amont sous forme de booleen."""
    return Rule(name, "ExpectColumnValuesToBeInSet", f"NOT {col}", "critical", {"column": col, "value_set": [True]})


def rules(entity: str, cafes: list[str], products: list[str]) -> list[Rule]:
    if entity == "camera_events":
        return [not_null("event_id"), not_null("cafe_id"), not_null("event_ts"), not_null("object_type"), not_null("confidence"),
                not_null("camera_id"), not_null("session_id", "warning"), unique("event_id"), between("confidence", 0, 1),
                in_set("cafe_id", cafes, "cafe_connu"), in_set("object_type", Q["object_types"]), in_set("direction", Q["directions"]),
                is_true("ts_plausible", "horodatage_plausible")]
    if entity == "transactions":
        return [not_null("transaction_id"), not_null("cafe_id"), not_null("event_ts"), not_null("status"), not_null("total_amount"),
                not_null("version_ts"), unique("transaction_id"), in_set("cafe_id", cafes, "cafe_connu"), in_set("status", Q["statuses"]),
                in_set("currency", [settings()["project"]["currency"]]), between("total_amount", 0), between("refund_amount", 0),
                is_true("refund_ok", "remboursement_inferieur_au_total"), is_true("ts_plausible", "horodatage_plausible")]
    if entity == "transaction_items":
        return [not_null("item_id"), not_null("transaction_id"), not_null("product_id"), not_null("quantity"), not_null("unit_price"),
                not_null("line_amount"), not_null("version_ts"), unique("item_id"), in_set("product_id", products, "produit_connu"),
                between("quantity", 1, Q["max_quantity"]), between("unit_price", 0, Q["max_unit_price"]), between("discount_amount", 0),
                is_true("amount_ok", "montant_coherent")]
    raise KeyError(entity)
