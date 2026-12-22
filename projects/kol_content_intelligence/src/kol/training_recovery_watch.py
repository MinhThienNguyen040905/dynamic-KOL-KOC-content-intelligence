"""Local event-driven Codex recovery for the independent training supervisor."""

import argparse
import json
import os
import subprocess
import time
from pathlib import Path

from kol.autotrain import ROOT, child_alive
from kol.colab_training import run_lock, write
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


def repair(root, folder, executable, failure, attempts):
    event = digest(failure)
    key = (failure["campaign"], failure["error"])
    if any(a["event"] == event for a in attempts):
        return
    if sum((a["campaign"], a["error"]) == key for a in attempts) >= MAX_ATTEMPTS:
        return
    if read_incident(root) != failure:
        return

    report_folder = folder / event[:16]
    report_folder.mkdir(exist_ok=True)
    marker = folder / "agent.json"
    record = {**failure, "event": event, "status": "running", "started_at": time.time()}
    attempts.append(record)
    write(folder / "attempts.json", attempts)
    write(marker, record)
    prompt = f"""Người dùng đã ủy quyền agent local tự chẩn đoán và sửa lỗi training PhoBERT.
Sự cố được watcher quan sát: {json.dumps(failure, ensure_ascii=False)}.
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
        record["status"] = "finished" if record["exit_code"] == 0 else "failed"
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
    parser.add_argument("--codex", type=Path, required=True)
    parser.add_argument("--once", action="store_true", help="Read status without invoking a repair")
    args = parser.parse_args()
    root = Path(os.environ["LOCALAPPDATA"]) / "kol-phobert"
    if not args.codex.is_file():
        raise ValueError("Codex executable not found")
    watch(root, args.codex.resolve(), args.once)


if __name__ == "__main__":
    main()
