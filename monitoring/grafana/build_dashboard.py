"""Construit dashboards/cafevision_monitoring.json. Toutes les requetes lisent des metriques ecrites par les pipelines.

    python monitoring/grafana/build_dashboard.py
"""
import json
from pathlib import Path

DS = {"type": "postgres", "uid": "cafevision-pg"}
panels, y = [], 0


def panel(title, kind, sql, x, w, h, unit="short", fmt="table", steps=None, desc="", **options):
    thresholds = {"mode": "absolute", "steps": [{"color": c, "value": v} for c, v in (steps or [("green", None)])]}
    panels.append({"id": len(panels) + 1, "title": title, "description": desc, "type": kind, "datasource": DS, "gridPos": {"x": x, "y": y, "w": w, "h": h},
                   "targets": [{"refId": "A", "datasource": DS, "format": fmt, "rawQuery": True, "editorMode": "code", "rawSql": sql}],
                   "fieldConfig": {"defaults": {"unit": unit, "thresholds": thresholds, "color": {"mode": "thresholds" if kind == "stat" else "palette-classic"}, "noValue": "Aucune donnée",
                                                "custom": {"drawStyle": "bars", "fillOpacity": 60, "lineWidth": 1} if options.pop("bars", False) else {}}, "overrides": options.pop("overrides", [])},
                   "options": options or ({"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}, "colorMode": "value", "graphMode": "none"} if kind == "stat" else {})})


T = "$__timeFilter(measured_at)"
panel("Événements reçus", "stat", f"SELECT coalesce(sum(received),0) AS v FROM monitoring.ingestion_metrics WHERE {T}", 0, 4, 4)
panel("Événements acceptés", "stat", f"SELECT coalesce(sum(accepted),0) AS v FROM monitoring.ingestion_metrics WHERE {T}", 4, 4, 4)
panel("Taux de rejet", "stat", f"SELECT 100.0*sum(rejected)/nullif(sum(received),0) AS v FROM monitoring.ingestion_metrics WHERE {T}", 8, 4, 4, "percent", steps=[("green", None), ("orange", 2), ("red", 5)])
panel("Doublons écartés", "stat", f"SELECT coalesce(sum(duplicates),0) AS v FROM monitoring.ingestion_metrics WHERE {T}", 12, 4, 4)
panel("Étapes en erreur", "stat", "SELECT count(*) AS v FROM monitoring.pipeline_runs WHERE status='failed' AND $__timeFilter(started_at)", 16, 4, 4, steps=[("green", None), ("red", 1)])
panel("Fraîcheur des données", "stat", "SELECT extract(epoch FROM now()-max(measured_at)) AS v FROM monitoring.ingestion_metrics", 20, 4, 4, "s",
      steps=[("green", None), ("orange", 3600), ("red", 86400)], desc="Temps écoulé depuis le dernier lot intégré, batch ou streaming")
y = 4
panel("Événements reçus par minute", "timeseries", f"SELECT $__timeGroupAlias(measured_at,'1m'), entity AS metric, sum(received) AS value FROM monitoring.ingestion_metrics WHERE {T} GROUP BY 1,2 ORDER BY 1", 0, 12, 8, fmt="time_series", bars=True)
panel("Latence d'ingestion (streaming)", "timeseries", f"SELECT measured_at AS time, entity AS metric, latency_p95_s AS value FROM monitoring.ingestion_metrics WHERE {T} AND source_type='stream' AND latency_p95_s IS NOT NULL ORDER BY 1",
      12, 12, 8, "s", "time_series", desc="p95 entre l'horodatage source (Kafka ou commit PostgreSQL) et l'arrivée dans Bronze. Le premier lot relit l'historique : sa latence est élevée.")
y = 12
panel("Durée des étapes", "timeseries", "SELECT started_at AS time, stage AS metric, duration_s AS value FROM monitoring.pipeline_runs WHERE $__timeFilter(started_at) AND duration_s IS NOT NULL ORDER BY 1", 0, 12, 8, "s", "time_series", bars=True)
panel("Volume par couche", "bargauge", """SELECT sum(row_count) FILTER (WHERE layer='bronze') AS "Bronze", sum(row_count) FILTER (WHERE layer='silver') AS "Silver", sum(row_count) FILTER (WHERE layer='gold') AS "Gold",
 sum(row_count) FILTER (WHERE layer='quarantine') AS "Quarantaine" FROM monitoring.lake_volume WHERE measured_at=(SELECT max(measured_at) FROM monitoring.lake_volume)""", 12, 6, 8,
      desc="Lignes comptées dans les tables Delta lors du dernier relevé", orientation="horizontal", displayMode="basic", reduceOptions={"calcs": ["lastNotNull"], "fields": "", "values": False})
panel("Durée des entraînements ML", "table", "SELECT model_name AS modele, round(train_duration_s::numeric,0) AS duree_s, round(rmse::numeric,2) AS rmse FROM monitoring.ml_runs WHERE algorithm<>'reference' ORDER BY trained_at DESC LIMIT 10", 18, 6, 8)
y = 20
status = [{"matcher": {"id": "byName", "options": "status"}, "properties": [{"id": "custom.cellOptions", "value": {"type": "color-text"}}, {"id": "mappings", "value": [
    {"type": "value", "options": {"success": {"color": "green", "text": "Réussi"}, "failed": {"color": "red", "text": "Échec"}, "running": {"color": "blue", "text": "En cours"}}}]}]}]
panel("Dernier statut de chaque étape", "table", "SELECT DISTINCT ON (stage) stage, status, started_at, duration_s, rows_out FROM monitoring.pipeline_runs ORDER BY stage, started_at DESC", 0, 12, 10, overrides=status)
panel("Conformité par source", "table", f"SELECT entity, source_type, sum(total_rows) AS lignes, sum(rejected) AS rejets, sum(duplicates) AS doublons, round((100.0*sum(accepted)/nullif(sum(total_rows),0))::numeric,2) AS conformite_pct FROM monitoring.quality_summary WHERE {T} GROUP BY 1,2 ORDER BY 1,2", 12, 12, 10)

out = Path(__file__).parent / "dashboards" / "cafevision_monitoring.json"
out.write_text(json.dumps({"uid": "cafevision-monitoring", "title": "CaféVision : supervision de la plateforme", "tags": ["cafevision"], "timezone": "utc", "schemaVersion": 41, "version": 1,
                           "refresh": "30s", "time": {"from": "now-6h", "to": "now"}, "panels": panels}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"{len(panels)} panneaux -> {out.name}")
