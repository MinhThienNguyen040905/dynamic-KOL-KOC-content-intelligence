"""Read-only local monitor for the independent autonomous training campaign."""

import argparse
import json
import os
import re
import sqlite3
import time
from collections import Counter
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

from kol.annotation_budget import http_reservations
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


def stage_timings(events, now):
    stages = {
        "selecting_creators",
        "crawling",
        "labeling",
        "building_dataset",
        "training_colab",
        "training_lexical",
        "training_hierarchy",
    }
    totals = {}
    for index, event in enumerate(events):
        if event.get("stage") not in stages or not isinstance(event.get("at"), (int, float)):
            continue
        end = events[index + 1].get("at", now) if index + 1 < len(events) else now
        totals[event["stage"]] = totals.get(event["stage"], 0) + max(0, end - event["at"])
    return {k: round(v) for k, v in totals.items()}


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
                "batch_size",
                "posts_per_cycle",
                "creators_per_cycle",
                "posts_per_creator",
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
    recovery_agent = read_json(workspace / "continual/recovery-watch/agent.json", {})
    if state.get("state") == "needs_attention" and recovery_agent.get("campaign") == root.name:
        if recovery_agent.get("status") == "running":
            warnings.append("Codex đang chẩn đoán và xử lý lỗi training.")
        elif recovery_agent.get("status") == "resuming":
            warnings.append(
                "Watcher đã khởi động lại controller local; đang chờ xác nhận tiến triển."
            )
        elif recovery_agent.get("status") in {"finished", "blocked", "failed", "launch_failed"}:
            warnings.append(
                "Codex đã kiểm tra nhưng lượt train vẫn cần xử lý. Xem kết quả trong recovery-watch hoặc yêu cầu agent kiểm tra lại."
            )
    annotation = {}
    error_note = None
    if (
        state.get("state") == "needs_attention"
        and state.get("error_type") == "CampaignDeadlineExceeded"
    ):
        error_note = (
            "Lượt học đã hết thời gian được cấp. Nhãn và dữ liệu đã lưu vẫn được giữ để tiếp tục."
        )
    if (
        state.get("state") == "needs_attention"
        and state.get("error_type") == "CampaignDiskSpaceError"
    ):
        error_note = "Ổ lưu training vẫn chưa đủ 12 GiB trống sau khi nén checkpoint đã hoàn tất. Cần bổ sung dung lượng để tiếp tục."
    if state.get("state") == "needs_attention" and state.get("error_type") == "OperationalError":
        detail = {
            "sqlite_busy": "Tạm thời không lấy được khóa ghi journal SQLite.",
            "sqlite_full": "Không đủ dung lượng để ghi journal SQLite.",
            "sqlite_io": "Lỗi đọc hoặc ghi journal SQLite.",
            "sqlite_readonly": "Journal SQLite không cho phép ghi.",
        }.get(state.get("error_reason"), "Lỗi thao tác với journal SQLite; chưa xác định chi tiết.")
        error_note = detail + " Các nhãn đã lưu và reservation được giữ nguyên."
    ledger = root / "teacher.sqlite3"
    if ledger.exists():
        try:
            with closing(
                sqlite3.connect(ledger.as_uri() + "?mode=ro", uri=True, timeout=0.2)
            ) as connection:
                connection.execute("PRAGMA query_only=ON")
                for number, reserved, proposals, errors in connection.execute(
                    "SELECT round,count(*),sum(proposal IS NOT NULL),sum(error IS NOT NULL) FROM calls GROUP BY round"
                ):
                    annotation[number] = dict(
                        reserved=reserved, proposals=proposals or 0, errors=errors or 0
                    )
                    annotation[number]["http_requests"] = http_reservations(
                        connection, round_number=number
                    )
                if (
                    state.get("state") == "needs_attention"
                    and connection.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name='batches'"
                    ).fetchone()
                ):
                    failed = connection.execute(
                        "SELECT error,reserved_at FROM batches ORDER BY reserved_at DESC LIMIT 1"
                    ).fetchone()
                    if (
                        failed
                        and failed[0] == "beeknoee_connection_failed_no_retry"
                        and abs(state.get("heartbeat_at", now) - failed[1]) <= 300
                    ):
                        error_note = "Kết nối API gán nhãn bị gián đoạn. Kết quả đã lưu được giữ nguyên; cần kiểm tra kết nối rồi tiếp tục phần chưa gửi."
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
        if (
            state.get("state") == "needs_attention"
            and number == state.get("round")
            and training.get("state") == "needs_attention"
            and abs(state.get("heartbeat_at", 0) - training.get("heartbeat_at", 0)) <= 300
        ):
            transport_error = training.get("error_type")
            if transport_error in {
                "ConnectTimeout",
                "ConnectionError",
                "ReadTimeout",
                "ConnectError",
                "SSLError",
                "Timeout",
                "ProxyError",
                "ChunkedEncodingError",
            }:
                sent, total = training.get("uploaded_bytes", 0), training.get("bundle_bytes", 0)
                uploading = (
                    isinstance(sent, (int, float))
                    and isinstance(total, (int, float))
                    and 0 <= sent < total
                )
                step = (
                    f"tải gói lên Colab ({100 * sent / total:.0f}%)"
                    if uploading
                    else "kết nối hoặc đồng bộ với Colab"
                )
                restored, restore_total = (
                    training.get("restored_bytes", 0),
                    training.get("restore_bytes", 0),
                )
                if (
                    isinstance(restore_total, (int, float))
                    and restore_total > 0
                    and isinstance(restored, (int, float))
                    and 0 <= restored < restore_total
                ):
                    step = f"khôi phục checkpoint lên Colab ({100 * restored / restore_total:.0f}%)"
                kind = (
                    "Kết nối TLS tới Colab bị lỗi"
                    if transport_error == "SSLError"
                    else "Kết nối Colab gián đoạn/hết thời gian chờ"
                )
                error_note = f"{kind} khi {step}. Tiến trình đã dừng; checkpoint đã lưu trên máy được giữ nguyên."
                if training.get("error_code") == "tls_certificate":
                    error_note += (
                        " Xác minh chứng chỉ thất bại; cần kiểm tra chứng chỉ hoặc proxy mạng."
                    )
            elif transport_error:
                phases = {
                    "creating_runtime": "cấp runtime",
                    "preparing_remote": "chuẩn bị môi trường",
                    "uploading_bundle": "tải gói training lên",
                    "restoring_checkpoint": "khôi phục checkpoint",
                    "monitoring": "theo dõi/đồng bộ training",
                    "cleaning_up": "thu hồi runtime",
                }
                step = phases.get(training.get("failed_phase"), "điều phối training")
                error_note = f"Colab dừng ở bước {step}. Cần kiểm tra log controller; checkpoint đã lưu trên máy được giữ nguyên."
                code = training.get("error_code", "")
                if isinstance(code, str) and re.fullmatch(
                    r"(?:api|mcp|proxy)_http_[1-5]\d\d", code
                ):
                    http_status = code.rsplit("_", 1)[-1]
                    reason = (
                        "Colab giới hạn tần suất gọi"
                        if http_status == "429"
                        else "Dịch vụ Colab trả lỗi"
                    )
                    error_note = f"{reason} (HTTP {http_status}) ở bước {step}. Checkpoint đã lưu trên máy được giữ nguyên."
                elif code == "runtime_creation_rejected":
                    error_note = (
                        "Colab từ chối tạo runtime GPU. Chưa bắt đầu huấn luyện trên runtime này."
                    )
                    if training.get("operation_reason") == "QUOTA_EXCEEDED_USAGE_TIME":
                        error_note = "Colab đã hết hạn mức thời gian sử dụng GPU của tài khoản. Cần chờ Colab cấp lại hạn mức."
                    provider_status = training.get("operation_status_code")
                    if type(provider_status) is int and 1 <= provider_status <= 16:
                        reason = {
                            7: "PERMISSION_DENIED",
                            8: "RESOURCE_EXHAUSTED",
                            9: "FAILED_PRECONDITION",
                            14: "UNAVAILABLE",
                        }.get(provider_status)
                        error_note += f" Mã operation Colab {provider_status}"
                        error_note += f" ({reason})." if reason else "."
                    attempts = training.get("attempts") or []
                    maximum = training.get("max_runtimes")
                    if isinstance(maximum, int) and maximum > 0:
                        error_note += f" Đã dùng {len(attempts)}/{maximum} lượt cấp runtime."
                        if len(attempts) >= maximum:
                            error_note += " Đã hết lượt cấp runtime của phiên training."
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
                "restore_bytes",
                "restored_bytes",
                "network_reconnects",
                "sync_failures",
                "last_sync_error",
                "error_type",
                "error_code",
                "operation_status_code",
                "operation_reason",
                "failed_phase",
            )
            if k in training
        }
        safe_training["gpu"] = (training.get("hardware") or {}).get("gpu")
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
                "batch": {
                    k: v
                    for k, v in read_json(folder / "batch-progress.json", {}).items()
                    if k
                    in {
                        "http_requests",
                        "batch_size",
                        "last_batch_items",
                        "pending_this_process",
                        "elapsed_seconds",
                    }
                },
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
                        "crawl_limit": c.get(
                            "crawl_limit", state.get("identity", {}).get("posts_per_creator")
                        ),
                        "history_records": c.get("history_records", 0),
                        "raw_records": count_rows(
                            folder / "raw" / f"creator-{index:02}" / "content.jsonl"
                        ),
                        "url": c.get("url")
                        if source_platform(c.get("url", ""))
                        and "?" not in c.get("url", "")
                        and "#" not in c.get("url", "")
                        else None,
                    }
                    for index, c in enumerate(creators)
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
    timings = stage_timings(events, now)
    label_eta = None
    current_round = next((r for r in rounds if r["number"] == state.get("round")), {})
    completed_labels = sum(
        current_round.get("annotation", {}).get(k, 0) for k in ("proposals", "errors")
    )
    if state.get("stage") == "labeling" and completed_labels > 0:
        remaining = max(0, (current_round.get("new_contents") or 0) - completed_labels)
        started = max((e["at"] for e in events if e.get("stage") == "labeling"), default=now)
        label_eta = round(max(0, now - started) / completed_labels * remaining)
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
    hierarchy = {}
    is_phobert = supervisor.get("learner") == "phobert"
    hierarchy_registry = read_json(
        workspace / ("hierarchy/phobert-latest.json" if is_phobert else "hierarchy/best.json"), {}
    )
    hierarchy_metrics = Path(hierarchy_registry.get("metrics", ""))
    if hierarchy_metrics.name == "metrics.json" and hierarchy_metrics.resolve().is_relative_to(
        workspace.resolve()
    ):
        report = read_json(hierarchy_metrics, {})
        if is_phobert:
            report = report.get("hierarchy", {})
        config = read_json(hierarchy_metrics.parent / "best-model/config.json", {})
        hierarchy = {
            k: report.get(k)
            for k in (
                "trained_broad_nodes",
                "trained_child_nodes",
                "untrained_child_nodes",
                "total_taxonomy_nodes",
                "depth_coverage",
                "min_samples",
                "deployed",
                "child_quality_gate_passed",
                "child_training_policy",
            )
        }
        hierarchy["taxonomy_version"] = config.get("taxonomy", {}).get("version")
        hierarchy["dev_children"] = {
            k: report.get("dev", {}).get("children", {}).get(k)
            for k in ("micro_f1", "precision", "recall", "macro_f1_all_labels")
        }
        hierarchy["currently_training"] = state.get("stage") == "training_hierarchy"
        hierarchy["raw_candidate_dev_micro_f1"] = (
            (report.get("raw_best_candidate") or {})
            .get("dev", {})
            .get("children", {})
            .get("micro_f1")
        )
    hierarchy["learner"] = "PhoBERT" if is_phobert else "TF-IDF/SVC"
    bootstrap_training = None
    if supervisor.get("stage") == "training_colab_bootstrap":
        directory = supervisor.get("phobert_bootstrap", {}).get("directory", "phobert-bootstrap")
        base = workspace / "continual/main"
        folder = base / directory
        report = (
            read_json(folder / "training/run.json", {})
            if folder.resolve().is_relative_to(base.resolve())
            else {}
        )
        bootstrap_training = {
            k: report[k]
            for k in (
                "state",
                "phase",
                "remote_phase",
                "heartbeat_at",
                "epoch",
                "dev_micro_f1",
                "uploaded_bytes",
                "bundle_bytes",
                "restore_bytes",
                "restored_bytes",
                "network_reconnects",
                "cleanup_confirmed",
                "error_type",
            )
            if k in report
        }
        bootstrap_training["gpu"] = (report.get("hardware") or {}).get("gpu")
        bootstrap_training["broad_frozen"] = supervisor.get("phobert_bootstrap", {}).get(
            "broad_frozen", False
        )
    return {
        "campaign": root.name,
        "watched_campaign": watched_campaign,
        "supervisor": safe_supervisor,
        "bootstrap_training": bootstrap_training,
        "observed_at": now,
        "state": state.get("state", "unknown"),
        "stage": state.get("stage"),
        "round": state.get("round"),
        "stop_reason": state.get("stop_reason"),
        "error_type": state.get("error_type"),
        "error_note": error_note,
        "heartbeat_age_seconds": age,
        "best_dev_micro_f1": state.get("best_dev_micro_f1"),
        "baseline_dev_micro_f1": 0.604982206405694,
        "limits": {
            k: state.get("identity", {}).get(k)
            for k in (
                "rounds",
                "creators",
                "posts_per_creator",
                "max_posts",
                "api_cap",
                "epochs",
                "batch_size",
            )
        },
        "totals": {
            "raw": sum(r["raw"] for r in rounds),
            **{
                k: sum(v[k] for v in annotation.values())
                for k in ("reserved", "proposals", "errors", "http_requests")
            },
        },
        "rounds": rounds,
        "events": events,
        "stage_seconds": timings,
        "label_eta_seconds": label_eta,
        "experiments": experiments,
        "platform_probes": probes,
        "hierarchy": hierarchy,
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
