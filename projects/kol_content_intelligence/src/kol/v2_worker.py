"""Durable V2 media/inference worker with independent Kafka or database transport."""

import argparse
import json
import os
import time
from pathlib import Path
from threading import Event, Thread

import httpx
from psycopg.types.json import Jsonb

from kol import v2_store
from kol.db import connect
from kol.drive_import import import_run
from kol.media_guard import uses_media
from kol.media_io import DriveReader
from kol.media_pipeline import Pipeline
from kol.v2_events import ProcessingPolicy


def import_one():
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM v2_imports WHERE (state='queued' OR (state='running' AND lease_until<now())) AND attempts<3 ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED"
        ).fetchone()
        if row is None:
            return False
        conn.execute(
            "UPDATE v2_imports SET state='running',attempts=attempts+1,lease_until=now()+interval '15 minutes',updated_at=now() WHERE import_id=%s",
            (row["import_id"],),
        )
    try:
        output = Path(os.getenv("V2_IMPORT_ROOT", "data/raw/imports")) / (
            row["import_id"] + "-" + str(row["attempts"] + 1)
        )
        report = import_run(
            DriveReader(),
            row["source_run"],
            row["run_id"],
            output,
            limit=row["options"]["limit"],
            submit_jobs=True,
            policy=ProcessingPolicy.model_validate(row["options"]["policy"]),
            transport=os.getenv("V2_TRANSPORT", "database"),
        )
        with connect() as conn:
            conn.execute(
                "UPDATE v2_imports SET state='completed',report=%s,updated_at=now() WHERE import_id=%s",
                (Jsonb(report), row["import_id"]),
            )
    except Exception as exc:
        with connect() as conn:
            conn.execute(
                "UPDATE v2_imports SET state='failed',error=%s,updated_at=now() WHERE import_id=%s",
                (Jsonb({"error_type": type(exc).__name__}), row["import_id"]),
            )
    return True


@uses_media
def process_one(pipeline, transport="database", job_id=None):
    job = v2_store.claim(job_id)
    if job is None:
        return False
    stopped = Event()

    def heartbeat():
        while not stopped.wait(30):
            try:
                with connect() as conn:
                    conn.execute(
                        "UPDATE v2_jobs SET lease_until=now()+interval '5 minutes' WHERE job_id=%s AND state='running'",
                        (job["job_id"],),
                    )
            except Exception:
                pass

    thread = Thread(target=heartbeat, daemon=True)
    thread.start()
    try:
        body = pipeline.run(job["request"], job["policy"])
        v2_store.complete(job["job_id"], body, transport)
    except Exception as exc:
        status = (
            exc.response.status_code
            if isinstance(exc, httpx.HTTPStatusError)
            else getattr(exc, "status_code", None)
        )
        v2_store.fail(
            job["job_id"],
            {"error_type": type(exc).__name__, "http_status": status},
            retryable=False,
        )
    finally:
        stopped.set()
        thread.join(timeout=1)
    return True


def reconcile(client, limit=100):
    """Bounded automatic reclassification after model digest or taxonomy changes."""
    ready = client.get("ready")
    ready.raise_for_status()
    capabilities = client.get("v2/capabilities")
    capabilities.raise_for_status()
    metadata = {"ready": ready.json(), "taxonomy_version": capabilities.json()["taxonomy_version"]}
    from kol.multimodal import digest

    release = digest(metadata)
    with connect() as conn:
        rows = conn.execute(
            """SELECT DISTINCT c.run_id FROM v2_contents c
            JOIN v2_jobs j ON j.job_id=c.desired_job_id
            WHERE j.state='completed' AND j.served_release IS DISTINCT FROM %s
            AND NOT (j.result ? 'manual_review')
            AND COALESCE(j.policy->>'classifier_backend','ollama')='ollama'""",
            (release,),
        ).fetchall()
    jobs = []
    for row in rows:
        policy = ProcessingPolicy(
            taxonomy_version=metadata["taxonomy_version"],
            model_release=release,
            reprocess_key="auto-release-" + release,
        )
        jobs.extend(v2_store.reprocess(row["run_id"], policy, limit, automatic=True))
    return jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--transport", choices=["database", "kafka"], default=os.getenv("V2_TRANSPORT", "database")
    )
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    pipeline = Pipeline()
    consumer = None
    publisher = None
    if args.transport == "kafka":
        from confluent_kafka import Consumer

        from kol.broker import Publisher
        from kol.config import settings

        publisher = Publisher()
        consumer = Consumer(
            {
                "bootstrap.servers": settings.kafka_servers,
                "group.id": "media-inference-v2",
                "auto.offset.reset": "earliest",
                "enable.auto.commit": False,
                "max.poll.interval.ms": 14400000,
            }
        )
        consumer.subscribe(["ai.v2.requests"])
    last_reconcile = 0
    try:
        while True:
            import_one()
            message = consumer.poll(1) if consumer else None
            job_id = None
            if message and not message.error():
                job_id = json.loads(message.value())["job_id"]
            worked = process_one(pipeline, args.transport, job_id)
            if message and not message.error():
                consumer.commit(message=message, asynchronous=False)
            if publisher:
                v2_store.flush_outbox(publisher)
            if (
                time.monotonic() - last_reconcile > 60
                and os.getenv("V2_AUTO_REPROCESS", "1") == "1"
            ):
                try:
                    with httpx.Client(
                        base_url=pipeline.url.rstrip("/") + "/", timeout=15, trust_env=False
                    ) as client:
                        reconcile(client)
                except (httpx.HTTPError, ValueError, KeyError):
                    pass
                last_reconcile = time.monotonic()
            if args.once:
                break
            if not worked:
                time.sleep(2)
    finally:
        if consumer:
            consumer.close()


if __name__ == "__main__":
    main()
