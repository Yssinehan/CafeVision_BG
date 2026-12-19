"""DAG de controle : reexecute Great Expectations sur tout Bronze et echoue si la conformite passe sous le seuil configure."""
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator

with DAG(
    dag_id="cafevision_data_quality",
    start_date=datetime(2026, 12, 1),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={"owner": "cafevision", "retries": 0},
    tags=["cafevision", "qualite"],
    doc_md=__doc__,
) as dag:
    BashOperator(
        task_id="auditer_bronze",
        bash_command="cd /app && /usr/local/bin/python -m processing.pipeline quality_audit",
        env={"PIPELINE_RUN_ID": "airflow-{{ run_id }}"},
        append_env=True,
        execution_timeout=timedelta(minutes=20),
    )
