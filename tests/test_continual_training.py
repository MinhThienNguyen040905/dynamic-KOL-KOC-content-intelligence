import sqlite3
from pathlib import Path

import pytest

from kol import continual_training as learning
from kol.colab_training import write


def test_daily_budget_includes_earlier_campaigns_and_vietnam_midnight(tmp_path):
    now = 1797749000
    _, start, end = learning.day_bounds(now)
    for name in ("old", "new"):
        path = tmp_path / "autolearn" / name / "teacher.sqlite3"
        path.parent.mkdir(parents=True)
        with sqlite3.connect(path) as c:
            c.execute("CREATE TABLE calls(reserved_at REAL)")
            c.executemany("INSERT INTO calls VALUES (?)", [(start - 1,), (start,), (now,), (end,)])
    assert learning.daily_reservations(tmp_path, now) == 4


def test_explicit_phobert_switch_keeps_raw_journal_and_svc_and_pins_cycle_baseline(
    tmp_path, monkeypatch
):
    project = tmp_path / "project"
    baseline = project / "data/training/phobert-broad-v1-20261219/training-metrics-v2-tail2.json"
    write(baseline, {"dev": {"micro_f1": 0.6}})
    monkeypatch.setattr(learning, "ROOT", project)
    output = tmp_path / "continual/main"
    root = tmp_path / "autolearn/test"
    profile = {"creators": 12, "posts": 150, "max_posts": 1800, "batch_size": 10}
    state = {
        "state": "stopped",
        "policy": learning.POLICY.copy(),
        "cycles": [{"name": "test", "state": "stopped", "profile": profile}],
        "best_metrics": "svc-metrics",
        "best_checkpoint": "svc-model",
        "seed_round": "seed",
    }
    write(output / "state.json", state)
    write(root / "campaign.json", {"identity": {"training_method": "lexical"}, "rounds": []})
    raw = root / "raw.txt"
    raw.write_bytes(b"raw-unchanged")
    journal = root / "teacher.sqlite3"
    journal.write_bytes(b"journal-unchanged")
    learning.switch_phobert(tmp_path, output)
    changed = learning.read(output / "state.json")
    assert learning.read(root / "campaign.json")["identity"]["epochs"] == 4
    assert changed["svc_baseline"]["best_metrics"] == "svc-metrics"
    assert changed["policy"] == learning.PHOBERT_POLICY
    assert changed["policy_history"][-1]["previous"] == learning.POLICY
    assert raw.read_bytes() == b"raw-unchanged" and journal.read_bytes() == b"journal-unchanged"
    changed["best_metrics"] = "later-phobert-metrics"
    cycle = changed["cycles"][-1]
    cycle.update(api_cap=99, variant=10)
    params = [str(x) for x in learning.cycle_args(tmp_path, changed, cycle)]
    assert params[params.index("--baseline-metrics") + 1] == str(baseline)
    assert params[params.index("--training-method") + 1] == "colab" and "--hierarchy" in params
    learning.migrate_policy(changed, 100)


def test_no_gain_does_not_stop_but_budget_and_free_offer_do():
    now = 1797749000
    day, _, tomorrow = learning.day_bounds(now)
    state = {"cycles": [{"day": day, "state": "finished", "improved": False}]}
    assert learning.next_action(state, 118, now)[0] == "ready"
    assert learning.next_action(state, 1800, now) == ("waiting_daily_budget", tomorrow)
    state["next_cycle_at"] = now + 3600
    assert learning.next_action(state, 118, now)[0] == "waiting_interval"
    assert (
        learning.next_action(state, 0, learning.PROMO_END.timestamp())[0]
        == "blocked_free_offer_expired"
    )


@pytest.mark.parametrize("previous_interval", [600, 3600])
def test_shorter_interval_preserves_budget_cycles_and_model_with_audit(previous_interval):
    state = {
        "policy": {**learning.POLICY, "interval_seconds": previous_interval},
        "next_cycle_at": 1000 + previous_interval,
        "cycles": [{"state": "finished"}],
        "best_checkpoint": "keep",
    }
    learning.migrate_policy(state, 1100)
    assert state["next_cycle_at"] == 1100
    assert state["policy"]["interval_seconds"] == 0
    assert state["policy"]["daily_api_cap"] == 1800
    assert state["best_checkpoint"] == "keep" and len(state["cycles"]) == 1
    assert len(state["policy_history"]) == 1
    learning.migrate_policy(state, 1200)
    assert len(state["policy_history"]) == 1
    state["policy"] = {**learning.POLICY, "daily_api_cap": 9999}
    with pytest.raises(ValueError):
        learning.migrate_policy(state, 1200)


