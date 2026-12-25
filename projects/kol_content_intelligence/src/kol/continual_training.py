"""Persistent bounded learning supervisor, independent of chat and Airflow."""

import argparse
import json
import os
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from kol.annotation_budget import http_reservations
from kol.autotrain import PROMO_END, ROOT, command, file_digest, train_colab
from kol.colab_training import run_lock, write

VN = timezone(timedelta(hours=7))
POLICY = {
    "daily_api_cap": 1800,
    "daily_cycles": 24,
    "interval_seconds": 0,
    "posts_per_cycle": 1800,
    "creators_per_cycle": 12,
    "posts_per_creator": 150,
    "batch_size": 10,
    "training_method": "lexical-dev-only",
    "gpu_enabled": False,
}
PHOBERT_POLICY = {**POLICY, "training_method": "phobert-colab-dev-only", "gpu_enabled": True}


def read(path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return default


def migrate_policy(state, now):
    if state.get("learner") == "phobert":
        if state["policy"] != PHOBERT_POLICY:
            raise ValueError("Unexpected PhoBERT policy change")
        return
    previous = state["policy"]
    if previous == POLICY:
        return
    old_other = {k: v for k, v in previous.items() if k != "interval_seconds"}
    new_other = {k: v for k, v in POLICY.items() if k != "interval_seconds"}
    legacy = {
        "daily_api_cap": 200,
        "daily_cycles": 4,
        "interval_seconds": previous.get("interval_seconds"),
        "posts_per_cycle": 60,
        "training_method": "lexical-dev-only",
        "gpu_enabled": False,
    }
    interval_only = old_other == new_other and previous.get("interval_seconds") in (600, 3600)
    prior_profile = {**POLICY, "posts_per_cycle": 300, "posts_per_creator": 25}
    if (
        not interval_only
        and previous != prior_profile
        and not (previous == legacy and previous.get("interval_seconds") in (0, 600, 3600))
    ):
        raise ValueError("Unexpected supervisor policy change")
    state.setdefault("policy_history", []).append(
        {"at": now, "previous": previous, "current": POLICY.copy()}
    )
    state["policy"] = POLICY.copy()
    if state.get("next_cycle_at") is not None:
        state["next_cycle_at"] = max(
            now, state["next_cycle_at"] - previous["interval_seconds"] + POLICY["interval_seconds"]
        )


def day_bounds(now):
    current = datetime.fromtimestamp(now, VN).replace(hour=0, minute=0, second=0, microsecond=0)
    return (
        current.date().isoformat(),
        current.timestamp(),
        (current + timedelta(days=1)).timestamp(),
    )


def daily_reservations(training_root, now):
    """Account for ALL campaign journals on this machine, including older campaigns."""
    _, start, end = day_bounds(now)
    count = 0
    for path in (training_root / "autolearn").glob("*/teacher.sqlite3"):
        with closing(
            sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)
        ) as connection:
            count += http_reservations(connection, start, end)
    return count


def next_action(state, used, now):
    day, _, tomorrow = day_bounds(now)
    if now >= PROMO_END.timestamp():
        return "blocked_free_offer_expired", None
    if (
        used >= POLICY["daily_api_cap"]
        or sum(c["day"] == day for c in state["cycles"]) >= POLICY["daily_cycles"]
    ):
        return "waiting_daily_budget", tomorrow
    if now < state.get("next_cycle_at", 0):
        return "waiting_interval", state["next_cycle_at"]
    return "ready", now


