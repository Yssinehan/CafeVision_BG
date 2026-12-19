"""Page 8 : schema, statut reel des composants, executions, volumetrie et catalogue."""
import os
import socket
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

from dashboard.components import ui
from dashboard.utils.db import query
from dashboard.utils.format import number

ui.header("Architecture et administration", "État mesuré des services, dernières exécutions, volumétrie du lakehouse et catalogue de données.")


def http(url: str) -> bool:
    try:
        return requests.get(url, timeout=2).ok
    except requests.RequestException:
        return False


def tcp(target: str) -> bool:
    host, port = target.split(":")
    try:
        socket.create_connection((host, int(port)), 2).close()
        return True
    except OSError:
        return False


def connector() -> bool:
    try:
        s = requests.get("http://connect:8083/connectors/cafevision-pos-connector/status", timeout=2).json()
        return s["connector"]["state"] == "RUNNING" and all(t["state"] == "RUNNING" for t in s["tasks"])
    except (requests.RequestException, KeyError, ValueError):
        return False


@st.cache_data(ttl=20, show_spinner="Vérification des services")
def probe() -> dict:
    """Sondes en parallele : un service arrete (nom inconnu du DNS Docker) ne bloque pas la page."""
    pool = ThreadPoolExecutor(5)
    jobs = {"Kafka": pool.submit(tcp, os.environ.get("KAFKA_BOOTSTRAP", "kafka:29092")), "Debezium": pool.submit(connector), "Airflow": pool.submit(http, "http://airflow:8080/health"),
            "MLflow": pool.submit(http, "http://mlflow:5000/health"), "Grafana": pool.submit(http, "http://grafana:3000/api/health")}
    out = {"PostgreSQL": True}  # ui.require_database() vient de le verifier
    for name, job in jobs.items():
        try:
            out[name] = job.result(timeout=4)
        except TimeoutError:
            out[name] = False
    pool.shutdown(wait=False, cancel_futures=True)
    return out


air, mlf, graf = (os.environ.get(k, d) for k, d in (("AIRFLOW_PUBLIC_URL", "http://localhost:8080"), ("MLFLOW_PUBLIC_URL", "http://localhost:5000"), ("GRAFANA_PUBLIC_URL", "http://localhost:3000")))
a, b = st.columns([2, 3])
with a:
    st.subheader("Composants")
    details = {"PostgreSQL": "Base de restitution", "Kafka": "Broker KRaft", "Debezium": "Connecteur CDC et sa tâche", "Airflow": "Orchestration", "MLflow": "Suivi des modèles", "Grafana": "Monitoring"}
    for name, up in probe().items():
        detail = details[name]
        st.html(f"<div class='cv-status'><div><b>{name}</b><br><small>{detail}</small></div><div class='{'ok' if up else 'ko'}'>{'En ligne' if up else 'Arrêté'}</div></div>")
    st.caption("« Arrêté » est normal si le profil Docker correspondant n'est pas démarré.")
    c = st.columns(3)
    c[0].link_button("Airflow", air, width="stretch")
    c[1].link_button("MLflow", mlf, width="stretch")
    c[2].link_button("Grafana", graf, width="stretch")
with b:
    st.subheader("Schéma de la plateforme")
    img = Path(__file__).resolve().parents[2] / "docs" / "images" / "architecture.png"
    if img.exists():
        st.image(str(img), width="stretch")
    else:
        ui.empty("Schéma non généré", "Le schéma Mermaid est disponible dans docs/architecture.md.")
st.subheader("Volumétrie du lakehouse")
v = query("SELECT layer, table_name, row_count, size_bytes/1024.0 AS kb, n_files, last_update, measured_at FROM monitoring.lake_volume WHERE measured_at=(SELECT max(measured_at) FROM monitoring.lake_volume) ORDER BY 1,2")
if ui.ok(v, "Volumétrie pas encore relevée", "Elle est mesurée par l'étape « metrics » du pipeline."):
    s = v.groupby("layer")[["row_count", "kb"]].sum()
    ui.kpis([{"label": n, "value": number(s.row_count.get(k, 0)), "unit": "lignes", "note": f"{number(s.kb.get(k, 0) / 1024, 2)} Mo"} for k, n in (("bronze", "Bronze"), ("silver", "Silver"), ("gold", "Gold"), ("quarantine", "Quarantaine"))])
    ui.table(v.drop(columns="measured_at"), "volumetrie", 360, {"layer": "Couche", "table_name": "Table", "row_count": "Lignes", "kb": st.column_config.NumberColumn("Taille (Ko)", format="%.0f"), "n_files": "Fichiers",
             "last_update": st.column_config.DatetimeColumn("Dernière écriture (UTC)", format="DD/MM HH:mm")})
st.subheader("Dernières exécutions")
r = query("SELECT started_at, run_id, stage, status, duration_s, rows_out, message FROM monitoring.pipeline_runs ORDER BY started_at DESC LIMIT 200")
if ui.ok(r):
    r["status"] = r.status.map({"success": "Réussi", "failed": "Échec", "running": "En cours"})
    r["started_at"] = pd.to_datetime(r.started_at, utc=True).dt.tz_convert("Africa/Casablanca").dt.tz_localize(None)
    ui.table(r, "executions", 380, {"started_at": st.column_config.DatetimeColumn("Début", format="DD/MM HH:mm:ss"), "run_id": "Exécution", "stage": "Étape", "status": "Statut",
             "duration_s": st.column_config.NumberColumn("Durée (s)", format="%.1f"), "rows_out": "Lignes", "message": st.column_config.TextColumn("Détail", width="large")})
st.subheader("Catalogue de données")
d = query("SELECT layer, table_name, column_name, data_type, column_description, description, source, primary_key, constraints, refresh, sensitivity, quality_rules, retention FROM catalog.data_dictionary ORDER BY 1,2,3")
if ui.ok(d):
    ui.table(d, "dictionnaire", 420, {"layer": "Couche", "table_name": "Table", "column_name": "Colonne", "data_type": "Type", "column_description": "Description de la colonne", "description": "Description de la table",
             "source": "Source", "primary_key": "Clé", "constraints": "Contraintes", "refresh": "Mise à jour", "sensitivity": "Sensibilité", "quality_rules": "Qualité", "retention": "Conservation"})
