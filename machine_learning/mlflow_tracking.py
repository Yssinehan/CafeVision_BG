"""Suivi MLflow : parametres, metriques, graphiques et modele de chaque entrainement."""
import os

import mlflow
import mlflow.spark
import requests

from configs import settings
from configs.logging_config import get_logger

log = get_logger("mlflow")


def available() -> bool:
    uri = os.environ.get("MLFLOW_TRACKING_URI", "http://localhost:5000")
    try:
        return requests.get(f"{uri}/health", timeout=5).ok
    except requests.RequestException:
        return False


def log_run(training_id: str, name: str, algorithm: str, params: dict, metrics: dict, tags: dict, model=None, files=()) -> str | None:
    """Enregistre une execution. Sans serveur MLflow, l'entrainement continue et l'absence de suivi est signalee."""
    if not available():
        log.warning("MLflow indisponible : execution %s non suivie (modele conserve dans le lakehouse)", name)
        return None
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "http://localhost:5000"))
    mlflow.set_experiment(settings()["ml"]["experiment"])
    with mlflow.start_run(run_name=f"{name}-{training_id}") as run:
        mlflow.set_tags({"model_name": name, "algorithm": algorithm, "training_id": training_id, "synthetic_data": "true", **tags})
        mlflow.log_params(params)
        mlflow.log_metrics({k: v for k, v in metrics.items() if v is not None})
        for f in files:
            mlflow.log_artifact(str(f), "graphiques")
        if model is not None:
            mlflow.spark.log_model(model, artifact_path="model", dfs_tmpdir="/tmp/mlflow-spark")
        return run.info.run_id
