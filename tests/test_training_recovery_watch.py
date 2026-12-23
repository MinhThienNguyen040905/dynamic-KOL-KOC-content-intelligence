import time
from types import SimpleNamespace

from kol.colab_training import GPU_SPEC, write
from kol.continual_training import read
from kol.training_recovery_watch import (
    host_colab_recovery,
    incident,
    repair,
    verified_replacement_available,
)


def test_watcher_detects_failure_but_respects_user_stop_and_normal_wait():
    supervisor = {"state": "running", "stage": "needs_attention", "active_campaign": "cycle"}
    campaign = {
        "state": "needs_attention",
        "stage": "needs_attention",
        "error_type": "OperationalError",
        "heartbeat_at": 100,
    }
    observed = incident(supervisor, campaign, 101)
    assert observed["error"] == "OperationalError"
    assert incident(supervisor, campaign, 101, stopped=True) is None
    assert incident({**supervisor, "state": "stopped"}, campaign, 101) is None
    waiting = {"state": "running", "stage": "waiting_daily_budget"}
    assert incident(waiting, {}, 1000) is None


def test_watcher_triggers_only_once_for_same_incident(tmp_path, monkeypatch):
    failure = {
        "campaign": "cycle",
        "stage": "labeling",
        "error": "OperationalError",
        "observed_failure_at": 100,
    }
    monkeypatch.setattr("kol.training_recovery_watch.read_incident", lambda root: failure)
    calls = []

    class Process:
        pid = 123

        def wait(self):
            return 0

    def launch(command, **kwargs):
        calls.append(command)
        return Process()

    monkeypatch.setattr("kol.training_recovery_watch.subprocess.Popen", launch)
    attempts = []
    repair(tmp_path, tmp_path, tmp_path / "codex.exe", failure, attempts)
    repair(tmp_path, tmp_path, tmp_path / "codex.exe", failure, attempts)
    assert len(calls) == 1
    assert attempts[0]["status"] == "blocked"
    assert "workspace-write" in calls[0]


def test_host_recovery_requires_absent_runtime_and_remaining_budget():
    run = {
        "state": "needs_attention",
        "error_type": "SSLError",
        "error_code": "tls_error",
        "failed_phase": "uploading_bundle",
        "uploaded_bytes": 0,
        "started_at": 100,
        "max_hours": 3,
        "max_runtimes": 2,
        "attempts": [{"runtime": "old"}],
    }
    probe = {
        "state": "connected",
        "checks": {
            "runtimes": {"runtime_names": []},
            "runtimespecs": {"specs": [{"eligible": True, "key": GPU_SPEC}]},
        },
    }
    assert verified_replacement_available(run, probe, 101)
    assert not verified_replacement_available(run, probe, 100 + 3 * 3600)
    assert not verified_replacement_available({**run, "max_runtimes": 1}, probe, 101)
    assert not verified_replacement_available({**run, "error_code": "tls_certificate"}, probe, 101)
    probe["checks"]["runtimes"]["runtime_names"] = ["old"]
    assert not verified_replacement_available(run, probe, 101)


def test_host_serial_probe_rejoins_same_run_with_no_budget_change(tmp_path, monkeypatch):
    name = "kol-continuous-20261223-013"
    campaign_dir = tmp_path / "autolearn" / name
    training = campaign_dir / "round-01/training"
    state_path = tmp_path / "continual/main/state.json"
    now = time.time()
    failure = {
        "campaign": name,
        "stage": "needs_attention",
        "error": "RuntimeError",
        "observed_failure_at": now,
    }
    run = {
        "state": "needs_attention",
        "error_type": "SSLError",
        "error_code": "tls_error",
        "failed_phase": "uploading_bundle",
        "uploaded_bytes": 0,
        "started_at": now,
        "max_hours": 3,
        "max_runtimes": 1,
        "attempts": [{"runtime": "live"}],
        "run_id": "run",
    }
    state = {
        "state": "running",
        "stage": "needs_attention",
        "active_campaign": name,
        "cycles": [{"name": name, "state": "needs_attention", "error_type": "RuntimeError"}],
    }
    write(state_path, state)
    write(
        campaign_dir / "campaign.json", {"created_at": now, "round": 1, "state": "needs_attention"}
    )
    write(training / "run.json", run)
    monkeypatch.setattr("kol.training_recovery_watch.read_incident", lambda root: failure)
    monkeypatch.setattr(
        "kol.training_recovery_watch.local_probe",
        lambda folder: {"state": "connected", "checks": {"runtimes": {"runtime_names": ["live"]}}},
    )
    monkeypatch.setattr(
        "kol.training_recovery_watch.local_upload_probe",
        lambda *args: {"verified": True, "run_id": "run", "runtime": "live", "at": now},
    )
    monkeypatch.setattr(
        "kol.training_recovery_watch.time.sleep",
        lambda seconds: write(state_path, {**state, "state": "stopped"}),
    )
    monkeypatch.setattr(
        "kol.training_recovery_watch.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(returncode=0),
    )
    assert host_colab_recovery(tmp_path, tmp_path, failure)
    recovered = read(training / "run.json")
    assert recovered["upload_parallelism"] == 1
    for key in ("run_id", "started_at", "max_hours", "max_runtimes", "attempts"):
        assert recovered[key] == run[key]
    assert read(state_path)["cycles"][-1]["state"] == "stopped"
