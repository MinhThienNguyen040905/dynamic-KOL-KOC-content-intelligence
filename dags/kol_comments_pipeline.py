"""Optional external comment workflow, independently scheduled from post classification."""

import json
import os
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen

from airflow.providers.standard.operators.trigger_dagrun import TriggerDagRunOperator
from airflow.providers.standard.sensors.python import PythonSensor
from airflow.sdk import DAG, get_current_context, task


def api(path, body=None):
    request = Request(
        os.getenv("PROJECT_API_URL", "http://api:8000") + "/v2/comments" + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def comments_finished(collection_id):
    result = api("/collections/" + collection_id)
    if result["state"] == "failed" or result["processing"]["failed"]:
        raise RuntimeError("Comment extension failed; inspect collection " + collection_id)
    return result["complete"]


with DAG(
    dag_id="kol_comments_schedule",
    description="Dispatch bounded comment samples for tracked posts",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule="*/5 * * * *",
    catchup=False,
    is_paused_upon_creation=True,
    max_active_runs=1,
    dagrun_timeout=timedelta(minutes=10),
    default_args={"retries": 2, "retry_delay": timedelta(seconds=30)},
    tags=["se363", "comments"],
) as schedule_dag:

    @task
    def dispatch():
        result = api("/dispatch", {"dispatch_id": get_current_context()["run_id"]})
        return [
            {"trigger_run_id": "comments__" + cid, "conf": {"collection_id": cid}}
            for cid in result["collection_ids"]
        ]

    TriggerDagRunOperator.partial(
        task_id="start_comment_workflow",
        trigger_dag_id="kol_comments_run",
        skip_when_already_exists=True,
        wait_for_completion=False,
    ).expand_kwargs(dispatch())


with DAG(
    dag_id="kol_comments_run",
    description="Wait for sampled comments and external API analysis",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    is_paused_upon_creation=True,
    max_active_runs=32,
    dagrun_timeout=timedelta(hours=12),
    default_args={"retries": 0},
    tags=["se363", "comments"],
) as comments_dag:
    PythonSensor(
        task_id="wait_for_comment_analysis",
        python_callable=comments_finished,
        op_kwargs={"collection_id": "{{ dag_run.conf['collection_id'] }}"},
        mode="reschedule",
        poke_interval=60,
        timeout=43000,
    )
