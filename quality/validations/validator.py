"""Execution de Great Expectations sur des DataFrames Spark et separation valides / quarantaine."""
from dataclasses import dataclass

import great_expectations as gx
from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F

from quality.expectations.suites import Rule


@dataclass
class Report:
    entity: str
    phase: str
    total: int
    results: list[dict]

    @property
    def critical_ok(self) -> bool:
        return all(r["success"] for r in self.results if r["severity"] == "critical")

    def unexpected(self, rule: str) -> int:
        return next(r["unexpected"] for r in self.results if r["rule"] == rule)


_context = None


def _ctx():
    global _context
    if _context is None:
        _context = gx.get_context(mode="ephemeral")
        _context.variables.progress_bars = {"globally": False, "metric_calculations": False}
    return _context


def validate(df: DataFrame, entity: str, rules: list[Rule], phase: str = "entree_silver") -> Report:
    """Execute la suite Great Expectations de l'entite et renvoie un rapport exploitable."""
    ctx = _ctx()
    ds = ctx.data_sources.add_or_update_spark(name="cafevision")
    batch = ds.add_dataframe_asset(name=entity).add_batch_definition_whole_dataframe("lot").get_batch({"dataframe": df})
    suite = gx.ExpectationSuite(name=f"{entity}_{phase}", expectations=[r.build() for r in rules])
    outcome = batch.validate(suite, result_format="SUMMARY")
    by_key = {}
    for res in outcome.results:
        if res.exception_info and res.exception_info.get("raised_exception"):
            raise RuntimeError(f"Great Expectations : {res.expectation_config.type} : {res.exception_info.get('exception_message')}")
        cfg = res.expectation_config
        by_key[(_camel(cfg.type), cfg.kwargs.get("column"), str(cfg.kwargs.get("value_set")))] = res
    results = []
    for r in rules:
        res = by_key[(r.expectation, r.kwargs.get("column"), str(r.kwargs.get("value_set")))]
        detail = res.result or {}
        results.append({"rule": r.name, "expectation": r.expectation, "column_name": r.kwargs.get("column"), "severity": r.severity,
                        "success": bool(res.success), "evaluated": int(detail.get("element_count") or 0),
                        "unexpected": int(detail.get("unexpected_count") or 0),
                        "unexpected_pct": float(detail.get("unexpected_percent") or 0.0)})
    return Report(entity, phase, results[0]["evaluated"] if results else 0, results)


def _camel(snake: str) -> str:
    return "".join(p.capitalize() for p in snake.split("_"))


def reasons(rules: list[Rule]) -> Column:
    """Motifs de rejet d'une ligne (tableau vide si la ligne est conforme)."""
    crit = [F.when(F.coalesce(F.expr(r.bad), F.lit(False)), F.lit(r.name)) for r in rules if r.severity == "critical"]
    return F.array_compact(F.array(*crit))
