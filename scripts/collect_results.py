"""Releve les resultats reels (PostgreSQL Analytics, rapports Pytest) et les ecrit dans docs/resultats.md et README.md.

    .venv\\Scripts\\python scripts\\collect_results.py
Rien n'est saisi a la main : une valeur absente est indiquee comme non mesuree.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import psycopg2

ROOT = Path(__file__).resolve().parents[1]
ENV = dict(re.findall(r"^([A-Z_]+)=(.*)$", (ROOT / ".env").read_text(encoding="utf-8"), flags=re.M))


def fr(x, d=0):
    if x is None:
        return "non mesuré"
    return f"{float(x):,.{d}f}".replace(",", "\u202f").replace(".", ",")


def jour(d):
    return "/".join(reversed(str(d)[:10].split("-")))


def table(head, rows, right=()):
    sep = ["---:" if i in right else "---" for i in range(len(head))]
    return "\n".join("| " + " | ".join(map(str, r)) + " |" for r in (head, sep, *rows))


def tests():
    """Additionne les rapports JUnit d'une suite (elle peut etre repartie sur plusieurs conteneurs)."""
    out = []
    for suite in ("unit", "integration"):
        folder = ROOT / "reports" / "tests"
        files = [folder / f"{suite}.xml"] if (folder / f"{suite}.xml").exists() else sorted(folder.glob(f"{suite}-*.xml"))
        if not files:
            out.append((suite, None))
            continue
        t = {"total": 0, "failed": 0, "skipped": 0, "seconds": 0.0}
        for f in files:
            x = ET.parse(f).getroot().find("testsuite")
            t["total"] += int(x.get("tests"))
            t["failed"] += int(x.get("failures")) + int(x.get("errors"))
            t["skipped"] += int(x.get("skipped"))
            t["seconds"] += float(x.get("time"))
        out.append((suite, {**t, "passed": t["total"] - t["failed"] - t["skipped"]}))
    return out


