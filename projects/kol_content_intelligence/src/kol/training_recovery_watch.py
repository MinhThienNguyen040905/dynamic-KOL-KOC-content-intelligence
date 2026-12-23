"""Local event-driven Codex recovery for the independent training supervisor."""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from kol.autotrain import ROOT, campaign_deadline, child_alive
from kol.colab_training import GPU_SPEC, run_lock, write
from kol.continual_training import read
from kol.multimodal import digest

INTERVAL = 30
STALE_SECONDS = 180
MAX_ATTEMPTS = 3


def incident(supervisor, campaign, now, stopped=False):
    if stopped or supervisor.get("state") != "running":
        return None
    name = supervisor.get("active_campaign")
    if not name:
        return None
    error = supervisor.get("error_type") or campaign.get("error_type")
    stage = campaign.get("stage") or supervisor.get("active_stage")
    if supervisor.get("stage") == "needs_attention" or campaign.get("state") == "needs_attention":
        return {
            "campaign": name,
            "stage": stage,
            "error": error or "UnknownError",
            "observed_failure_at": campaign.get("heartbeat_at"),
        }
    heartbeat = supervisor.get("heartbeat_at")
    if (
        supervisor.get("stage") == "campaign_running"
        and heartbeat
        and now - heartbeat > STALE_SECONDS
    ):
        return {
            "campaign": name,
            "stage": stage,
            "error": "SupervisorHeartbeatStale",
            "observed_failure_at": heartbeat,
        }
    return None


def read_incident(root):
    supervisor_dir = root / "continual/main"
    state = read(supervisor_dir / "state.json", {})
    name = state.get("active_campaign")
    campaign = read(root / "autolearn" / name / "campaign.json", {}) if name else {}
    return incident(state, campaign, time.time(), (supervisor_dir / "stop.request").exists())


def failure_training_run(root, failure):
    """Associate a controller failure with its current training run, not an older campaign run."""
    name = failure["campaign"]
    if not re.fullmatch(r"kol-continuous-\d{8}-\d{3}", name):
        return {}
    campaign = root / "autolearn" / name
    state = read(campaign / "campaign.json", {})
    run = read(campaign / f"round-{state.get('round', 1):02}" / "training/run.json", {})
    failed_at = failure.get("observed_failure_at")
    heartbeat = run.get("heartbeat_at")
    created = run.get("created_at")
    if (
        run.get("state") == "needs_attention"
        and run.get("run_id")
        and all(isinstance(value, (int, float)) for value in (failed_at, heartbeat, created))
        and created <= failed_at
        and abs(failed_at - heartbeat) <= 300
    ):
        return run
    return {}


def verified_replacement_available(run, probe, now):
    """A fresh authenticated probe may justify the remaining existing replacement."""
    attempts = run.get("attempts") or []
    checks = probe.get("checks", {})
    return bool(
        run.get("state") == "needs_attention"
        and (
            is_creation_failure(run)
            or (
                run.get("error_type") == "SSLError"
                and run.get("error_code") in {"tls_error", "tls_eof"}
                and run.get("failed_phase") == "uploading_bundle"
            )
        )
        and 0 < len(attempts) < run["max_runtimes"]
        and now < run["started_at"] + run["max_hours"] * 3600
        and probe.get("state") == "connected"
        and all(a["runtime"] not in checks["runtimes"]["runtime_names"] for a in attempts)
        and any(
            s.get("eligible") and s.get("key") == GPU_SPEC for s in checks["runtimespecs"]["specs"]
        )
    )


def is_creation_failure(run):
    """Only recover a runtime allocation that failed before remote preparation."""
    attempts = run.get("attempts") or []
    return bool(
        run.get("state") == "needs_attention"
        and run.get("error_type") in {"RuntimeError", "ColabCreationError"}
        and run.get("operation_reason") != "QUOTA_EXCEEDED_USAGE_TIME"
        and run.get("failed_phase") == "creating_runtime"
        and run.get("error_code")
        in {
            "controller_error",  # Older controllers grouped creation errors under this code.
            "runtime_not_eligible",
            "runtime_creation_invalid_operation",
            "runtime_creation_rejected",
        }
        and attempts
        and not attempts[-1].get("prepared")
        and run.get("uploaded_bytes") == 0
        and run.get("hardware") is None
        and run.get("remote_phase") is None
        and not run.get("transfer_test")
    )


