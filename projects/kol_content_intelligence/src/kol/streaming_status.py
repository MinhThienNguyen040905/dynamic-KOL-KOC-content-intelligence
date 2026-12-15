"""Backlog across the raw handoff and AI queue; measured V2 timings only."""

import os
import shutil

from kol.db import connect


def backlog():
    with connect() as conn:
        return conn.execute(
            """WITH waiting AS (
              SELECT created_at FROM v2_jobs WHERE state IN ('queued','running','awaiting_sink')
              UNION ALL
              SELECT o.created_at FROM v2_outbox o
              WHERE o.topic='content.v2.raw' AND NOT EXISTS (
                SELECT 1 FROM v2_raw_receipts r WHERE r.job_id=split_part(o.event_key,':',2))
            ) SELECT count(*) AS pending,
              COALESCE(EXTRACT(epoch FROM now()-min(created_at)),0) AS oldest_pending_seconds
              FROM waiting"""
        ).fetchone()


def pressure(root):
    queue = backlog()
    maximum = max(1, int(os.getenv("COLLECTOR_MAX_PENDING", "100")))
    minimum_free = max(0, int(os.getenv("COLLECTOR_MIN_FREE_MB", "1024"))) * 1_000_000
    free = shutil.disk_usage(root).free
    reasons = []
    if queue["pending"] >= maximum:
        reasons.append("backlog_limit")
    if free < minimum_free:
        reasons.append("disk_space_low")
    return {
        **queue,
        "max_pending": maximum,
        "free_bytes": free,
        "minimum_free_bytes": minimum_free,
        "paused": bool(reasons),
        "reasons": reasons,
    }


def metrics(minutes=60, run_id=None):
    with connect() as conn:
        states = conn.execute(
            "SELECT state,count(*) AS jobs FROM v2_jobs WHERE (%s::text IS NULL OR run_id=%s) GROUP BY state",
            (run_id, run_id),
        ).fetchall()
        timing = conn.execute(
            """SELECT stream_mode,count(*) AS completed_samples,
              percentile_cont(0.5) WITHIN GROUP(ORDER BY EXTRACT(epoch FROM finished_at-ingested_at)) AS latency_p50_seconds,
              percentile_cont(0.95) WITHIN GROUP(ORDER BY EXTRACT(epoch FROM finished_at-ingested_at)) AS latency_p95_seconds,
              percentile_cont(0.95) WITHIN GROUP(ORDER BY EXTRACT(epoch FROM started_at-created_at)) AS queue_p95_seconds,
              count(*)/(%s*60.0) AS completed_per_second
            FROM v2_jobs WHERE state='completed' AND finished_at>=now()-%s*interval '1 minute'
              AND ingested_at IS NOT NULL AND (%s::text IS NULL OR run_id=%s)
            GROUP BY stream_mode""",
            (minutes, minutes, run_id, run_id),
        ).fetchall()
        outbox = conn.execute(
            "SELECT topic,count(*) AS pending FROM v2_outbox WHERE NOT delivered GROUP BY topic"
        ).fetchall()
        freshness = conn.execute(
            """SELECT count(*) AS contents,
              percentile_cont(0.5) WITHIN GROUP(ORDER BY EXTRACT(epoch FROM observed_at-published_at)) AS observed_age_p50_seconds
              FROM v2_contents WHERE (%s::text IS NULL OR run_id=%s)""",
            (run_id, run_id),
        ).fetchone()
    return {
        "window_minutes": minutes,
        "run_id": run_id,
        "states": states,
        "timings": timing,
        "global_backlog": backlog(),
        "global_outbox": outbox,
        "source_observed_age": freshness,
        "notes": [
            "Unknown historical timings are excluded.",
            "Source age includes backfill; it is not a new-post detection benchmark.",
            "Backlog counts durable raw outbox events awaiting Spark and nonterminal jobs; direct Kafka replay is counted only after normalization, not Kafka offset lag.",
            "Throughput counts completed jobs; reprocessing can count a content again.",
        ],
    }
