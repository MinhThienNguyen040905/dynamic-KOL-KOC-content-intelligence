"""Finite V2 import/backfill workflow; long-running media processing stays in workers."""

import json
import os
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from airflow.providers.standard.sensors.python import PythonSensor
from airflow.sdk import DAG, get_current_context, task


def api(path, body=None):
    request = Request(
        os.getenv("PROJECT_API_URL", "http://api:8000") + "/v2/pipeline" + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def completed(import_id):
    imported = api("/imports/" + import_id)
    if imported["state"] == "failed":
        raise RuntimeError("V2 Drive import failed; inspect the application job")
    if imported["state"] != "completed":
        return False
    jobs = imported["report"]["jobs"]
    if not jobs:
        if imported["report"]["quarantined"]:
            raise RuntimeError("All selected content is quarantined; inspect missing metadata")
        if not imported["report"].get("skipped_existing"):
            return True
    try:
        states = [api("/jobs/" + job["job_id"])["state"] for job in jobs]
    except HTTPError as exc:
        if exc.code == 404:
            return False
        raise
    if "failed" in states:
        raise RuntimeError("A V2 media/inference job failed")
    status = api("/status?" + urlencode({"run_id": imported["run_id"]}))
    if status["processing_states"].get("failed"):
        raise RuntimeError("A previously submitted content job failed")
    return status["complete"]


with DAG(
    dag_id="kol_v2_pipeline",
    description="Drive import, media processing, topic profile completion",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    is_paused_upon_creation=True,
    max_active_runs=1,
    dagrun_timeout=timedelta(hours=12),
    params={"source_run": "", "limit": 10, "stt": True, "ocr": True},
    default_args={"retries": 0},
    tags=["se363", "v2", "drive"],
) as dag:

    @task
    def enqueue():
        context = get_current_context()
        params = context["params"]
        if not params["source_run"]:
            raise ValueError("Set source_run to an existing crawler Drive folder")
        if not isinstance(params["stt"], bool) or not isinstance(params["ocr"], bool):
            raise ValueError("stt and ocr must be JSON booleans")
        return api(
            "/import-drive",
            {
                "source_run": params["source_run"],
                "run_id": "airflow-v2-"
                + __import__("hashlib").sha256(context["run_id"].encode()).hexdigest()[:20],
                "limit": int(params["limit"]),
                "policy": {"stt": params["stt"], "ocr": params["ocr"]},
            },
        )["import_id"]

    queued = enqueue()
    PythonSensor(
        task_id="wait_for_content_profile",
        python_callable=completed,
        op_kwargs={"import_id": queued},
        mode="reschedule",
        poke_interval=30,
        timeout=43000,
    )
