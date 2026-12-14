"""Single-process collector service: schedule -> bounded crawler -> durable V2 outbox."""

import importlib.util
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from kol import automation, identity_links, v2_store
from kol.creator_profiles import account_key
from kol.db import connect
from kol.drive_import import adapt
from kol.media_io import checksum
from kol.multimodal import digest
from kol.v2_events import ContentEnvelope, ProcessingPolicy


class CollectionCancelled(Exception):
    pass


def run_command(argv, task, log, timeout):
    """No shell; one bounded subprocess group, terminated on lost lease or pause."""
    with log.open("ab") as stream:
        process = subprocess.Popen(
            argv,
            stdout=stream,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        started, heartbeat = time.monotonic(), 0
        try:
            while process.poll() is None:
                now = time.monotonic()
                if now - started > timeout:
                    raise TimeoutError("Collection time budget exhausted")
                if now - heartbeat >= 20:
                    if not automation.heartbeat(task):
                        raise CollectionCancelled()
                    automation.collector_status(True, "running")
                    heartbeat = now
                time.sleep(1)
            if not automation.heartbeat(task):
                raise CollectionCancelled()
            return process.returncode
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=10)


def profile_snapshot(url, task, output, runner=run_command):
    try:
        code = runner(
            [sys.executable, "-m", "kol.source_profiles", "--url", url, "--output", str(output)],
            task,
            output.with_suffix(".log"),
            120,
        )
    except (TimeoutError, OSError):
        return None
    if code or not output.is_file():
        return None
    return json.loads(output.read_text(encoding="utf-8"))


def profiles_for_watch(task, folder, runner=run_command):
    watch = task["watch"]
    snapshot = profile_snapshot(watch["url"], task, folder / "profile.json", runner)
    if not snapshot:
        return {"status": "profile_unavailable", "related_watches": 0}
    key = identity_links.save_profile(snapshot)
    if watch["discover_related"]:
        for index, url in enumerate(
            [u for u in snapshot["links"] if u not in snapshot["aliases"]][:3]
        ):
            candidate = profile_snapshot(
                url, task, folder / ("related-" + str(index) + ".json"), runner
            )
            if candidate:
                identity_links.save_profile(candidate)
    identity_links.reconcile()
    added = 0
    if watch["discover_related"] and not watch["root_watch_id"]:
        members, profiles, _ = identity_links.person_accounts("p1-" + key)
        # A root can discover at most three extra watches, with no recursive discovery.
        for member in members:
            if member == key or member not in profiles:
                continue
            with connect() as conn:
                conn.execute("SELECT pg_advisory_xact_lock(363007)")
                count = conn.execute(
                    "SELECT count(*) AS n FROM v2_watches WHERE root_watch_id=%s",
                    (watch["watch_id"],),
                ).fetchone()["n"]
                if count >= 3:
                    break
                request = automation.WatchRequest(
                    url=profiles[member]["url"],
                    interval_hours=watch["interval_hours"],
                    content_limit=watch["content_limit"],
                    discover_related=False,
                    stt=watch["policy"]["stt"],
                    ocr=watch["policy"]["ocr"],
                )
                # Keep the budget check and insertion in the same transaction.
                source, url = identity_links.profile_url(request.url)
                row = conn.execute(
                    """INSERT INTO v2_watches
                    (watch_id,url,source,interval_hours,content_limit,policy,root_watch_id,discover_related)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,false) ON CONFLICT(url) DO NOTHING RETURNING watch_id""",
                    (
                        __import__("uuid").uuid4().hex,
                        url,
                        source,
                        request.interval_hours,
                        request.content_limit,
                        Jsonb(watch["policy"]),
                        watch["watch_id"],
                    ),
                ).fetchone()
                added += bool(row)
    return {"status": "observed", "creator_key": key, "related_watches": added}


