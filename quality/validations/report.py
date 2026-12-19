"""Publication des resultats Great Expectations : PostgreSQL, JSON et page HTML lisible."""
import html
import json
from datetime import datetime, timezone

from configs import ROOT
from configs.logging_config import get_logger

log = get_logger("quality")
OUT = ROOT / "quality" / "reports"


def summary(stats) -> dict:
    entry = stats.reports[0]
    ok = sum(r["success"] for r in entry.results)
    return {"batch_id": stats.batch_id, "entity": stats.entity, "source_type": stats.source_type, "total_rows": stats.received,
            "accepted": stats.accepted, "rejected": stats.rejected, "duplicates": stats.duplicates,
            "conformity_pct": round(100 * stats.accepted / stats.received, 4) if stats.received else None,
            "missing_pct": stats.missing_pct, "checks_passed": ok, "checks_failed": len(entry.results) - ok}


def publish(all_stats: list) -> None:
    """Enregistre les resultats ; la cle (lot, entite, phase, regle) rend l'operation idempotente."""
    from processing.metrics import upsert
    for s in all_stats:
        upsert("monitoring.ingestion_metrics", [s.as_row()], ["batch_id", "entity"])
        upsert("monitoring.quality_summary", [summary(s)], ["batch_id", "entity"])
        for rep in s.reports:
            upsert("monitoring.quality_results", [{"batch_id": s.batch_id, "entity": s.entity, "phase": rep.phase, **r} for r in rep.results],
                   ["batch_id", "entity", "phase", "rule"])


def write_html(all_stats: list, name: str, title: str = "Rapport de qualité des données") -> str | None:
    if not all_stats:
        return None
    OUT.mkdir(parents=True, exist_ok=True)
    body = []
    for s in all_stats:
        m = summary(s)
        body.append(f"<h2>{html.escape(s.entity)} <small>({html.escape(s.source_type)})</small></h2><ul class=k>"
                    f"<li><b>{m['conformity_pct']} %</b>conformité</li><li><b>{m['total_rows']}</b>reçues</li>"
                    f"<li><b>{m['accepted']}</b>acceptées</li><li><b>{m['rejected']}</b>rejetées</li><li><b>{m['duplicates']}</b>doublons</li>"
                    f"<li><b>{m['missing_pct']} %</b>valeurs manquantes</li><li><b>{m['checks_passed']}/{m['checks_passed'] + m['checks_failed']}</b>contrôles réussis</li></ul>")
        for rep in s.reports:
            rows = "".join(f"<tr class={'ok' if r['success'] else 'ko'}><td>{'Réussi' if r['success'] else 'Échec'}</td><td>{html.escape(r['rule'])}</td>"
                           f"<td><code>{r['expectation']}</code></td><td>{r['severity']}</td><td>{r['unexpected']}</td><td>{r['unexpected_pct']:.3f} %</td></tr>"
                           for r in rep.results)
            body.append(f"<h3>{rep.phase}</h3><table><tr><th>Statut<th>Règle<th>Expectation<th>Sévérité<th>Lignes en échec<th>Taux</tr>{rows}</table>")
    page = ("<!doctype html><html lang=fr><meta charset=utf-8><title>" + html.escape(title) + "</title><style>body{font:15px system-ui;max-width:1000px;"
            "margin:2rem auto;padding:0 1rem;color:#242424;background:#F6F2ED}h1,h2{color:#3E2723}table{border-collapse:collapse;width:100%;background:#fff}"
            "td,th{padding:.4rem .6rem;border-bottom:1px solid #e5ddd5;text-align:left}.ok td:first-child{color:#198754}.ko td:first-child{color:#DC3545;font-weight:600}"
            ".k{display:flex;flex-wrap:wrap;gap:1.5rem;list-style:none;padding:0}.k b{display:block;font-size:1.3rem}</style>"
            f"<h1>{html.escape(title)}</h1><p>Great Expectations, généré le {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. Données synthétiques.</p>"
            + "".join(body) + "</html>")
    (OUT / f"{name}.html").write_text(page, encoding="utf-8")
    (OUT / f"{name}.json").write_text(json.dumps([{**summary(s), "reports": {r.phase: r.results for r in s.reports}} for s in all_stats],
                                                 indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("Rapport : quality/reports/%s.html", name)
    return str(OUT / f"{name}.html")
