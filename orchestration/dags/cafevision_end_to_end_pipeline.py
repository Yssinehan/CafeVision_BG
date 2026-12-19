"""DAG principal : de la verification des services au rapport d'execution.

Chaque tache lance une etape de processing.pipeline dans un processus borne (timeout, reprises).
Le flux continu tourne dans le service `streaming` ; ici, `traiter_flux_borne` ne traite que les messages en attente,
et s'efface si le service continu est deja actif. Aucune tache ne peut donc rester bloquee par un flux.
Planification : variable d'environnement CAFEVISION_SCHEDULE (cron), declenchement manuel par defaut.
"""
import os
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator

# (identifiant, etape, delai maximal en minutes)
STEPS = [("verifier_services", "check", 2), ("generer_ou_importer_donnees", "generate", 15), ("verifier_sources", "sources", 2), ("ingerer_caisse", "load_pos", 5),
         ("alimenter_bronze", "bronze", 20), ("controler_great_expectations", "quality", 15), ("construire_silver", "silver", 25), ("traiter_flux_borne", "stream_once", 25),
         ("reconcilier_batch_streaming", "reconcile", 15), ("construire_gold", "gold", 20), ("actualiser_cube", "cube", 15), ("preparer_features", "features", 10),
         ("entrainer_modele_et_suivre_mlflow", "train", 40), ("evaluer_modele", "evaluate", 10), ("generer_predictions", "predict", 10),
         ("alimenter_postgresql_analytics", "publish", 15), ("actualiser_metriques", "metrics", 10), ("generer_rapport", "report", 3)]

with DAG(
    dag_id="cafevision_end_to_end_pipeline",
    description="Chaine Lambda complete : Bronze, qualite, Silver, Gold, cube, MLlib, restitution",
    start_date=datetime(2026, 12, 1),
    schedule=os.environ.get("CAFEVISION_SCHEDULE") or None,
    catchup=False,
    max_active_runs=1,
    dagrun_timeout=timedelta(hours=3),
    default_args={"owner": "cafevision", "retries": 1, "retry_delay": timedelta(minutes=1)},
    tags=["cafevision", "lambda", "medaillon"],
    doc_md=__doc__,
) as dag:
    previous = None
    for task_id, stage, minutes in STEPS:
        task = BashOperator(
            task_id=task_id,
            bash_command=f"cd /app && /usr/local/bin/python -m processing.pipeline {stage}",
            env={"PIPELINE_RUN_ID": "airflow-{{ run_id }}"},
            append_env=True,
            execution_timeout=timedelta(minutes=minutes),
        )
        if previous:
            previous >> task
        previous = task
