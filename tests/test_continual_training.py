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


def test_no_gain_does_not_stop_but_budget_and_free_offer_do():
    now = 1797749000
    day, _, tomorrow = learning.day_bounds(now)
    state = {"cycles": [{"day": day, "state": "finished", "improved": False}]}
    assert learning.next_action(state, 118, now)[0] == "ready"
    assert learning.next_action(state, 200, now) == ("waiting_daily_budget", tomorrow)
    state["next_cycle_at"] = now + 3600
    assert learning.next_action(state, 118, now)[0] == "waiting_interval"
    assert (
        learning.next_action(state, 0, learning.PROMO_END.timestamp())[0]
        == "blocked_free_offer_expired"
    )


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
