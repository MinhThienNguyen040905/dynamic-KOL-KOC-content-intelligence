"""Move aged, processed videos to verified local archive; never purge the archive."""

import argparse
import json
import os
import shutil
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from psycopg.types.json import Jsonb

from kol.db import connect
from kol.media_guard import MEDIA_LOCK
from kol.media_io import archive_path, checksum, local_path


def retention_days():
    days = int(os.getenv("MEDIA_RETENTION_DAYS", "7"))
    if days < 1:
        raise ValueError("Retention must be at least one day")
    return days


def candidates(conn, cutoff, limit=20):
    # Check ALL references, including failed/reprocessed jobs and materialized Drive
    # results. A failed attempt alone is never sufficient evidence to archive.
    return conn.execute(
        """WITH refs AS (
          SELECT j.state,j.updated_at,m, false AS processed FROM v2_jobs j
          CROSS JOIN LATERAL jsonb_array_elements(j.request->'content'->'media') m
          UNION ALL
          SELECT j.state,j.updated_at,m, true AS processed FROM v2_jobs j
          CROSS JOIN LATERAL jsonb_array_elements(j.result->'request'->'content'->'media') m
        ), eligible AS (
        SELECT m->>'storage_uri' AS uri,min(m->>'sha256') AS sha256,max(updated_at) AS last_activity
        FROM refs WHERE m->>'kind'='video' AND m->>'storage_uri' LIKE 'file:%%'
        GROUP BY m->>'storage_uri'
        HAVING count(DISTINCT m->>'sha256')=1
          AND bool_or(processed AND state='completed' AND m->>'status'='ready')
          AND bool_and(state IN ('completed','failed','superseded'))
          AND max(updated_at)<=%s
        ) SELECT uri,sha256 FROM eligible e
        WHERE NOT EXISTS(SELECT 1 FROM v2_media_archives a
            WHERE a.original_uri=e.uri AND a.state='archived')
        ORDER BY last_activity LIMIT %s""",
        (cutoff, limit),
    ).fetchall()


def move_video(conn, row, root, cutoff, *, dry_run=True, min_free=2 * 1024**3):
    if not conn.autocommit:
        raise ValueError("Archive receipts require an autocommit connection")
    source = local_path(row["uri"], root, allow_archive=False)
    target = archive_path(source, root)
    expected = row["sha256"]
    if not expected or len(expected) != 64:
        raise ValueError("Missing source checksum")
    source_exists = source.is_file()
    if source_exists:
        stat = source.stat()
        if stat.st_mtime > cutoff.timestamp():
            return {"state": "recent_file", "bytes": 0}
        size = stat.st_size
        if size < 1 or checksum(source) != expected:
            raise ValueError("Source checksum mismatch")
    else:
        receipt = conn.execute(
            "SELECT * FROM v2_media_archives WHERE original_uri=%s AND sha256=%s",
            (row["uri"], expected),
        ).fetchone()
        if receipt is None or not target.is_file():
            raise ValueError("Source and verified archive receipt missing")
        size = receipt["size_bytes"]
    if target.exists() and (target.stat().st_size != size or checksum(target) != expected):
        raise ValueError("Archive checksum mismatch; keeping original")
    if dry_run:
        return {"state": "eligible", "bytes": size}
    if not target.exists():
        # Archive root must already be a provisioned mount, never silently make it
        # inside a container layer after a broken mount configuration.
        archive_root = Path(os.environ["MEDIA_ARCHIVE_ROOT"]).resolve(strict=True)
        if shutil.disk_usage(archive_root).free < size + min_free:
            return {"state": "archive_low_space", "bytes": 0}
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + "." + uuid.uuid4().hex + ".part")
        try:
            with source.open("rb") as incoming, temporary.open("xb") as outgoing:
                shutil.copyfileobj(incoming, outgoing, length=1024 * 1024)
                outgoing.flush()
                os.fsync(outgoing.fileno())
            if temporary.stat().st_size != size or checksum(temporary) != expected:
                raise ValueError("Copied archive checksum mismatch")
            # Only this service writes the archive, serialized by MEDIA_LOCK.
            if target.exists():
                raise ValueError("Archive target appeared during copy")
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
    if checksum(target) != expected or target.stat().st_size != size:
        raise ValueError("Archive verification failed")
    relative = target.relative_to(Path(os.environ["MEDIA_ARCHIVE_ROOT"]).resolve()).as_posix()
    receipt = conn.execute(
        """INSERT INTO v2_media_archives(original_uri,sha256,size_bytes,archive_relative,state)
        VALUES (%s,%s,%s,%s,'copied') ON CONFLICT(original_uri) DO UPDATE
        SET state='copied' WHERE v2_media_archives.sha256=excluded.sha256
        RETURNING original_uri""",
        (row["uri"], expected, size, relative),
    ).fetchone()
    if receipt is None:
        raise ValueError("Conflicting archive receipt")
    # The copied receipt commits BEFORE removing the original. Retry can recover
    # either side of a crash without changing any content URI/input_version.
    if source_exists:
        current = source.stat()

        def identity(s):
            return s.st_size, s.st_mtime_ns, s.st_ino, s.st_dev

        if identity(current) != identity(stat) or checksum(source) != expected:
            raise ValueError("Source changed during archive; keeping original")
        source.unlink()
    conn.execute(
        "UPDATE v2_media_archives SET state='archived',archived_at=now() WHERE original_uri=%s",
        (row["uri"],),
    )
    return {"state": "archived", "bytes": size}