def local_probe(report_folder):
    """Use the existing host OAuth controller; expose only its allowlisted probe report."""
    try:
        result = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-File",
                str(ROOT / "scripts/colab-control.ps1"),
                "-Command",
                "probe",
            ],
            cwd=ROOT,
            capture_output=True,
            timeout=120,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        report = json.loads(result.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        report = {"state": "probe_failed"}
    write(report_folder / "host-colab-probe.json", report)
    return report


def local_upload_probe(root, training, report_folder):
    try:
        result = subprocess.run(
            [
                str(root.parent / "kol-colab-control/venv/Scripts/python.exe"),
                str(ROOT / "scripts/colab-training.py"),
                "probe-upload",
                "--output",
                str(training),
            ],
            cwd=ROOT,
            capture_output=True,
            timeout=180,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        proof = json.loads(result.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        proof = {"verified": False}
    write(report_folder / "host-upload-probe.json", proof)
    return proof


def host_colab_recovery(root, report_folder, failure):
    name = failure["campaign"]
    if not re.fullmatch(r"kol-continuous-\d{8}-\d{3}", name):
        return False
    campaign_dir = root / "autolearn" / name
    campaign_path = campaign_dir / "campaign.json"
    campaign = read(campaign_path, {})
    training = campaign_dir / f"round-{campaign.get('round', 1):02}" / "training"
    run_path = training / "run.json"
    run = read(run_path, {})
    if run.get("state") != "needs_attention" or not (
        run.get("error_type") == "SSLError" or is_creation_failure(run)
    ):
        return False
    probe = local_probe(report_folder)
    output = root / "continual/main"
    state_path = output / "state.json"
    stop = output / "stop.request"
    if (
        read_incident(root) != failure
        or any(p.exists() for p in (stop, campaign_dir / "stop.request", training / "stop.request"))
        or time.time() + 60 >= campaign_deadline(campaign)
        or time.time() + 60 >= run["started_at"] + run["max_hours"] * 3600
    ):
        return False
    for marker in (
        campaign_dir / "supervisor.process.json",
        training.parent / "training.process.json",
    ):
        process = read(marker, {})
        if process and child_alive(process):
            return False
    replacement = verified_replacement_available(run, probe, time.time())
    serial_proof = {}
    if not replacement:
        if (
            probe.get("state") != "connected"
            or run.get("error_code") not in {"tls_error", "tls_eof"}
            or run.get("failed_phase") != "uploading_bundle"
            or run.get("serial_probe_recovery")
            or run["attempts"][-1]["runtime"] not in probe["checks"]["runtimes"]["runtime_names"]
        ):
            return False
        serial_proof = local_upload_probe(root, training, report_folder)
        if (
            not serial_proof.get("verified")
            or serial_proof.get("run_id") != run["run_id"]
            or serial_proof.get("runtime") != run["attempts"][-1]["runtime"]
        ):
            return False
    if read_incident(root) != failure or any(
        p.exists() for p in (stop, campaign_dir / "stop.request", training / "stop.request")
    ):
        return False
    stop.touch()
    for _ in range(50):
        if read(state_path, {}).get("state") == "stopped":
            break
        time.sleep(1)
    else:
        return False
    with run_lock(output), run_lock(campaign_dir), run_lock(training):
        state = read(state_path)
        cycle = state["cycles"][-1]
        if cycle["name"] != name or cycle["state"] != "needs_attention" or read(run_path) != run:
            return False
        if (
            time.time() >= run["started_at"] + run["max_hours"] * 3600
            or (replacement and not verified_replacement_available(run, probe, time.time()))
            or (not replacement and time.time() - serial_proof["at"] > 180)
        ):
            return False
        audit = campaign_dir / "recovery-audits" / f"local-colab-resume-{int(time.time())}.json"
        write(
            audit,
            {
                "previous_state": state,
                "previous_run": run,
                "probe": probe,
                "serial_verification": serial_proof,
                "at": time.time(),
            },
        )
        if replacement:
            run.update(
                cleanup_confirmed=True,
                cleanup_reason="observed_absent",
                cleanup_checked_at=time.time(),
            )
        else:
            run.update(upload_parallelism=1, serial_probe_recovery=str(audit))
        write(run_path, run)
        cycle["state"] = "stopped"
        cycle.pop("error_type", None)
        state.pop("error_type", None)
        state.setdefault("recovery_history", []).append(
            {"at": time.time(), "campaign": name, "audit": str(audit)}
        )
        write(state_path, state)
    result = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-File",
            str(ROOT / "scripts/continual-training.ps1"),
            "-Action",
            "run",
            "-Detached",
        ],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=30,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return result.returncode == 0


def fresh_host_recovery(root, report_folder, failure):
    """Load the current recovery code in a host process, including edits by the agent."""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "kol.training_recovery_watch", "--host-event", digest(failure)],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=480,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        write(
            report_folder / "host-recovery-status.json",
            {"exit_code": result.returncode, "at": time.time()},
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def retry_host(root, folder, report_folder, failure, attempts, record):
    if read_incident(root) != failure:
        return False
    if record.get("host_retry_at"):
        # Before creation failures were supported the host returned before probing.
        # Revisit that blocked incident once with the new recovery path.
        campaign = root / "autolearn" / failure["campaign"]
        campaign_state = read(campaign / "campaign.json", {})
        run = read(
            campaign / f"round-{campaign_state.get('round', 1):02}" / "training/run.json", {}
        )
        if (
            record.get("creation_host_retry_at")
            or (report_folder / "host-colab-probe.json").exists()
            or not is_creation_failure(run)
        ):
            return False
        record["creation_host_retry_at"] = time.time()
    record.update(host_retry_at=time.time(), status="running")
    write(folder / "attempts.json", attempts)
    write(folder / "agent.json", record)
    resumed = fresh_host_recovery(root, report_folder, failure)
    record.update(status="resuming" if resumed else "blocked", host_retry_finished_at=time.time())
    write(folder / "attempts.json", attempts)
    write(folder / "agent.json", record)
    return resumed


def repair(root, folder, executable, failure, attempts):
    event = digest(failure)
    key = (failure["campaign"], failure["error"])
    previous = next((a for a in attempts if a["event"] == event), None)
    if previous:
        if previous.get("status") == "blocked":
            retry_host(root, folder, folder / event[:16], failure, attempts, previous)
        return
    if read_incident(root) != failure:
        return
    run = failure_training_run(root, failure)
    run_id = run.get("run_id")
    prior_attempts = [a for a in attempts if (a["campaign"], a["error"]) == key]
    if run_id:
        # Historical records predate run IDs; count them if they occurred in this run.
        prior_attempts = [
            a
            for a in prior_attempts
            if a.get("training_run_id") == run_id
            or (
                not a.get("training_run_id")
                and isinstance(a.get("observed_failure_at"), (int, float))
                and a["observed_failure_at"] >= run["created_at"]
            )
        ]
    if len(prior_attempts) >= MAX_ATTEMPTS:
        return

    report_folder = folder / event[:16]
    report_folder.mkdir(exist_ok=True)
    marker = folder / "agent.json"
    record = {**failure, "event": event, "status": "running", "started_at": time.time()}
    if run_id:
        record["training_run_id"] = run_id
    attempts.append(record)
    write(folder / "attempts.json", attempts)
    write(marker, record)
    try:
        resumed = fresh_host_recovery(root, report_folder, failure)
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        record["host_recovery_error"] = type(exc).__name__
        resumed = False
    if resumed:
        record.update(
            status="resuming",
            finished_at=time.time(),
            result=str(report_folder / "host-colab-probe.json"),
        )
        write(folder / "attempts.json", attempts)
        write(marker, record)
        return
    prompt = f"""Người dùng đã ủy quyền agent local tự chẩn đoán và sửa lỗi training PhoBERT.
Sự cố được watcher quan sát: {json.dumps(failure, ensure_ascii=False)}.
Nếu tệp {report_folder / "host-colab-probe.json"} tồn tại, dùng kết quả probe do controller host ghi để kiểm tra Colab.
Đọc AGENTS.md, docs/PROJECT_CONTEXT.md, kiểm tra Git và trạng thái supervisor/campaign/run/log/journal hiện tại.
Nếu lỗi đã được xử lý hoặc người dùng đã stop, kết thúc mà không thay đổi gì.
Nếu lỗi còn tồn tại, xác định nguyên nhân bằng bằng chứng, sửa code hoặc khôi phục an toàn trong phạm vi training,
kiểm thử liên quan, ghi audit, cập nhật context và resume đúng campaign nếu được phép. Xác nhận tiến triển thực tế.
Giữ raw, proposal, checkpoint, identity, frozen split, reservation, quota API và ngân sách Colab hiện hành.
Không reset deadline hoặc budget, gọi lại reservation cũ, dùng paid fallback, bật comments, deploy model,
xóa dữ liệu, sửa credential/cấu hình hệ thống hoặc mở rộng phạm vi. Tôn trọng stop.request và giới hạn tài nguyên.
Không lặp vô hạn hoặc cùng lúc chạy nhiều supervisor/controller/crawler. Nếu cần quyền/đầu vào mới hoặc lỗi chưa
xác định được thì ghi rõ blocker. Chỉ sửa khi có bằng chứng. Trả lời bằng tiếng Việt, nêu kiểm chứng và giới hạn.
"""
    command = [
        str(executable),
        "-a",
        "never",
        "exec",
        "--no-subagents",
        "-s",
        "workspace-write",
        "-c",
        "sandbox_workspace_write.network_access=true",
        "--add-dir",
        str(root),
        "--color",
        "never",
        "-C",
        str(ROOT),
        "-o",
        str(report_folder / "result.txt"),
        prompt,
    ]
    try:
        with (report_folder / "agent.log").open("ab") as log:
            process = subprocess.Popen(
                command,
                cwd=ROOT,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            record.update(pid=process.pid, executable=str(executable))
            write(marker, record)
            record["exit_code"] = process.wait()
        current = read_incident(root)
        record["status"] = "failed" if record["exit_code"] else "blocked" if current else "finished"
        if record["status"] == "blocked" and current == failure:
            retry_host(root, folder, report_folder, failure, attempts, record)
    except OSError:
        record["status"] = "launch_failed"
    finally:
        record["finished_at"] = time.time()
        record["result"] = str(report_folder / "result.txt")
        write(folder / "attempts.json", attempts)
        write(marker, record)


def watch(root, executable, once=False):
    folder = root / "continual/recovery-watch"
    folder.mkdir(parents=True, exist_ok=True)
    with run_lock(folder):
        stop = folder / "stop.request"
        attempts = read(folder / "attempts.json", [])
        last_failure = None
        while not stop.exists():
            try:
                previous = read(folder / "agent.json", {})
                busy = (
                    previous.get("status") == "running"
                    and previous.get("pid")
                    and child_alive(previous)
                )
                failure = read_incident(root)
                write(
                    folder / "status.json",
                    {"heartbeat_at": time.time(), "incident": failure, "agent_busy": bool(busy)},
                )
                if failure and failure == last_failure and not busy and not once:
                    repair(root, folder, executable, failure, attempts)
                last_failure = failure
            except (OSError, ValueError) as exc:
                write(
                    folder / "status.json",
                    {"heartbeat_at": time.time(), "error_type": type(exc).__name__},
                )
            if once:
                break
            time.sleep(INTERVAL)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex", type=Path)
    parser.add_argument("--host-event")
    parser.add_argument("--once", action="store_true", help="Read status without invoking a repair")
    args = parser.parse_args()
    root = Path(os.environ["LOCALAPPDATA"]) / "kol-phobert"
    if args.host_event:
        failure = read_incident(root)
        if not failure or digest(failure) != args.host_event:
            return 1
        folder = root / "continual/recovery-watch" / args.host_event[:16]
        folder.mkdir(parents=True, exist_ok=True)
        return 0 if host_colab_recovery(root, folder, failure) else 1
    if args.codex is None or not args.codex.is_file():
        raise ValueError("Codex executable not found")
    watch(root, args.codex.resolve(), args.once)


if __name__ == "__main__":
    raise SystemExit(main())
