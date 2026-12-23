import time
from types import SimpleNamespace

import pytest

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
    host_calls = []
    monkeypatch.setattr(
        "kol.training_recovery_watch.fresh_host_recovery",
        lambda *args: host_calls.append(args) or False,
    )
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
    assert len(host_calls) == 2
    assert attempts[0]["status"] == "blocked"
    assert "workspace-write" in calls[0]


def test_existing_blocked_incident_gets_one_fresh_host_retry(tmp_path, monkeypatch):
    from kol.multimodal import digest

    failure = {
        "campaign": "cycle",
        "stage": "needs_attention",
        "error": "RuntimeError",
        "observed_failure_at": 100,
    }
    attempts = [{**failure, "event": digest(failure), "status": "blocked"}]
    calls = []
    monkeypatch.setattr("kol.training_recovery_watch.read_incident", lambda root: failure)
    monkeypatch.setattr(
        "kol.training_recovery_watch.fresh_host_recovery", lambda *args: calls.append(args) or True
    )
    repair(tmp_path, tmp_path, tmp_path / "codex.exe", failure, attempts)
    repair(tmp_path, tmp_path, tmp_path / "codex.exe", failure, attempts)
    assert len(calls) == 1
    assert attempts[0]["status"] == "resuming"


def test_new_training_run_has_own_recovery_limit_without_resetting_history(tmp_path, monkeypatch):
    from kol.multimodal import digest

    name = "kol-continuous-20261223-015"
    failure = {
        "campaign": name,
        "stage": "needs_attention",
        "error": "RuntimeError",
        "observed_failure_at": 400,
    }
    campaign = tmp_path / "autolearn" / name
    write(campaign / "campaign.json", {"round": 1})
    write(
        campaign / "round-01/training/run.json",
        {
            "run_id": "new-run",
            "state": "needs_attention",
            "created_at": 300,
            "heartbeat_at": 399,
        },
    )
    attempts = []
    for at in (100, 150, 200):
        old = {**failure, "observed_failure_at": at}
        attempts.append({**old, "event": digest(old), "status": "blocked"})
    host_calls = []
    monkeypatch.setattr("kol.training_recovery_watch.read_incident", lambda root: failure)
    monkeypatch.setattr(
        "kol.training_recovery_watch.fresh_host_recovery",
        lambda *args: host_calls.append(args) or True,
    )
    repair(tmp_path, tmp_path, tmp_path / "codex.exe", failure, attempts)
    assert len(host_calls) == 1
    assert len(attempts) == 4
    assert attempts[-1]["training_run_id"] == "new-run"
    for at in (401, 402):
        legacy = {**failure, "observed_failure_at": at}
        attempts.append({**legacy, "event": digest(legacy), "status": "blocked"})
    failure = {**failure, "observed_failure_at": 403}
    repair(tmp_path, tmp_path, tmp_path / "codex.exe", failure, attempts)
    assert len(host_calls) == 1  # Still capped for the same training run.
    assert len(attempts) == 6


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