def main():
    conn = psycopg2.connect(host="localhost", port=ENV["POSTGRES_PORT"], dbname="cafevision_analytics", user="dashboard_ro", password=ENV["DASHBOARD_RO_PASSWORD"])
    cur = conn.cursor()

    def q(sql):
        cur.execute(sql)
        return cur.fetchall()

    manifest = json.loads((ROOT / "data" / "raw" / "_manifest.json").read_text(encoding="utf-8"))
    d1, d2 = q("SELECT min(business_date), max(business_date) FROM gold.gold_transaction_reconciliation")[0]
    k = q("SELECT served_drinks, billed_drinks, gap_drinks, gap_rate_pct, revenue, avg_basket, tickets, anomalies, peak_hour FROM gold.gold_kpi_summary WHERE cafe_id='ALL'")[0]
    ml = q("SELECT model_name, is_champion, mae, rmse, r2, val_rmse, train_rows, test_rows, test_start, test_end FROM monitoring.ml_runs WHERE training_id=(SELECT training_id FROM monitoring.ml_runs ORDER BY trained_at DESC LIMIT 1) ORDER BY rmse")
    qual = q("SELECT source_type, sum(total_rows), sum(accepted), sum(rejected), sum(duplicates) FROM monitoring.quality_summary GROUP BY 1 ORDER BY 1")
    vol = q("SELECT layer, count(*), sum(row_count), sum(size_bytes)/1048576.0 FROM monitoring.lake_volume WHERE measured_at=(SELECT max(measured_at) FROM monitoring.lake_volume) GROUP BY 1 ORDER BY array_position(ARRAY['bronze','silver','gold','quarantine'], layer)")
    origin = q("SELECT 'Services' AS t, lambda_origin, count(*) FROM dw.fact_services GROUP BY 2 UNION ALL SELECT 'Lignes de vente', lambda_origin, count(*) FROM dw.fact_sales GROUP BY 2 ORDER BY 1 DESC, 2")
    lat = q("SELECT count(*), percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_p95_s), sum(received) FROM monitoring.ingestion_metrics WHERE source_type='stream' AND latency_p95_s < 3600")[0]
    mb = q("SELECT count(*), percentile_cont(0.5) WITHIN GROUP (ORDER BY duration_s), max(duration_s) FROM monitoring.pipeline_runs WHERE stage='stream_microbatch' AND status='success'")[0]
    run = q("SELECT run_id FROM monitoring.pipeline_runs WHERE run_id LIKE 'batch-%' AND stage='report' AND status='success' ORDER BY started_at DESC LIMIT 1")
    steps = q(f"SELECT stage, status, duration_s, rows_out FROM monitoring.pipeline_runs WHERE run_id='{run[0][0]}' ORDER BY started_at") if run else []
    air = q("SELECT run_id, count(DISTINCT stage) FILTER (WHERE status='success'), sum(duration_s) FILTER (WHERE status='success') FROM monitoring.pipeline_runs WHERE run_id LIKE 'airflow-%' GROUP BY 1 ORDER BY 2 DESC, min(started_at) DESC LIMIT 1")  # DAG complet, pas le DAG qualite

    ts = tests()
    t_rows = [("Unitaires" if s == "unit" else "Intégration", *((r["total"], r["passed"], r["failed"], r["skipped"], f"{r['seconds'] / 60:.0f} min") if r else ("non exécutés", "", "", "", ""))) for s, r in ts]
    names = {"random_forest": "Random Forest", "gbt": "Gradient Boosted Trees", "moyenne_historique": "Référence : moyenne historique", "semaine_precedente": "Référence : semaine précédente"}
    m_rows = [(f"**{names.get(n, n)}** (retenu)" if c else names.get(n, n), fr(mae, 2), fr(rmse, 2), fr(r2, 3), fr(v, 2)) for n, c, mae, rmse, r2, v, *_ in ml]
    layer = {"bronze": "Bronze", "silver": "Silver", "gold": "Gold", "quarantine": "Quarantaine"}
    summary = "\n\n".join([
        f"Relevé automatique du {datetime.now(timezone.utc):%d/%m/%Y à %H:%M} UTC, dataset synthétique `{manifest['dataset_version']}`, du {manifest['start']} au {manifest['end']} ; ventes simulées en direct comprises jusqu'au {d2}.",
        table(("Indicateur", "Valeur"), [("Boissons servies (caméra)", fr(k[0])), ("Boissons facturées (caisse)", fr(k[1])), ("Écart sur les heures comparables", f"{fr(k[2])} boissons, {fr(k[3], 2)} %"),
              ("Chiffre d'affaires net", f"{fr(k[4], 2)} MAD"), ("Panier moyen", f"{fr(k[5], 2)} MAD sur {fr(k[6])} tickets"), ("Anomalies à vérifier", fr(k[7])), ("Heure de pointe", f"{k[8]} h")], (1,)),
        table(("Modèle (jeu de test)", "MAE", "RMSE", "R²", "RMSE validation"), m_rows, (1, 2, 3, 4)),
        table(("Tests", "Total", "Réussis", "Échoués", "Ignorés", "Durée"), t_rows, (1, 2, 3, 4, 5))])
    detail = [summary,
              f"Le jeu de test couvre {fr(ml[0][7])} heures, du {ml[0][8]} au {ml[0][9]}. L'entraînement final utilise {fr(ml[0][6])} lignes." if ml else "",
              "## Qualité", table(("Chemin", "Lignes reçues", "Acceptées", "Rejetées", "Doublons écartés"), [(a, *map(fr, r)) for a, *r in qual], (1, 2, 3, 4)),
              "## Volumétrie du lakehouse", table(("Couche", "Tables", "Lignes", "Taille (Mo)"), [(layer[a], b, fr(c), fr(d, 2)) for a, b, c, d in vol], (1, 2, 3)),
              "## Réconciliation Lambda", "`both` : donnée reçue par les deux chemins et comptée une seule fois.", table(("Fait", "Origine", "Lignes"), [(a, b, fr(c)) for a, b, c in origin], (2,)),
              "## Streaming", f"{fr(mb[0])} micro-lots traités, durée médiane {fr(mb[1], 1)} s, maximum {fr(mb[2], 1)} s. Latence d'arrivée dans Bronze (médiane des p95, hors relecture de l'historique) : {fr(lat[1], 1)} s, sur {fr(lat[2])} messages." if mb[0] else "Non mesuré.",
              "## Dernière exécution batch", table(("Étape", "Statut", "Durée (s)", "Lignes"), [(a, b, fr(c, 1), fr(d) if d is not None else "") for a, b, c, d in steps], (2, 3)) if steps else "Non mesurée.",
              "## Airflow", f"Exécution `{air[0][0]}` : {air[0][1]} étapes réussies, {fr(float(air[0][2]) / 60, 1)} min de traitement cumulé." if air else "Aucune exécution enregistrée."]
    T = dict(ts)
    champion = next((m for m in ml if m[1]), None)
    base = min((m for m in ml if m[0] in ("moyenne_historique", "semaine_precedente")), key=lambda m: m[3], default=None)
    facts = {"version": manifest["dataset_version"], "debut": jour(manifest["start"]), "fin": jour(manifest["end"]), "servies": fr(k[0]), "facturees": fr(k[1]), "ecart": fr(k[2]), "taux_ecart": fr(k[3], 2), "ca": fr(k[4]), "panier": fr(k[5], 2),
             "tickets": fr(k[6]), "anomalies": fr(k[7]), "pointe": k[8], "evenements": fr(manifest["rows"]["camera_events"]), "tickets_bruts": fr(manifest["rows"]["transactions"]), "lignes_brutes": fr(manifest["rows"]["transaction_items"]),
             "q_recues": fr(sum(r[1] for r in qual)), "q_rejetees": fr(sum(r[3] for r in qual)), "q_doublons": fr(sum(r[4] for r in qual)), "q_taux": fr(100 * sum(r[2] for r in qual) / max(1, sum(r[1] for r in qual)), 2),
             "bronze": fr(next((v[2] for v in vol if v[0] == "bronze"), None)), "silver": fr(next((v[2] for v in vol if v[0] == "silver"), None)), "gold": fr(next((v[2] for v in vol if v[0] == "gold"), None)),
             "quarantaine": fr(next((v[2] for v in vol if v[0] == "quarantine"), None)), "microlots": fr(mb[0]), "microlot_med": fr(mb[1], 0), "latence": fr(lat[1], 0),
             "airflow_etapes": air[0][1] if air else "non mesuré", "airflow_min": fr(float(air[0][2]) / 60, 0) if air else "non mesuré"}
    if champion and base:
        facts |= {"modele": names[champion[0]], "mae": fr(champion[2], 2), "rmse": fr(champion[3], 2), "r2": fr(champion[4], 3), "base": names[base[0]].replace("Référence : ", ""), "base_mae": fr(base[2], 2), "base_rmse": fr(base[3], 2), "base_r2": fr(base[4], 3),
                  "gain": fr(100 * (1 - champion[3] / base[3]), 1), "gbt_rmse": fr(next((m[3] for m in ml if m[0] == "gbt"), None), 2), "test_debut": jour(champion[8]), "test_fin": jour(champion[9]), "test_lignes": fr(champion[7]), "train_lignes": fr(champion[6])}
    for s_, r in T.items():
        facts |= {f"t_{s_}_total": r["total"] if r else "non exécutés", f"t_{s_}_ok": r["passed"] if r else "non exécutés", f"t_{s_}_ko": r["failed"] if r else "non exécutés"}
    tables = {"ml": table(("Modèle (jeu de test)", "MAE", "RMSE", "R²", "RMSE validation"), m_rows, (1, 2, 3, 4)), "tests": table(("Suite", "Total", "Réussis", "Échoués", "Ignorés", "Durée"), t_rows, (1, 2, 3, 4, 5)),
              "qualite": detail[3], "volumes": detail[5], "lambda": detail[8], "etapes": next((x for x in detail if x.startswith("| Étape")), "Non mesuré.")}
    air_steps = q(f"SELECT stage, status, duration_s, rows_out FROM (SELECT DISTINCT ON (stage) * FROM monitoring.pipeline_runs WHERE run_id='{air[0][0]}' ORDER BY stage, started_at DESC) t ORDER BY started_at") if air else []
    tables["airflow"] = table(("Étape", "Statut", "Durée (s)", "Lignes"), [(a, {"success": "réussie", "failed": "échec"}.get(b, b), fr(c), fr(d) if d is not None else "") for a, b, c, d in air_steps], (2, 3)) if air else "Non mesuré."
    raw = {"ml": [[names.get(m[0], m[0]), m[1], *[None if v is None else float(v) for v in m[2:6]]] for m in ml]}
    raw["villes"] = [[a, float(b)] for a, b in q("SELECT city, sum(revenue) FROM cube.cube_sales WHERE time_level='total' AND geo_level='ville' AND product_level='total' GROUP BY 1 ORDER BY 2 DESC")]
    raw["heures"] = [[h, float(v)] for h, v in q("SELECT business_hour, avg(served_drinks) FROM gold.gold_transaction_reconciliation WHERE is_comparable GROUP BY 1 ORDER BY 1")]
    (ROOT / "docs" / "resultats.json").write_text(json.dumps({"facts": facts, "tables": tables, "raw": raw}, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")
    (ROOT / "docs" / "resultats.md").write_text("# Résultats mesurés\n\n" + "\n\n".join(x for x in detail if x) + "\n", encoding="utf-8")
    readme = ROOT / "README.md"
    if readme.exists():
        s = readme.read_text(encoding="utf-8")
        s = re.sub(r"(<!-- resultats:debut -->\n).*?\n?(<!-- resultats:fin -->)", lambda m: m[1] + summary + "\n" + m[2], s, flags=re.S)
        readme.write_text(s, encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows en cp1252
    main()
