from kol.training_recovery_watch import incident, repair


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
    assert attempts[0]["status"] == "finished"
    assert "workspace-write" in calls[0]