def cycle_args(training_root, state, cycle):
    profile = cycle.get(
        "profile", {"creators": 6, "posts": 10, "batch_size": 1, "max_posts": cycle["api_cap"]}
    )
    params = [
        ROOT / ".venv/Scripts/python.exe",
        ROOT / "scripts/autotrain.py",
        "run",
        "--output",
        training_root / "autolearn" / cycle["name"],
        "--rounds",
        "1",
        "--creators",
        str(profile["creators"]),
        "--posts",
        str(profile["posts"]),
        "--max-posts",
        str(profile["max_posts"]),
        "--api-cap",
        str(cycle["api_cap"]),
        "--training-method",
        profile.get("training_method", "lexical"),
        "--seed-round",
        state["seed_round"],
        "--baseline-metrics",
        profile.get("baseline_metrics", state["best_metrics"]),
        "--exclude-history",
        "--query-variant",
        str(cycle["variant"]),
    ]
    if profile["batch_size"] > 1:
        params += ["--batch-size", str(profile["batch_size"])]
    if profile.get("backfill_known"):
        params += ["--backfill-known"]
    if profile.get("continue_known"):
        params += ["--continue-known"]
    if profile.get("saved_requests"):
        params += ["--saved-requests"]
    if profile.get("training_method") == "colab":
        params += ["--hierarchy", "--epochs", "4"]
    return params


def finish_cycle(training_root, state, cycle, returncode):
    root = training_root / "autolearn" / cycle["name"]
    campaign = read(root / "campaign.json", {})
    if returncode or campaign.get("state") != "finished":
        cycle.update(
            state="needs_attention", error_type=campaign.get("error_type", "CampaignIncomplete")
        )
        return False
    folder = root / "round-01"
    if (folder / "dataset/manifest.json").exists() and (folder / "combined-labels.jsonl").exists():
        state["seed_round"] = str(folder)
    phobert = cycle.get("profile", {}).get("training_method") == "colab"
    metrics_path = folder / (
        "training/artifacts/metrics.json" if phobert else "lexical/metrics.json"
    )
    result = read(metrics_path, {})
    prior = read(Path(state["best_metrics"]), {})
    dev, baseline = result.get("dev"), prior.get("dev")
    improved = bool(
        dev
        and baseline
        and dev["micro_f1"] > baseline["micro_f1"]
        and dev["macro_f1_all_labels"] >= baseline["macro_f1_all_labels"]
    )
    if improved:
        state["best_metrics"] = str(metrics_path)
        state["best_checkpoint"] = (
            read(folder / "training/run.json")["best_checkpoint_dir"]
            if phobert
            else str(folder / "lexical/best-model")
        )
    if phobert and result.get("hierarchy"):
        write(
            training_root / "hierarchy/phobert-latest.json",
            {
                "metrics": str(metrics_path),
                "learner": "phobert",
                "deployed": False,
            },
        )
    cycle.update(state="finished", improved=improved, stop_reason=campaign.get("stop_reason"))
    return True


def switch_phobert(training_root, output):
    """Explicit user-authorized switch; preserve raw, reservations and SVC candidate."""
    with run_lock(output):
        state_path = output / "state.json"
        state = read(state_path)
        if not state or state.get("state") != "stopped":
            raise ValueError("Stop the supervisor before switching learner")
        if state.get("learner") == "phobert":
            return
        baseline = ROOT / "data/training/phobert-broad-v1-20261219/training-metrics-v2-tail2.json"
        if not baseline.exists():
            raise ValueError("Missing PhoBERT baseline")
        cycle = state["cycles"][-1]
        root = training_root / "autolearn" / cycle["name"]
        campaign = read(root / "campaign.json")
        if (
            cycle["state"] != "stopped"
            or (root / "round-01/training/run.json").exists()
            or (root / "round-01/lexical/metrics.json").exists()
        ):
            raise ValueError("Only an untrained stopped cycle can switch in place")
        previous_policy = state["policy"].copy()
        backup = {"at": time.time(), "supervisor": state, "campaign": campaign}
        write(output / "before-phobert-switch.json", backup)
        write(root / "before-phobert-switch.json", campaign)
        identity = campaign["identity"]
        identity.update(
            training_method="colab",
            hierarchy_training="phobert-linear-heads-v1",
            baseline_metrics=file_digest(baseline),
            epochs=4,
        )
        campaign.update(
            state="prepared",
            stage="prepared",
            created_at=time.time(),
            best_dev_micro_f1=read(baseline)["dev"]["micro_f1"],
        )
        campaign.pop("error_type", None)
        campaign.setdefault("learner_history", []).append(
            {
                "at": time.time(),
                "from": "lexical",
                "to": "phobert-colab",
                "reason": "explicit_user_request",
                "raw_and_journal_preserved": True,
            }
        )
        cycle["profile"]["training_method"] = "colab"
        cycle["profile"]["baseline_metrics"] = str(baseline)
        cycle.pop("error_type", None)
        state["svc_baseline"] = {k: state[k] for k in ("best_metrics", "best_checkpoint")}
        state.update(
            learner="phobert",
            policy=PHOBERT_POLICY.copy(),
            best_metrics=str(baseline),
            best_checkpoint=str(training_root / "checkpoints/phobert-broad-v2-tail2-20261219"),
        )
        state.setdefault("policy_history", []).append(
            {
                "at": time.time(),
                "previous": previous_policy,
                "current": PHOBERT_POLICY.copy(),
                "reason": "explicit_user_request",
            }
        )
        state["phobert_bootstrap"] = {"source_round": state["seed_round"], "state": "prepared"}
        write(root / "campaign.json", campaign)
        write(state_path, state)


