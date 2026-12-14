"""Durable, bounded collection schedules. Only a registered watch can trigger collection."""

import uuid

from psycopg.types.json import Jsonb
from pydantic import Field, field_validator

from kol.db import connect
from kol.multimodal import Contract
from kol.source_profiles import profile_url
from kol.v2_events import ProcessingPolicy


class WatchRequest(Contract):
    url: str = Field(max_length=500)
    interval_hours: int = Field(default=6, ge=1, le=168)
    content_limit: int = Field(default=10, ge=1, le=30)
    discover_related: bool = True
    stt: bool = True
    ocr: bool = True

    @field_validator("url")
    @classmethod
    def validate_url(cls, value):
        return profile_url(value)[1]


def register(request, root_watch_id=None):
    source, url = profile_url(request.url)
    policy = ProcessingPolicy(stt=request.stt, ocr=request.ocr).model_dump()
    with connect() as conn:
        row = conn.execute(
            """INSERT INTO v2_watches
            (watch_id,url,source,interval_hours,content_limit,policy,discover_related,root_watch_id)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(url) DO NOTHING RETURNING *""",
            (
                uuid.uuid4().hex,
                url,
                source,
                request.interval_hours,
                request.content_limit,
                Jsonb(policy),
                request.discover_related,
                root_watch_id,
            ),
        ).fetchone()
        if row is None:
            row = conn.execute("SELECT * FROM v2_watches WHERE url=%s", (url,)).fetchone()
    return row


def watches():
    with connect() as conn:
        return conn.execute(
            """SELECT w.*,t.state AS last_state,t.report AS last_report,t.error AS last_error,
            t.updated_at AS last_updated_at
            FROM v2_watches w LEFT JOIN LATERAL (
                SELECT * FROM v2_collection_tasks WHERE watch_id=w.watch_id
                ORDER BY created_at DESC,task_id DESC LIMIT 1
            ) t ON true ORDER BY w.created_at,w.watch_id"""
        ).fetchall()


def toggle(watch_id, enabled):
    with connect() as conn:
        row = conn.execute(
            """UPDATE v2_watches SET enabled=%s,next_run_at=CASE WHEN %s THEN now()
            ELSE next_run_at END WHERE watch_id=%s RETURNING *""",
            (enabled, enabled, watch_id),
        ).fetchone()
        if row and enabled:
            conn.execute(
                """UPDATE v2_collection_tasks SET state='queued',attempts=0,claim_token=NULL,
                lease_until=NULL,updated_at=now()
                WHERE task_id=(SELECT task_id FROM v2_collection_tasks WHERE watch_id=%s
                ORDER BY created_at DESC LIMIT 1) AND state='cancelled'""",
                (watch_id,),
            )
        return row


def schedule():
    with connect() as conn:
        # One scheduler transaction globally; the partial unique index also prevents overlap.
        conn.execute("SELECT pg_advisory_xact_lock(363006)")
        conn.execute(
            """UPDATE v2_collection_tasks SET state='failed',
            error='{"error_type":"LeaseExhausted"}'::jsonb,updated_at=now()
            WHERE state='running' AND lease_until<now() AND attempts>=3"""
        )
        due = conn.execute(
            """SELECT * FROM v2_watches w WHERE enabled AND next_run_at<=now()
            AND NOT EXISTS(SELECT 1 FROM v2_collection_tasks t WHERE t.watch_id=w.watch_id
                AND t.state IN ('queued','running'))
            ORDER BY next_run_at LIMIT 20 FOR UPDATE"""
        ).fetchall()
        for watch in due:
            conn.execute(
                "INSERT INTO v2_collection_tasks(task_id,watch_id) VALUES (%s,%s)",
                (uuid.uuid4().hex, watch["watch_id"]),
            )
            conn.execute(
                "UPDATE v2_watches SET next_run_at=now()+interval_hours*interval '1 hour' WHERE watch_id=%s",
                (watch["watch_id"],),
            )
    return len(due)


def claim():
    with connect() as conn:
        row = conn.execute(
            """SELECT t.* FROM v2_collection_tasks t JOIN v2_watches w USING(watch_id)
            WHERE w.enabled AND (t.state='queued' OR
                (t.state='running' AND t.lease_until<now() AND t.attempts<3))
            ORDER BY t.created_at,t.task_id LIMIT 1 FOR UPDATE OF t SKIP LOCKED"""
        ).fetchone()
        if not row:
            return None
        token = uuid.uuid4().hex
        conn.execute(
            """UPDATE v2_collection_tasks SET state='running',attempts=attempts+1,
            claim_token=%s,lease_until=now()+interval '5 minutes',updated_at=now() WHERE task_id=%s""",
            (token, row["task_id"]),
        )
        watch = conn.execute(
            "SELECT * FROM v2_watches WHERE watch_id=%s", (row["watch_id"],)
        ).fetchone()
    return {**row, "claim_token": token, "attempts": row["attempts"] + 1, "watch": watch}


def heartbeat(task):
    with connect() as conn:
        return bool(
            conn.execute(
                """UPDATE v2_collection_tasks t SET lease_until=now()+interval '5 minutes',
            updated_at=now() FROM v2_watches w
            WHERE t.watch_id=w.watch_id AND w.enabled AND t.task_id=%s AND t.claim_token=%s
            AND t.state='running' RETURNING t.task_id""",
                (task["task_id"], task["claim_token"]),
            ).fetchone()
        )


def finish(task, state, report=None, error=None):
    if state not in ("completed", "partial", "failed", "cancelled"):
        raise ValueError("Invalid terminal collection state")
    with connect() as conn:
        return bool(
            conn.execute(
                """UPDATE v2_collection_tasks SET state=%s,report=%s,error=%s,lease_until=NULL,
            updated_at=now() WHERE task_id=%s AND claim_token=%s AND state='running'
            RETURNING task_id""",
                (
                    state,
                    Jsonb(report or {}),
                    Jsonb(error) if error else None,
                    task["task_id"],
                    task["claim_token"],
                ),
            ).fetchone()
        )


def tasks(limit=50):
    with connect() as conn:
        return conn.execute(
            """SELECT t.task_id,t.watch_id,w.url,t.state,t.attempts,t.report,t.error,
            t.created_at,t.updated_at FROM v2_collection_tasks t
            JOIN v2_watches w USING(watch_id) ORDER BY t.created_at DESC LIMIT %s""",
            (limit,),
        ).fetchall()


def collector_status(available=None, detail=""):
    with connect() as conn:
        if available is not None:
            conn.execute(
                """INSERT INTO v2_collector_status(name,available,detail) VALUES ('collector',%s,%s)
                ON CONFLICT(name) DO UPDATE SET available=excluded.available,
                detail=excluded.detail,heartbeat=now()""",
                (available, detail),
            )
        return conn.execute(
            """SELECT *,heartbeat>now()-interval '90 seconds' AS online
            FROM v2_collector_status WHERE name='collector'"""
        ).fetchone() or {"online": False, "available": False, "detail": "not_started"}