def publish_records(task, raw):
    if not raw.is_file():
        return {"accepted": 0, "quarantined": 0}
    accepted, quarantined = 0, 0
    sha = checksum(raw)
    snapshot = raw.with_name("source-content-" + sha + ".jsonl")
    if not snapshot.exists():
        with snapshot.open("xb") as stream:
            stream.write(raw.read_bytes())
    if checksum(snapshot) != sha:
        raise ValueError("Collection snapshot checksum mismatch")
    for number, line in enumerate(snapshot.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        key = job_id = creator = revision = error = None
        envelope = None
        try:
            record = json.loads(line)
            request = adapt(record)
            # Filesystem access and checksums remain enforced by the V2 media pipeline.
            envelope = ContentEnvelope(
                run_id="auto-" + task["task_id"],
                request=request,
                policy=ProcessingPolicy.model_validate(task["watch"]["policy"]),
            )
            key, job_id = request.content.content_key, envelope.job_id
            creator = account_key(request.content.source, request.content.creator_id)
            revision = request.content.source_revision
        except (ValueError, TypeError, KeyError) as exc:
            error = type(exc).__name__
        with connect() as conn:
            owned = conn.execute(
                """SELECT t.task_id FROM v2_collection_tasks t JOIN v2_watches w USING(watch_id)
                WHERE t.task_id=%s AND t.claim_token=%s AND t.state='running' AND w.enabled
                FOR UPDATE OF t""",
                (task["task_id"], task["claim_token"]),
            ).fetchone()
            if not owned:
                raise CollectionCancelled()
            inserted = conn.execute(
                """INSERT INTO v2_collection_items
                (task_id,item_key,line_number,content_key,job_id,creator_key,source_revision,disposition,
                error_type,raw_sha256) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT(task_id,item_key) DO NOTHING RETURNING task_id""",
                (
                    task["task_id"],
                    job_id or digest(line),
                    number,
                    key,
                    job_id,
                    creator,
                    revision,
                    "quarantined" if error else "accepted",
                    error,
                    sha,
                ),
            ).fetchone()
            if inserted and envelope is not None:
                v2_store.outbox(
                    conn, "content.v2.raw", envelope.job_id, envelope.model_dump(mode="json")
                )
        accepted += not bool(error)
        quarantined += bool(error)
    return {"accepted": accepted, "quarantined": quarantined}


def crawler_arguments(task, root, resume=False):
    watch = task["watch"]
    argv = [
        sys.executable,
        "-m",
        "se363_crawler",
        "crawl",
        watch["url"],
        "--storage",
        "local",
        "--output-root",
        str(root),
        "--run-id",
        "auto-" + task["task_id"],
        "--limit-per-source",
        str(watch["content_limit"]),
        "--download-media",
        "--download-workers",
        "1",
        "--upload-workers",
        "1",
        "--transfer-buffer-mb",
        "100",
        "--max-duration-minutes",
        "10",
        "--max-media-mb",
        "50",
        "--timeout",
        "20",
        "--retries",
        "1",
        "--no-wait-for-network",
        "--max-scrolls",
        "10",
        "--stale-scrolls",
        "3",
        "--scroll-delay",
        "2",
    ]
    # Optional, explicitly prepared credential files; never inspect or print their content.
    for variable, flag in [
        ("COLLECTOR_COOKIES", "--cookies"),
        ("COLLECTOR_FACEBOOK_STATE", "--facebook-state"),
        ("COLLECTOR_INSTAGRAM_SESSION", "--instagram-session"),
    ]:
        path = os.getenv(variable)
        if path:
            candidate = Path(path).resolve()
            if (
                not candidate.is_relative_to(Path("/data/collector-auth"))
                or not candidate.is_file()
            ):
                raise ValueError("Collector credential file is outside its configured mount")
            argv.extend([flag, str(candidate)])
    if os.getenv("COLLECTOR_INSTAGRAM_USER"):
        argv.extend(["--instagram-user", os.environ["COLLECTOR_INSTAGRAM_USER"]])
    if resume:
        argv.append("--resume")
    return argv


def process(task, runner=run_command):
    import fcntl

    root = Path(os.getenv("COLLECTION_ROOT", "/app/data/raw/collections")).resolve()
    root.mkdir(parents=True, exist_ok=True)
    folder = root / ("auto-" + task["task_id"])
    # Prevent a surviving subprocess from sharing its raw output with a reclaimed lease.
    with (root / (task["task_id"] + ".lock")).open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            # Leave the lease to expire; the old owner will observe fencing and stop.
            return
        profile_report = {}
        try:
            folder.mkdir(exist_ok=True)
            profile_report = profiles_for_watch(task, folder, runner)
            resume = (folder / "crawl-state.json").is_file()
            manifest_path = folder / "manifest.json"
            manifest = (
                json.loads(manifest_path.read_text(encoding="utf-8"))
                if manifest_path.is_file()
                else {}
            )
            if manifest.get("status") == "completed":
                code = 0
            else:
                # Tool requires a fresh directory for a new crawl. Profile artifacts are
                # separate so it can create its raw run atomically.
                if not resume:
                    profile_folder = root / ("profile-" + task["task_id"])
                    profile_folder.mkdir(exist_ok=True)
                    for file in folder.iterdir():
                        if file.name.startswith(("profile", "related-")) and file.is_file():
                            file.replace(profile_folder / file.name)
                    folder.rmdir()
                try:
                    code = runner(
                        crawler_arguments(task, root, resume),
                        task,
                        root / (task["task_id"] + ".log"),
                        1800,
                    )
                except TimeoutError:
                    code = 124
            report = {
                **publish_records(task, folder / "content.jsonl"),
                "profile": profile_report,
                "run_id": "auto-" + task["task_id"],
                "collection_exit_code": code,
            }
            automation.finish(
                task, "completed" if code == 0 and not report["quarantined"] else "partial", report
            )
        except CollectionCancelled:
            automation.finish(task, "cancelled", {"profile": profile_report})
        except psycopg.Error:
            # Infrastructure failure keeps the lease recoverable; never discard its raw run.
            raise
        except Exception as exc:
            automation.finish(task, "failed", error={"error_type": type(exc).__name__})


def available():
    try:
        return all(
            importlib.util.find_spec(m) is not None
            for m in ("se363_crawler", "yt_dlp", "instaloader", "playwright")
        )
    except (ImportError, ValueError):
        return False


def main():
    from kol.broker import Publisher

    publisher = Publisher()
    while True:
        try:
            ready = available()
            automation.collector_status(ready, "ready" if ready else "crawler_package_missing")
            identity_links.reconcile()
            if ready:
                automation.schedule()
                task = automation.claim()
                if task:
                    process(task)
            v2_store.flush_outbox(publisher)
        except Exception as exc:
            print(json.dumps({"collector_error_type": type(exc).__name__}), flush=True)
        time.sleep(5)


if __name__ == "__main__":
    main()