def supervise(training_root, output):
    output.mkdir(parents=True, exist_ok=True)
    with run_lock(output):
        state_path = output / "state.json"
        state = read(state_path)
        if not state:
            seed = training_root / "autolearn/kol-autolearn-20261220/round-02"
            best = training_root / "improvements/lexical-v1-20261220"
            if (
                not (seed / "dataset/manifest.json").exists()
                or not (best / "metrics.json").exists()
            ):
                raise ValueError("Missing accumulated dataset or lexical baseline")
            state = {
                "policy": POLICY,
                "cycles": [],
                "created_at": time.time(),
                "seed_round": str(seed),
                "best_metrics": str(best / "metrics.json"),
                "best_checkpoint": str(best / "best-model"),
            }
        migrate_policy(state, time.time())
        stop = output / "stop.request"
        stop.unlink(missing_ok=True)
        if state["cycles"] and state["cycles"][-1]["state"] == "stopped":
            state["cycles"][-1]["state"] = "running"

        def status(stage, **extra):
            state.update(stage=stage, state="running", heartbeat_at=time.time(), **extra)
            write(state_path, state)

        bootstrap = state.get("phobert_bootstrap")
        if bootstrap and bootstrap.get("state") != "finished":
            directory = output / bootstrap.get("directory", "phobert-bootstrap")
            if not directory.resolve().is_relative_to(output.resolve()):
                raise ValueError("Bootstrap directory must stay within supervisor output")
            directory.mkdir(exist_ok=True)
            seed = Path(bootstrap["source_round"])
            status("training_colab_bootstrap")
            try:
                with ThreadPoolExecutor(max_workers=1) as executor:
                    pending = executor.submit(
                        train_colab,
                        directory,
                        seed / "dataset",
                        seed / "combined-labels.jsonl",
                        training_root,
                        stop,
                        epochs=4,
                        hierarchy=True,
                        broad_frozen=bootstrap.get("broad_frozen", False),
                    )
                    while not pending.done():
                        status("training_colab_bootstrap")
                        time.sleep(5)
                    result = pending.result()
                metrics_path = directory / "training/artifacts/metrics.json"
                report = read(metrics_path)
                prior = read(Path(state["best_metrics"]))
                if (
                    report["dev"]["micro_f1"] > prior["dev"]["micro_f1"]
                    and report["dev"]["macro_f1_all_labels"] >= prior["dev"]["macro_f1_all_labels"]
                ):
                    state.update(
                        best_metrics=str(metrics_path),
                        best_checkpoint=result["best_checkpoint_dir"],
                    )
                bootstrap.update(state="finished", metrics=str(metrics_path))
                write(
                    training_root / "hierarchy/phobert-latest.json",
                    {
                        "metrics": str(metrics_path),
                        "learner": "phobert",
                        "deployed": False,
                    },
                )
                status("phobert_bootstrap_finished")
            except Exception as exc:
                bootstrap.update(state="needs_attention", error_type=type(exc).__name__)
                state.update(
                    state="stopped" if stop.exists() else "needs_attention",
                    stage="stopped" if stop.exists() else "needs_attention",
                    heartbeat_at=time.time(),
                )
                write(state_path, state)
                return 1

        while not stop.exists():
            now = time.time()
            if state["cycles"] and state["cycles"][-1]["state"] == "needs_attention":
                status("needs_attention", error_type=state["cycles"][-1].get("error_type"))
                time.sleep(30)
                continue
            active = next((c for c in state["cycles"] if c["state"] == "running"), None)
            if not active:
                try:
                    used = daily_reservations(training_root, now)
                except (sqlite3.Error, OSError):
                    status("waiting_ledger", error_type="JournalUnavailable")
                    time.sleep(30)
                    continue
                stage, next_at = next_action(state, used, now)
                status(stage, daily_api_used=used, next_cycle_at=next_at)
                if stage != "ready":
                    time.sleep(30)
                    continue
                day, _, _ = day_bounds(now)
                active = {
                    "name": f"kol-continuous-{day.replace('-', '')}-{len(state['cycles']) + 1:03}",
                    "state": "running",
                    "day": day,
                    "created_at": now,
                    "api_cap": min(POLICY["posts_per_cycle"], POLICY["daily_api_cap"] - used),
                    "profile": {
                        "creators": POLICY["creators_per_cycle"],
                        "posts": POLICY["posts_per_creator"],
                        "batch_size": POLICY["batch_size"],
                        "backfill_known": True,
                        "continue_known": True,
                        **(
                            {"training_method": "colab", "baseline_metrics": state["best_metrics"]}
                            if state.get("learner") == "phobert"
                            else {}
                        ),
                        "max_posts": min(
                            POLICY["posts_per_cycle"],
                            (POLICY["daily_api_cap"] - used) * POLICY["batch_size"],
                        ),
                    },
                    "variant": len(state["cycles"]) + 1,
                }
                state["cycles"].append(active)
            root = training_root / "autolearn" / active["name"]
            root.mkdir(parents=True, exist_ok=True)
            status("campaign_running", active_campaign=active["name"])
            with ThreadPoolExecutor(max_workers=1) as executor:
                pending = executor.submit(
                    command,
                    cycle_args(training_root, state, active),
                    root / "supervisor.log",
                    12 * 3600,
                    stop,
                    root,
                )
                while not pending.done():
                    campaign = read(root / "campaign.json", {})
                    try:
                        used = daily_reservations(training_root, time.time())
                    except (sqlite3.Error, OSError):
                        used = state.get("daily_api_used", 0)
                    status(
                        "campaign_running",
                        active_stage=campaign.get("stage"),
                        daily_api_used=used,
                    )
                    time.sleep(5)
                try:
                    code = pending.result()
                except Exception as exc:
                    code = 1
                    active["error_type"] = type(exc).__name__
            if stop.exists():
                active["state"] = "stopped"
                break
            success = finish_cycle(training_root, state, active, code)
            if not success:
                # Preserve same campaign/journal for diagnosis; never reset its reservations.
                status("needs_attention", error_type=active.get("error_type"))
                while not stop.exists():
                    time.sleep(30)
                    status("needs_attention", error_type=active.get("error_type"))
                break
            status("cycle_finished", next_cycle_at=time.time() + POLICY["interval_seconds"])
            if active.get("profile", {}).get("saved_requests"):
                break
        state.update(state="stopped", stage="stopped", heartbeat_at=time.time())
        write(state_path, state)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "status", "stop", "switch-phobert"])
    args = parser.parse_args()
    root = Path(os.environ["LOCALAPPDATA"]) / "kol-phobert"
    output = root / "continual/main"
    if args.action == "switch-phobert":
        switch_phobert(root, output)
        print("Switched to PhoBERT Colab; raw/journals and SVC baseline retained.")
        return 0
    if args.action == "status":
        print(json.dumps(read(output / "state.json", {}), indent=2))
        return 0
    if args.action == "stop":
        output.mkdir(parents=True, exist_ok=True)
        (output / "stop.request").touch()
        return 0
    return supervise(root, output)


if __name__ == "__main__":
    raise SystemExit(main())
