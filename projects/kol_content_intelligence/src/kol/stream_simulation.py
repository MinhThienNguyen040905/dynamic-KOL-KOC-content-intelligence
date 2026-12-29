"""Durable paced Drive replay. Each cursor advance and raw outbox event commit together."""

import os
import time
import uuid
from pathlib import Path

from psycopg.types.json import Jsonb

from kol.db import connect
from kol.drive_import import import_run
from kol.media_io import DriveReader
from kol.multimodal import PreparationRequest
from kol.v2_events import ContentEnvelope, ProcessingPolicy
from kol.v2_store import outbox


def create(source_run, limit, interval, policy, continuous=False, *, creator=None):
    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(363018)")
        if conn.execute("""SELECT 1 FROM v2_stream_simulations
            WHERE state IN ('queued','preparing','running','waiting','paused')""").fetchone():
            raise ValueError("simulation_already_active")
        sid = uuid.uuid4().hex
        conn.execute(
            """INSERT INTO v2_stream_simulations
            (simulation_id,run_id,source_run,content_limit,interval_seconds,policy,continuous,
             creator_source,creator_id)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                sid,
                "stream-" + sid,
                source_run,
                limit,
                interval,
                Jsonb(policy.model_dump()),
                continuous,
                *(creator or (None, None)),
            ),
        )
    return sid


def recent_sessions(limit=8):
    with connect() as conn:
        return conn.execute(
            """SELECT simulation_id, source_run, creator_source, creator_id, state, sent,
                      content_limit, continuous, created_at,
                      jsonb_array_length(prepared) AS total
               FROM v2_stream_simulations
               ORDER BY created_at DESC, simulation_id DESC LIMIT %s""",
            (limit,),
        ).fetchall()


def status():
    with connect() as conn:
        row = conn.execute("""SELECT simulation_id,run_id,source_run,state,sent,creator_source,creator_id,
            continuous,next_scan_at,content_limit,interval_seconds,policy,report,error_code,next_send_at,created_at,updated_at,
            jsonb_array_length(prepared) AS total FROM v2_stream_simulations
            ORDER BY created_at DESC LIMIT 1""").fetchone()
        if row:
            row["processing"] = {
                r["state"]: r["n"]
                for r in conn.execute(
                    "SELECT state,count(*) AS n FROM v2_jobs WHERE run_id=%s GROUP BY state",
                    (row["run_id"],),
                )
            }
    return row


def stop(sid):
    with connect() as conn:
        return bool(
            conn.execute(
                """UPDATE v2_stream_simulations SET state='stopped',
            updated_at=now() WHERE simulation_id=%s AND state IN ('queued','preparing','running','waiting','paused')
            RETURNING simulation_id""",
                (sid,),
            ).fetchone()
        )


def pause(sid):
    with connect() as conn:
        return bool(
            conn.execute(
                """UPDATE v2_stream_simulations SET
            resume_state=CASE WHEN state='preparing' THEN 'queued' ELSE state END,
            state='paused',updated_at=now() WHERE simulation_id=%s
            AND state IN ('queued','preparing','running','waiting') RETURNING simulation_id""",
                (sid,),
            ).fetchone()
        )


def resume(sid):
    with connect() as conn:
        return bool(
            conn.execute(
                """UPDATE v2_stream_simulations SET
            state=coalesce(resume_state,'queued'),next_send_at=now(),next_scan_at=now(),
            updated_at=now() WHERE simulation_id=%s AND state='paused'
            RETURNING simulation_id""",
                (sid,),
            ).fetchone()
        )


def prepare_one(reader_factory=DriveReader):
    token = uuid.uuid4().hex
    with connect() as conn:
        row = conn.execute("""SELECT * FROM v2_stream_simulations WHERE state='queued'
            OR (state='preparing' AND lease_until<now())
            OR (state='waiting' AND next_scan_at<=now())
            ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED""").fetchone()
        if not row:
            return False
        conn.execute(
            """UPDATE v2_stream_simulations SET state='preparing',claim_token=%s,
            lease_until=now()+interval '10 minutes',updated_at=now() WHERE simulation_id=%s""",
            (token, row["simulation_id"]),
        )
    try:
        reader = reader_factory()
        if row["continuous"] and row["report"] and row["report"].get("accepted", 1000) < 1000:
            folders = [
                f
                for f in reader.children(reader.root_id)
                if f["name"] == row["source_run"]
                and f["mimeType"] == "application/vnd.google-apps.folder"
            ]
            files = reader.children(folders[0]["id"]) if len(folders) == 1 else []
            content = [f for f in files if f["name"] == "content.jsonl"]
            if len(content) == 1 and content[0].get("sha256Checksum") == row["report"].get(
                "source_sha256"
            ):
                with connect() as conn:
                    conn.execute(
                        """UPDATE v2_stream_simulations SET state='waiting',
                        next_scan_at=now()+interval '60 seconds',updated_at=now()
                        WHERE simulation_id=%s AND state='preparing' AND claim_token=%s""",
                        (row["simulation_id"], token),
                    )
                return True
        root = Path(os.getenv("V2_MEDIA_ROOT", "data/raw")) / "simulations"
        target = root / row["simulation_id"] / token
        previous = row["prepared"] or []
        excluded = {
            (r["content"]["source"], r["content"]["source_id"], r["content"]["source_revision"])
            for r in previous
        }
        arguments = {"exclude_records": excluded} if row["continuous"] else {}
        if row["creator_id"] is not None:
            arguments["creator_filter"] = (row["creator_source"], row["creator_id"])
        report = import_run(
            reader,
            row["source_run"],
            row["run_id"],
            target,
            limit=1000 if row["continuous"] else row["content_limit"],
            **arguments,
        )
        requests = [
            PreparationRequest.model_validate_json(line).model_dump(mode="json")
            for line in (target / "multimodal.jsonl").read_text(encoding="utf8").splitlines()
            if line.strip()
        ]
        with connect() as conn:
            conn.execute(
                """UPDATE v2_stream_simulations SET prepared=%s,report=%s,
                state=%s,error_code=%s,next_send_at=now(),
                next_scan_at=now()+interval '60 seconds',updated_at=now()
                WHERE simulation_id=%s AND state='preparing' AND claim_token=%s""",
                (
                    Jsonb(previous + requests),
                    Jsonb(report),
                    "running" if requests else ("waiting" if row["continuous"] else "failed"),
                    None if requests or row["continuous"] else "no_valid_posts",
                    row["simulation_id"],
                    token,
                ),
            )
    except Exception as exc:
        with connect() as conn:
            conn.execute(
                """UPDATE v2_stream_simulations SET state=%s,error_code=%s,
                next_scan_at=now()+interval '60 seconds',updated_at=now()
                WHERE simulation_id=%s AND state='preparing' AND claim_token=%s""",
                (
                    "waiting" if row["continuous"] else "failed",
                    type(exc).__name__,
                    row["simulation_id"],
                    token,
                ),
            )
    return True


def send_one():
    with connect() as conn:
        row = conn.execute("""SELECT * FROM v2_stream_simulations WHERE state='running'
            AND next_send_at<=now() ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED""").fetchone()
        if not row:
            return False
        # Leave room for normal ingestion and CPU inference.
        pending = conn.execute("""SELECT count(*) AS n FROM v2_jobs
            WHERE state IN ('queued','running','awaiting_sink')""").fetchone()["n"]
        if pending >= 100:
            return False
        request = PreparationRequest.model_validate(row["prepared"][row["sent"]])
        envelope = ContentEnvelope(
            run_id=row["run_id"],
            mode="replay",
            request=request,
            policy=ProcessingPolicy.model_validate(row["policy"]),
        )
        outbox(conn, "content.v2.raw", envelope.job_id, envelope.model_dump(mode="json"))
        count = row["sent"] + 1
        conn.execute(
            """UPDATE v2_stream_simulations SET sent=%s,state=%s,
            next_send_at=now()+(interval_seconds * interval '1 second'),updated_at=now()
            WHERE simulation_id=%s""",
            (
                count,
                ("waiting" if row["continuous"] else "sent")
                if count == len(row["prepared"])
                else "running",
                row["simulation_id"],
            ),
        )
    return True


def main():
    while True:
        try:
            prepare_one()
            send_one()
        except Exception as exc:
            print("stream_simulation_error=" + type(exc).__name__, flush=True)
        time.sleep(1)


if __name__ == "__main__":
    main()
