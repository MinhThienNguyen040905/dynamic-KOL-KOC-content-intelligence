"""Read-only local monitor for the independent autonomous training campaign."""

import argparse
import json
import os
import re
import sqlite3
import time
from collections import Counter
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

from kol.source_pool import source_platform

STATIC = Path(__file__).parent / "static"
STAGES = [
    "selecting_creators",
    "crawling",
    "labeling",
    "building_dataset",
    "training_colab",
    "finished",
]


def read_json(path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return default


def count_rows(path):
    try:
        with path.open(encoding="utf-8-sig") as stream:
            return sum(bool(line.strip()) for line in stream)
    except OSError:
        return 0


def platform_counts(folder):
    counts = Counter()
    for path in folder.glob("raw/*/content.jsonl"):
        try:
            with path.open(encoding="utf-8-sig") as stream:
                for line in stream:
                    try:
                        platform = json.loads(line).get("source", "unknown")
                        counts[
                            platform
                            if platform in {"youtube", "tiktok", "facebook", "instagram"}
                            else "unknown"
                        ] += 1
                    except ValueError:
                        continue
        except OSError:
            continue
    return dict(counts)


def snapshot(root):
    now = time.time()
    watched_campaign = root.name
    workspace = root.parent.parent
    supervisor = read_json(workspace / "continual/main/state.json", {})
    active_name = supervisor.get("active_campaign", "")
    if re.fullmatch(r"kol-continuous-[0-9]{8}-[0-9]{3}", active_name):
        active = workspace / "autolearn" / active_name
        if (active / "campaign.json").exists():
            root = active
    best_path = Path(supervisor.get("best_metrics", ""))
    best_report = {}
    if best_path.name == "metrics.json" and best_path.resolve().is_relative_to(workspace.resolve()):
        best_report = read_json(best_path, {})
    safe_supervisor = {
        k: supervisor[k]
        for k in (
            "state",
            "stage",
            "heartbeat_at",
            "daily_api_used",
            "next_cycle_at",
            "active_campaign",
            "active_stage",
            "error_type",
        )
        if k in supervisor
    }
    if supervisor:
        safe_supervisor["policy"] = {
            k: supervisor.get("policy", {}).get(k)
            for k in (
                "daily_api_cap",
                "daily_cycles",
                "interval_seconds",
                "training_method",
                "gpu_enabled",
            )
        }
        safe_supervisor["best_dev_micro_f1"] = (best_report.get("dev") or {}).get("micro_f1")
        safe_supervisor["best_dev_macro_f1"] = (best_report.get("dev") or {}).get(
            "macro_f1_all_labels"
        )
    state = read_json(root / "campaign.json", {})
    warnings = []
    if not state:
        warnings.append("Chưa đọc được trạng thái campaign.")
    annotation = {}
    ledger = root / "teacher.sqlite3"
    if ledger.exists():
        try:
            with sqlite3.connect(ledger.as_uri() + "?mode=ro", uri=True, timeout=0.2) as connection:
                connection.execute("PRAGMA query_only=ON")
                for number, reserved, proposals, errors in connection.execute(
                    "SELECT round,count(*),sum(proposal IS NOT NULL),sum(error IS NOT NULL) FROM calls GROUP BY round"
                ):
                    annotation[number] = dict(
                        reserved=reserved, proposals=proposals or 0, errors=errors or 0
                    )
        except sqlite3.Error:
            warnings.append("Journal gán nhãn đang bận; số liệu sẽ cập nhật lại.")
    rounds = []
    active_heartbeat = state.get("heartbeat_at")
    if supervisor.get("active_campaign") == root.name:
        active_heartbeat = max(active_heartbeat or 0, supervisor.get("heartbeat_at", 0))
    for item in state.get("rounds", []):
        number = item["number"]
        folder = root / f"round-{number:02}"
        training = read_json(folder / "training/run.json", {})
        manifest = read_json(folder / "dataset/manifest.json", {})
        history = read_json(folder / "training/artifacts/history.json", [])
        creators = read_json(folder / "selected-creators.json", [])
        raw = sum(count_rows(p) for p in folder.glob("raw/*/content.jsonl"))
        if number == state.get("round"):
            active_heartbeat = max(active_heartbeat or 0, training.get("heartbeat_at", 0)) or None
        safe_training = {
            k: training[k]
            for k in (
                "state",
                "phase",
                "remote_phase",
                "heartbeat_at",
                "epoch",
                "best_epoch",
                "dev_micro_f1",
                "test_micro_f1",
                "cleanup_confirmed",
                "uploaded_bytes",
                "bundle_bytes",
                "sync_failures",
                "last_sync_error",
                "error_type",
            )
            if k in training
        }
        safe_training["gpu"] = training.get("hardware", {}).get("gpu")
        rounds.append(
            {
                "number": number,
                "done": bool(item.get("done")),
                "improved": item.get("improved"),
                "raw": raw,
                "platform_counts": platform_counts(folder),
                "source_results": [
                    {k: x[k] for k in ("platform", "state", "records") if k in x}
                    for x in read_json(folder / "source-results.json", [])
                ],
                "platform_diagnostics": [
                    {k: x[k] for k in ("platform", "state", "reason", "retry_after") if k in x}
                    for x in read_json(folder / "platform-discovery.json", [])
                ],
                "new_contents": item.get("new_contents"),
                "usable_proposals": item.get("usable_new_labels"),
                "annotation": annotation.get(number, {"reserved": 0, "proposals": 0, "errors": 0}),
                "dataset": {s: v.get("count", 0) for s, v in manifest.get("splits", {}).items()},
                "training": safe_training,
                "history": [
                    {
                        k: h[k]
                        for k in ("epoch", "train_loss", "dev_loss", "dev_micro_f1", "accepted")
                        if k in h
                    }
                    for h in history
                ],
                "creators": [
                    {
                        "name": str(c.get("display_name") or c.get("creator_id") or "Creator"),
                        "topic": c.get("topic"),
                        "platform": source_platform(c.get("url", "")),
                        "url": c.get("url")
                        if source_platform(c.get("url", ""))
                        and "?" not in c.get("url", "")
                        and "#" not in c.get("url", "")
                        else None,
                    }
                    for c in creators
                ],
            }
        )
    events = []
    try:
        with (root / "events.jsonl").open("rb") as stream:
            stream.seek(0, 2)
            stream.seek(max(0, stream.tell() - 32768))
            lines = stream.read().decode("utf-8", errors="replace").splitlines()
        for line in lines[-25:]:
            try:
                event = json.loads(line)
                events.append(
                    {
                        k: event[k]
                        for k in (
                            "stage",
                            "at",
                            "round",
                            "new_contents",
                            "selected_creators",
                            "error_type",
                            "stop_reason",
                            "improved",
                        )
                        if k in event
                    }
                )
            except ValueError:
                pass
    except OSError:
        pass
    age = max(0, now - active_heartbeat) if active_heartbeat else None
    if state.get("state") == "running" and age is not None and age > 180:
        warnings.append(
            "Heartbeat đã cũ. Chưa thể xác nhận tiến trình còn hoạt động; xem trạng thái đồng bộ."
        )
    current_training = next(
        (r["training"] for r in rounds if r["number"] == state.get("round")), {}
    )
    if current_training.get("phase") == "sync_retry":
        warnings.append(
            "Controller đang thử đồng bộ artifact lại. Chưa xác nhận checkpoint mới đã tải đủ."
        )
    experiments = []
    dataset_digests = {
        read_json(path, {}).get("dataset_digest")
        for path in root.glob("round-*/dataset/manifest.json")
    } - {None}
    folders = sorted((workspace / "improvements").glob("lexical-*"))[-20:] + sorted(
        root.glob("round-*/lexical")
    )
    for folder in folders:
        config = read_json(folder / "run-config.json", {})
        if config.get("dataset_digest") not in dataset_digests:
            continue
        report = read_json(folder / "metrics.json", {})
        progress = read_json(folder / "status.json", {})
        experiments.append(
            {
                "name": folder.name,
                "method": config.get("policy"),
                "state": progress.get("state", "unknown"),
                "candidate": progress.get("candidate"),
                "selected": report.get("selected"),
                "dev_micro_f1": (report.get("dev") or {}).get("micro_f1"),
                "test_micro_f1": (report.get("test") or {}).get("micro_f1"),
                "dev_macro_f1": (report.get("dev") or {}).get("macro_f1_all_labels"),
                "test_macro_f1": (report.get("test") or {}).get("macro_f1_all_labels"),
                "deployed": bool(report.get("deployed", False)),
            }
        )
    probes = []
    for platform in ("tiktok", "facebook", "instagram"):
        manifests = sorted(
            (workspace / "platform-probes").glob(f"*/{platform}/manifest.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if manifests:
            report = read_json(manifests[0], {})
            probes.append(
                {
                    "platform": platform,
                    "state": report.get("status"),
                    "records": report.get("content_count", 0),
                    "error_type": (
                        (report.get("errors") or [{}])[0].get("reason", "").split(":")[0]
                    ),
                    "observed_at": manifests[0].stat().st_mtime,
                }
            )
    return {
        "campaign": root.name,
        "watched_campaign": watched_campaign,
        "supervisor": safe_supervisor,
        "observed_at": now,
        "state": state.get("state", "unknown"),
        "stage": state.get("stage"),
        "round": state.get("round"),
        "stop_reason": state.get("stop_reason"),
        "error_type": state.get("error_type"),
        "heartbeat_age_seconds": age,
        "best_dev_micro_f1": state.get("best_dev_micro_f1"),
        "baseline_dev_micro_f1": 0.604982206405694,
        "limits": {
            k: state.get("identity", {}).get(k)
            for k in ("rounds", "creators", "posts_per_creator", "max_posts", "api_cap", "epochs")
        },
        "totals": {
            "raw": sum(r["raw"] for r in rounds),
            **{
                k: sum(v[k] for v in annotation.values())
                for k in ("reserved", "proposals", "errors")
            },
        },
        "rounds": rounds,
        "events": events,
        "experiments": experiments,
        "platform_probes": probes,
        "warnings": warnings,
        "evaluation_note": "Điểm so với nhãn AI, chưa phải ground truth. Ứng viên chưa tự triển khai.",
    }


def create_app(root):
    app = FastAPI(title="Theo dõi huấn luyện", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'"
        )
        return response

    @app.get("/")
    def page():
        return FileResponse(STATIC / "training.html")

    @app.get("/training.js")
    def script():
        return FileResponse(STATIC / "training.js", media_type="application/javascript")

    @app.get("/api/status")
    def status():
        return JSONResponse(snapshot(root))

    return app


def main():
    import uvicorn

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", default="kol-autolearn-20261220")
    parser.add_argument("--port", type=int, default=8767)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9-]{2,60}", args.campaign) or not 1024 <= args.port <= 65535:
        parser.error("Invalid campaign or port")
    root = Path(os.environ["LOCALAPPDATA"]) / "kol-phobert/autolearn" / args.campaign
    uvicorn.run(create_app(root), host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