def _run_once(*, dry_run=True):
    days = retention_days()
    report = {"dry_run": dry_run, "retention_days": days, "files": {}, "bytes": 0}
    if not os.getenv("MEDIA_ARCHIVE_ROOT"):
        return {**report, "state": "not_configured"}
    if not dry_run and os.getenv("MEDIA_ARCHIVE_ENABLED", "0") != "1":
        return {**report, "state": "disabled"}
    root = Path(os.getenv("V2_MEDIA_ROOT", "data/raw")).resolve()
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    with connect() as conn:
        conn.autocommit = True
        locked = conn.execute("SELECT pg_try_advisory_lock(%s) AS locked", (MEDIA_LOCK,)).fetchone()
        if not locked["locked"]:
            return {**report, "state": "media_busy"}
        try:
            busy = conn.execute(
                """SELECT EXISTS(SELECT 1 FROM v2_jobs WHERE state IN ('queued','running','awaiting_sink'))
                OR EXISTS(SELECT 1 FROM v2_collection_tasks WHERE state IN ('queued','running')) AS busy"""
            ).fetchone()["busy"]
            if busy:
                return {**report, "state": "pipeline_busy"}
            budget = 2 * 1024**3
            for row in candidates(conn, cutoff):
                if report["bytes"] >= budget:
                    break
                try:
                    result = move_video(conn, row, root, cutoff, dry_run=dry_run)
                    report["bytes"] += result["bytes"]
                    state = result["state"]
                except (OSError, ValueError) as exc:
                    # No URLs, credentials or media content in service logs.
                    state = "error_" + type(exc).__name__
                report["files"][state] = report["files"].get(state, 0) + 1
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s)", (MEDIA_LOCK,))
    return {**report, "state": "checked"}


def run_once(*, dry_run=True):
    report = _run_once(dry_run=dry_run)
    if not dry_run:
        with connect() as conn:
            conn.execute(
                """INSERT INTO v2_media_archive_checks(singleton,report) VALUES (true,%s)
                ON CONFLICT(singleton) DO UPDATE SET report=excluded.report,checked_at=now()""",
                (Jsonb(report),),
            )
    return report


def status():
    with connect() as conn:
        archived = conn.execute(
            "SELECT state,count(*) AS files,coalesce(sum(size_bytes),0) AS bytes FROM v2_media_archives GROUP BY state"
        ).fetchall()
        last_check = conn.execute(
            "SELECT checked_at,report FROM v2_media_archive_checks"
        ).fetchone()
    return {
        "configured": bool(os.getenv("MEDIA_ARCHIVE_ROOT")),
        "enabled": os.getenv("MEDIA_ARCHIVE_ENABLED", "0") == "1",
        "retention_days": retention_days(),
        "archive": archived,
        "last_check": last_check,
        "purge_enabled": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Move verified eligible video files")
    parser.add_argument("--loop", action="store_true", help="Check hourly")
    args = parser.parse_args()
    while True:
        try:
            print(json.dumps(run_once(dry_run=not args.apply)), flush=True)
        except Exception as exc:
            print(json.dumps({"state": "error", "error_type": type(exc).__name__}), flush=True)
            if not args.loop:
                raise SystemExit(1) from None
        if not args.loop:
            return
        time.sleep(3600)


if __name__ == "__main__":
    main()