@pytest.mark.parametrize("improved", [False, True])
def test_cycle_accumulates_dataset_but_keeps_best_model(tmp_path, improved):
    prior = tmp_path / "baseline.json"
    write(prior, {"dev": {"micro_f1": 0.63, "macro_f1_all_labels": 0.42}})
    state = {"best_metrics": str(prior), "seed_round": "previous", "best_checkpoint": "old"}
    cycle = {"name": "test"}
    root = tmp_path / "autolearn/test"
    write(root / "campaign.json", {"state": "finished", "stop_reason": "round_budget_complete"})
    folder = root / "round-01"
    write(folder / "dataset/manifest.json", {})
    write(folder / "combined-labels.jsonl", {})
    write(
        folder / "lexical/metrics.json",
        {"dev": {"micro_f1": 0.65 if improved else 0.62, "macro_f1_all_labels": 0.43}},
    )
    assert learning.finish_cycle(tmp_path, state, cycle, 0)
    assert Path(state["seed_round"]) == folder
    assert cycle["improved"] == improved
    assert (state["best_checkpoint"] != "old") == improved


def test_cycle_uses_seed_budget_and_source_exclusion(tmp_path):
    params = [
        str(p)
        for p in learning.cycle_args(
            tmp_path,
            {"seed_round": "seed", "best_metrics": "best"},
            {"name": "test", "api_cap": 22, "variant": 2},
        )
    ]
    assert params[params.index("--api-cap") + 1] == "22"
    assert "--exclude-history" in params
    assert params[params.index("--training-method") + 1] == "lexical"
    assert params[params.index("--seed-round") + 1] == "seed"
    assert "--batch-size" not in params


def test_new_profile_increases_crawl_and_batches_without_changing_old_cycle(tmp_path):
    state = {"seed_round": "seed", "best_metrics": "best"}
    cycle = {
        "name": "new",
        "api_cap": 300,
        "variant": 1,
        "profile": {"creators": 12, "posts": 25, "max_posts": 300, "batch_size": 10},
    }
    params = [str(p) for p in learning.cycle_args(tmp_path, state, cycle)]
    for flag, value in [
        ("--creators", "12"),
        ("--posts", "25"),
        ("--max-posts", "300"),
        ("--batch-size", "10"),
    ]:
        assert params[params.index(flag) + 1] == value


def test_explicit_legacy_policy_upgrade_keeps_existing_cycle_profile_and_best():
    state = {
        "policy": {
            "daily_api_cap": 200,
            "daily_cycles": 4,
            "interval_seconds": 0,
            "posts_per_cycle": 60,
            "training_method": "lexical-dev-only",
            "gpu_enabled": False,
        },
        "cycles": [{"name": "old", "api_cap": 22}],
        "best_checkpoint": "keep",
        "next_cycle_at": 100,
    }
    learning.migrate_policy(state, 200)
    assert state["policy"]["daily_api_cap"] == 1800
    assert state["cycles"] == [{"name": "old", "api_cap": 22}]
    assert state["best_checkpoint"] == "keep" and len(state["policy_history"]) == 1


def test_150_post_upgrade_keeps_old_cycle_and_raises_only_crawl_volume():
    old = {**learning.POLICY, "posts_per_creator": 25, "posts_per_cycle": 300}
    state = {
        "policy": old,
        "cycles": [{"profile": {"posts": 25, "max_posts": 300}}],
        "next_cycle_at": 100,
    }
    learning.migrate_policy(state, 200)
    assert state["policy"]["posts_per_creator"] == 150
    assert state["policy"]["posts_per_cycle"] == 1800
    assert state["policy"]["daily_api_cap"] == 1800
    assert state["cycles"][0]["profile"]["posts"] == 25
    cycle = {
        "name": "new",
        "api_cap": 1800,
        "variant": 1,
        "profile": {
            "creators": 12,
            "posts": 150,
            "max_posts": 1800,
            "batch_size": 10,
            "backfill_known": True,
        },
    }
    args = [
        str(x)
        for x in learning.cycle_args(
            __import__("pathlib").Path("root"),
            {"seed_round": "seed", "best_metrics": "best"},
            cycle,
        )
    ]
    assert args[args.index("--posts") + 1] == "150" and "--backfill-known" in args
    assert "--continue-known" not in args
    cycle["profile"]["continue_known"] = True
    assert "--continue-known" in learning.cycle_args(
        __import__("pathlib").Path("root"),
        {"seed_round": "seed", "best_metrics": "best"},
        cycle,
    )


def test_lexical_stage_dev_only_and_resume(tmp_path, monkeypatch):
    from kol import autotrain

    calls = []

    def command(params, *args):
        calls.append([str(x) for x in params])
        output = tmp_path / "round/lexical"
        write(
            output / "metrics.json",
            {"selected": None, "dev": None, "test": None, "baseline_dev": {"micro_f1": 0.63}},
        )
        write(output / "status.json", {"state": "finished"})
        return 0

    monkeypatch.setattr(autotrain, "command", command)
    result = autotrain.train_lexical(
        tmp_path / "round", tmp_path / "dataset", tmp_path / "baseline", tmp_path, tmp_path / "stop"
    )
    assert result["dev_micro_f1"] == 0.63 and "--dev-only" in calls[0]
    autotrain.train_lexical(
        tmp_path / "round", tmp_path / "dataset", tmp_path / "baseline", tmp_path, tmp_path / "stop"
    )
    assert len(calls) == 1
