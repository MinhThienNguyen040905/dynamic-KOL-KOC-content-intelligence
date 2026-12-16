"""Airflow owns collection scheduling; collector and streaming workers execute the work."""

import json
import os
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen

from airflow.providers.standard.operators.trigger_dagrun import TriggerDagRunOperator
from airflow.providers.standard.sensors.python import PythonSensor
from airflow.sdk import DAG, get_current_context, task


def api(path, body=None):
    request = Request(
        os.getenv("PROJECT_API_URL", "http://api:8000") + "/v2/pipeline/automation" + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def collection_finished(collection_task_id):
    result = api("/tasks/" + collection_task_id + "/progress")
    if result["state"] in ("failed", "cancelled"):
        raise RuntimeError("Collection " + result["state"] + "; inspect task " + collection_task_id)
    # Partial collections may have accepted content: wait for its pipeline before reporting failure.
    return result["state"] in ("completed", "partial")


def profile_finished(collection_task_id):
    result = api("/tasks/" + collection_task_id + "/progress")
    counts = result["processing"]
    if result["state"] in ("failed", "cancelled") or counts["failed"]:
        raise RuntimeError("Collection or content processing failed; inspect " + collection_task_id)
    if result["state"] not in ("completed", "partial") or counts["pending"]:
        return False
    if result["state"] == "partial" or counts["quarantined"]:
        raise RuntimeError(
            "Collection incomplete or metadata quarantined; inspect " + collection_task_id
        )
    return result["complete"]


with DAG(
    dag_id="kol_collection_schedule",
    description="Dispatch due creator watches, preserving their configured collection intervals",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule="* * * * *",
    catchup=False,
    is_paused_upon_creation=True,
    max_active_runs=1,
    dagrun_timeout=timedelta(minutes=10),
    default_args={"retries": 2, "retry_delay": timedelta(seconds=30)},
    tags=["se363", "v2", "collection", "schedule"],
) as schedule_dag:

    @task
    def dispatch_due_watches():
        context = get_current_context()
        result = api("/dispatch", {"dispatch_id": context["run_id"]})
        return [
            {"trigger_run_id": "collection__" + task_id, "conf": {"collection_task_id": task_id}}
            for task_id in result["task_ids"]
        ]

    TriggerDagRunOperator.partial(
        task_id="start_collection_workflow",
        trigger_dag_id="kol_collection_run",
        skip_when_already_exists=True,
        wait_for_completion=False,
    ).expand_kwargs(dispatch_due_watches())


with DAG(
    dag_id="kol_collection_run",
    description="Track one creator collection through Kafka, AI and canonical profile completion",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    is_paused_upon_creation=True,
    max_active_runs=32,
    dagrun_timeout=timedelta(hours=12),
    default_args={"retries": 0},
    tags=["se363", "v2", "collection"],
) as collection_dag:
    collected = PythonSensor(
        task_id="wait_for_collection",
        python_callable=collection_finished,
        op_kwargs={"collection_task_id": "{{ dag_run.conf['collection_task_id'] }}"},
        mode="reschedule",
        poke_interval=30,
        timeout=28800,
    )
    processed = PythonSensor(
        task_id="wait_for_content_profile",
        python_callable=profile_finished,
        op_kwargs={"collection_task_id": "{{ dag_run.conf['collection_task_id'] }}"},
        mode="reschedule",
        poke_interval=30,
        timeout=43000,
    )
    collected >> processed
