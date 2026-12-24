"""Lossless storage maintenance for completed local Colab artifacts on Windows."""

import ctypes
import json
import os
import re
import shutil
import subprocess
import time

from kol.colab_training import digest, write

GIB = 1024**3
MIN_CAMPAIGN_FREE_BYTES = 12 * GIB
RECLAIM_TARGET_BYTES = 13 * GIB
MIN_CHECKPOINT_OBJECT_BYTES = 64 * 1024**2


def completed_checkpoint_objects(root):
    """Only immutable, checksum-addressed objects from finished and cleaned-up runs."""
    root = root.resolve()
    candidates = []
    for run_path in sorted((root / "autolearn").glob("*/round-*/training/run.json")):
        try:
            run = json.loads(run_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if run.get("state") != "finished" or not run.get("cleanup_confirmed"):
            continue
        objects = run_path.parent / "objects"
        if not objects.is_dir() or not objects.resolve().is_relative_to(root):
            continue
        for path in objects.iterdir():
            if (
                re.fullmatch(r"[a-f0-9]{64}", path.name)
                and path.is_file()
                and not path.is_symlink()
                and path.resolve().is_relative_to(root)
                and path.stat().st_size >= MIN_CHECKPOINT_OBJECT_BYTES
            ):
                candidates.append(path)
    return sorted(candidates, key=lambda path: path.stat().st_size, reverse=True)


def allocated_bytes(path):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    get_size = kernel.GetCompressedFileSizeW
    get_size.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_uint32)]
    get_size.restype = ctypes.c_uint32
    high = ctypes.c_uint32()
    ctypes.set_last_error(0)
    low = get_size(str(path), ctypes.byref(high))
    error = ctypes.get_last_error()
    if low == 0xFFFFFFFF and error:
        raise ctypes.WinError(error)
    return (high.value << 32) | low


def compress_object(path):
    before = allocated_bytes(path)
    if before < path.stat().st_size:
        return {"status": "already_compressed", "saved_bytes": 0}
    if digest(path) != path.name:
        raise ValueError("Archived checkpoint checksum mismatch before compression")
    try:
        result = subprocess.run(
            ["compact.exe", "/C", "/Q", str(path)],
            capture_output=True,
            timeout=180,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        status = "compressed" if result.returncode == 0 else "compression_failed"
    except (OSError, subprocess.TimeoutExpired):
        status = "compression_failed"
    if digest(path) != path.name:
        raise ValueError("Archived checkpoint checksum mismatch after compression")
    saved = max(0, before - allocated_bytes(path))
    if status == "compression_failed" and saved:
        status = "partial_compression_verified"
    return {"status": status, "saved_bytes": saved}


def reclaim_finished_checkpoints(root, campaign, stop_file, deadline):
    """Apply transparent NTFS compression; never delete or relocate checkpoint files."""
    report_path = campaign / "recovery-audits" / f"storage-compression-{int(time.time())}.json"
    report = {
        "started_at": time.time(),
        "free_before": shutil.disk_usage(campaign).free,
        "objects": [],
    }
    if os.name != "nt" or not shutil.which("compact.exe"):
        report.update(status="unsupported", free_after=report["free_before"])
        write(report_path, report)
        return report
    candidates = [
        path
        for path in completed_checkpoint_objects(root)
        if allocated_bytes(path) >= path.stat().st_size
    ]
    write(report_path, report)
    try:
        for path in candidates:
            if stop_file.exists() or time.time() >= deadline:
                break
            if shutil.disk_usage(campaign).free >= RECLAIM_TARGET_BYTES:
                break
            result = compress_object(path)
            report["objects"].append({"path": str(path), **result})
            report["free_after"] = shutil.disk_usage(campaign).free
            write(report_path, report)
    except Exception as exc:
        report["error_type"] = type(exc).__name__
        raise
    finally:
        report["free_after"] = shutil.disk_usage(campaign).free
        report["finished_at"] = time.time()
        report["status"] = (
            "failed"
            if report.get("error_type")
            else "space_available"
            if report["free_after"] >= MIN_CAMPAIGN_FREE_BYTES
            else "insufficient_space"
        )
        write(report_path, report)
    return report
