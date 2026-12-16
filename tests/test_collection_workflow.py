"""Sensor decisions without loading Airflow into the application Python environment."""

import ast
from pathlib import Path

import pytest

from kol import collector_agent


@pytest.fixture
def workflow():
    source = Path(__file__).parents[1] / "dags/kol_collection_workflow.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    helpers = ast.Module(
        body=[n for n in tree.body if isinstance(n, ast.FunctionDef)], type_ignores=[]
    )
    namespace = {}
    exec(compile(helpers, str(source), "exec"), namespace)
    return namespace


def test_collection_wait_and_pipeline_failures_are_distinct(workflow):
    result = {
        "state": "running",
        "processing": {"pending": 1, "failed": 0, "quarantined": 0},
        "complete": False,
    }
    workflow["api"] = lambda _: result
    assert not workflow["collection_finished"]("task")
    result["state"] = "partial"
    assert workflow["collection_finished"]("task")
    assert not workflow["profile_finished"]("task")
    result["processing"]["pending"] = 0
    with pytest.raises(RuntimeError, match="incomplete"):
        workflow["profile_finished"]("task")
    result["state"] = "completed"
    result["complete"] = True
    assert workflow["profile_finished"]("task")
    result["processing"]["failed"] = 1
    with pytest.raises(RuntimeError, match="processing failed"):
        workflow["profile_finished"]("task")
    result["state"] = "cancelled"
    with pytest.raises(RuntimeError, match="cancelled"):
        workflow["collection_finished"]("task")


def test_collector_executes_queue_without_scheduling(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setenv("COLLECTION_ROOT", str(tmp_path))
    monkeypatch.setattr(collector_agent, "available", lambda: True)
    monkeypatch.setattr(collector_agent.automation, "collector_status", lambda *a: None)
    monkeypatch.setattr(collector_agent.identity_links, "reconcile", lambda: None)
    monkeypatch.setattr(collector_agent, "pressure", lambda _: {"paused": False})
    monkeypatch.setattr(
        collector_agent.automation, "schedule", lambda: pytest.fail("Collector must not schedule")
    )
    monkeypatch.setattr(collector_agent.automation, "claim", lambda: {"task_id": "dispatched"})
    monkeypatch.setattr(collector_agent, "process", lambda t: calls.append(t["task_id"]))

    def stop(_):
        raise KeyboardInterrupt

    monkeypatch.setattr(collector_agent.time, "sleep", stop)
    with pytest.raises(KeyboardInterrupt):
        collector_agent.main()
    assert calls == ["dispatched"]