@pytest.mark.parametrize(
    "code",
    [
        "controller_error",
        "runtime_not_eligible",
        "runtime_creation_rejected",
        "runtime_creation_invalid_operation",
    ],
)
def test_creation_failure_replacement_requires_fresh_eligible_and_absent_runtime(code):
    run = {
        "state": "needs_attention",
        "error_type": "RuntimeError",
        "error_code": code,
        "failed_phase": "creating_runtime",
        "uploaded_bytes": 0,
        "hardware": None,
        "remote_phase": None,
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
    assert not verified_replacement_available(
        {**run, "operation_reason": "QUOTA_EXCEEDED_USAGE_TIME"}, probe, 101
    )
    assert not verified_replacement_available({**run, "uploaded_bytes": 1}, probe, 101)
    assert not verified_replacement_available({**run, "failed_phase": "monitoring"}, probe, 101)
    assert not verified_replacement_available({**run, "max_runtimes": 1}, probe, 101)
    assert not verified_replacement_available(run, probe, 10900)
    probe["checks"]["runtimespecs"]["specs"][0]["eligible"] = False
    assert not verified_replacement_available(run, probe, 101)
    probe["checks"]["runtimespecs"]["specs"][0]["eligible"] = True
    probe["checks"]["runtimes"]["runtime_names"] = ["old"]
    assert not verified_replacement_available(run, probe, 101)


def test_previously_skipped_creation_incident_gets_one_host_recheck(tmp_path, monkeypatch):
    from kol.multimodal import digest

    name = "kol-continuous-20261223-015"
    failure = {
        "campaign": name,
        "stage": "needs_attention",
        "error": "RuntimeError",
        "observed_failure_at": 100,
    }
    attempts = [{**failure, "event": digest(failure), "status": "blocked", "host_retry_at": 101}]
    write(
        tmp_path / "autolearn" / name / "round-01/training/run.json",
        {
            "state": "needs_attention",
            "error_type": "RuntimeError",
            "error_code": "controller_error",
            "failed_phase": "creating_runtime",
            "uploaded_bytes": 0,
            "attempts": [{"runtime": "old"}],
        },
    )
    monkeypatch.setattr("kol.training_recovery_watch.read_incident", lambda root: failure)
    calls = []
    monkeypatch.setattr(
        "kol.training_recovery_watch.fresh_host_recovery", lambda *args: calls.append(args) or False
    )
    repair(tmp_path, tmp_path, tmp_path / "codex.exe", failure, attempts)
    repair(tmp_path, tmp_path, tmp_path / "codex.exe", failure, attempts)
    assert len(calls) == 1
    assert attempts[0]["creation_host_retry_at"]
    assert attempts[0]["status"] == "blocked"


@pytest.mark.parametrize(
    ("parallelism", "uploaded_bytes", "previous_recovery", "probe_result", "recoverable"),
    [
        (4, 0, False, "verified", True),
        (1, 268435456, False, "verified", True),
        (1, 0, False, "verified", True),
        (1, 268435456, True, "not_called", False),
        (1, 268435456, False, "unverified", False),
        (1, 268435456, False, "stopped", False),
    ],
)
def test_host_serial_probe_rejoins_same_run_with_no_budget_change(
    tmp_path, monkeypatch, parallelism, uploaded_bytes, previous_recovery, probe_result, recoverable
):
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
        "uploaded_bytes": uploaded_bytes,
        "bundle_bytes": 409951911,
        "upload_parallelism": parallelism,
        "started_at": now,
        "max_hours": 3,
        "max_runtimes": 1,
        "attempts": [{"runtime": "live"}],
        "run_id": "run",
    }
    if previous_recovery:
        run["serial_probe_recovery"] = "previous-audit.json"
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
    probes = []

    def upload_probe(*args):
        probes.append(args)
        if probe_result == "stopped":
            (campaign_dir / "stop.request").touch()
        return {
            "verified": probe_result != "unverified",
            "run_id": "run",
            "runtime": "live",
            "at": now,
        }

    monkeypatch.setattr("kol.training_recovery_watch.local_upload_probe", upload_probe)
    monkeypatch.setattr(
        "kol.training_recovery_watch.time.sleep",
        lambda seconds: write(state_path, {**state, "state": "stopped"}),
    )
    monkeypatch.setattr(
        "kol.training_recovery_watch.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(returncode=0),
    )
    assert host_colab_recovery(tmp_path, tmp_path, failure) is recoverable
    assert len(probes) == (0 if probe_result == "not_called" else 1)
    if not recoverable:
        assert read(training / "run.json") == run
        assert read(state_path) == state
        assert not (state_path.parent / "stop.request").exists()
        return
    recovered = read(training / "run.json")
    assert recovered["upload_parallelism"] == 1
    for key in ("run_id", "started_at", "max_hours", "max_runtimes", "attempts"):
        assert recovered[key] == run[key]
    assert read(state_path)["cycles"][-1]["state"] == "stopped"
