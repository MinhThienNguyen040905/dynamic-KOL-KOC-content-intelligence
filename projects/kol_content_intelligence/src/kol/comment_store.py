"""Independent comment queue, immutable observations, API budget and read-only profiles."""

import os
import uuid
from collections import Counter

from psycopg.types.json import Jsonb

from kol.comment_model import BATCH_SIZE, DAILY_REQUEST_CAP, MAX_COMMENTS
from kol.creator_profiles import CANONICAL, account_identity
from kol.db import connect
from kol.multimodal import digest


def enabled():
    return os.getenv("COMMENTS_ENABLED", "0") == "1"


def context_for(post):
    full = "\n".join(str(post.get(k) or "") for k in ("title", "description", "caption", "text"))
    return {
        "text": full[:6000],
        "is_excerpt": len(full) > 6000,
        "source_text_sha256": digest(full),
        "source": post["source"],
        "source_id": post["source_id"],
        "url": post["url"],
        "post_revision": post["source_revision"],
    }


def _enqueue(conn, row):
    previous = conn.execute(
        """SELECT collection_id FROM v2_comment_collections WHERE content_key=%s AND
        (state IN ('queued','running') OR created_at>now()-interval '6 hours')
        ORDER BY created_at DESC LIMIT 1""",
        (row["content_key"],),
    ).fetchone()
    if previous:
        return previous["collection_id"]
    post = row["request"]["content"]
    cid = uuid.uuid4().hex
    conn.execute(
        """INSERT INTO v2_comment_collections(collection_id,content_key,source,source_id,
        creator_id,post_revision,post_context,sample_limit) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            cid,
            row["content_key"],
            row["source"],
            post["source_id"],
            row["creator_id"],
            row["source_revision"],
            Jsonb(context_for(post)),
            MAX_COMMENTS,
        ),
    )
    return cid


def enqueue(content_key):
    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(363010)")
        row = conn.execute(
            CANONICAL + "SELECT * FROM canonical WHERE content_key=%s", (content_key,)
        ).fetchone()
        if not row:
            raise ValueError("content_not_found")
        if row["source"] != "tiktok":
            raise ValueError("source_not_supported")
        return _enqueue(conn, row)


def dispatch(dispatch_id):
    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(363010)")
        previous = conn.execute(
            "SELECT collection_ids FROM v2_comment_dispatches WHERE dispatch_id=%s", (dispatch_id,)
        ).fetchone()
        if previous:
            return previous["collection_ids"]
        rows = conn.execute(
            CANONICAL
            + """SELECT * FROM canonical c WHERE c.source='tiktok'
            AND EXISTS (SELECT 1 FROM v2_collection_items i JOIN v2_collection_tasks t USING(task_id)
              JOIN v2_watches w USING(watch_id) WHERE i.content_key=c.content_key AND w.enabled)
            AND NOT EXISTS (SELECT 1 FROM v2_comment_collections x WHERE x.content_key=c.content_key
              AND (x.state IN ('queued','running') OR x.created_at>now()-interval '6 hours'))
            ORDER BY c.observed_at DESC,c.content_key LIMIT 1"""
        ).fetchall()
        ids = [_enqueue(conn, row) for row in rows]
        conn.execute(
            "INSERT INTO v2_comment_dispatches(dispatch_id,collection_ids) VALUES (%s,%s)",
            (dispatch_id, Jsonb(ids)),
        )
    return ids


def heartbeat(name, details):
    with connect() as conn:
        conn.execute(
            """INSERT INTO v2_comment_workers(name,details) VALUES (%s,%s)
        ON CONFLICT(name) DO UPDATE SET details=excluded.details,heartbeat=now()""",
            (name, Jsonb(details)),
        )


def status():
    with connect() as conn:
        workers = conn.execute("""SELECT *,heartbeat>now()-interval '4 minutes' AS online
            FROM v2_comment_workers ORDER BY name""").fetchall()
        budget = conn.execute("""SELECT count(*) FILTER (WHERE provider='claude') AS attempts,
            count(*) FILTER (WHERE provider='groq') AS groq_attempts FROM v2_comment_attempts
            WHERE budget_day=(now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date""").fetchone()
        states = conn.execute(
            "SELECT state,count(*) AS n FROM v2_comment_jobs GROUP BY state"
        ).fetchall()
    return {
        "enabled": enabled(),
        "workers": workers,
        "requests_today": budget["attempts"],
        "daily_request_cap": DAILY_REQUEST_CAP,
        "groq_requests_today": budget["groq_attempts"],
        "sample_limit": MAX_COMMENTS,
        "batch_size": BATCH_SIZE,
        "budget_timezone": "Asia/Ho_Chi_Minh",
        "job_states": {r["state"]: r["n"] for r in states},
        "supported_sources": ["tiktok"],
        "label_origin": "llm_proposal",
        "review_status": "pending",
    }


def claim_collection():
    with connect() as conn:
        # A failed browser claim is recoverable on the next six-hour sampling window, not a tight retry.
        conn.execute("""UPDATE v2_comment_collections SET state='failed',error_code='collector_interrupted',
            finished_at=now() WHERE state='running' AND lease_until<now()""")
        row = conn.execute("""SELECT * FROM v2_comment_collections WHERE state='queued'
            ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED""").fetchone()
        if not row:
            return None
        token = uuid.uuid4().hex
        conn.execute(
            """UPDATE v2_comment_collections SET state='running',claim_token=%s,
            lease_until=now()+interval '5 minutes' WHERE collection_id=%s""",
            (token, row["collection_id"]),
        )
    return {**row, "claim_token": token}


def finish_collection(task, sample=None, error_code=None):
    with connect() as conn:
        owned = conn.execute(
            """SELECT collection_id FROM v2_comment_collections
            WHERE collection_id=%s AND state='running' AND claim_token=%s FOR UPDATE""",
            (task["collection_id"], task["claim_token"]),
        ).fetchone()
        if not owned:
            return False
        if sample is not None:
            if len(sample["comments"]) > task["sample_limit"]:
                raise ValueError("sample_limit_exceeded")
            for pos, body in enumerate(sample["comments"]):
                if body["post_source_id"] != task["source_id"]:
                    raise ValueError("comment_post_mismatch")
                key = digest([task["source"], task["source_id"], body["source_comment_id"]])
                revision = digest(
                    {k: body.get(k) for k in ("text", "parent_comment_id", "published_at")}
                )
                conn.execute(
                    """INSERT INTO v2_comment_items
                    (collection_id,comment_key,revision,position,body) VALUES (%s,%s,%s,%s,%s)
                    ON CONFLICT DO NOTHING""",
                    (task["collection_id"], key, revision, pos, Jsonb(body)),
                )
        conn.execute(
            """UPDATE v2_comment_collections SET state=%s,report=%s,error_code=%s,
            finished_at=now(),lease_until=NULL WHERE collection_id=%s""",
            (
                "completed" if sample is not None else "failed",
                Jsonb(sample["report"]) if sample else None,
                error_code,
                task["collection_id"],
            ),
        )
    return True


def prepare_jobs(config):
    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(363011)")
        collection = conn.execute(
            CANONICAL
            + """SELECT c.* FROM v2_comment_collections c
            JOIN canonical s ON s.content_key=c.content_key AND s.source_revision=c.post_revision
            WHERE c.state='completed'
            AND EXISTS(SELECT 1 FROM v2_comment_items i WHERE i.collection_id=c.collection_id AND i.job_id IS NULL)
            AND NOT EXISTS(SELECT 1 FROM v2_comment_collections n WHERE n.content_key=c.content_key
                AND (n.created_at,n.collection_id)>(c.created_at,c.collection_id))
            ORDER BY c.created_at LIMIT 1"""
        ).fetchone()
        if not collection:
            return 0
        conn.execute(
            """WITH reusable AS (
            SELECT DISTINCT ON (i.comment_key) i.comment_key,i.job_id,i.ref FROM v2_comment_items i
            JOIN v2_comment_jobs j USING(job_id) JOIN v2_comment_items n
              ON n.comment_key=i.comment_key AND n.revision=i.revision
            WHERE n.collection_id=%s AND n.job_id IS NULL AND j.state='completed'
              AND j.provider_fingerprint=%s AND j.request->>'context_fingerprint'=%s
            ORDER BY i.comment_key,j.finished_at DESC)
            UPDATE v2_comment_items n SET job_id=r.job_id,ref=r.ref FROM reusable r
            WHERE n.collection_id=%s AND n.comment_key=r.comment_key AND n.job_id IS NULL""",
            (
                collection["collection_id"],
                config.fingerprint,
                digest(collection["post_context"]),
                collection["collection_id"],
            ),
        )
        rows = conn.execute(
            """SELECT * FROM v2_comment_items WHERE collection_id=%s AND job_id IS NULL
            ORDER BY comment_key LIMIT %s FOR UPDATE""",
            (collection["collection_id"], BATCH_SIZE),
        ).fetchall()
        if not rows:
            return 0
        context = collection["post_context"]
        items = [
            {
                "ref": "c" + str(n),
                "comment_key": r["comment_key"],
                "revision": r["revision"],
                "text": r["body"]["text"],
            }
            for n, r in enumerate(rows)
        ]
        request = {
            "context": {"text": context["text"], "is_excerpt": context["is_excerpt"]},
            "context_fingerprint": digest(context),
            "items": items,
        }
        job_id = digest({"provider": config.fingerprint, "request": request})
        cached = conn.execute(
            """SELECT job_id FROM v2_comment_jobs WHERE provider_fingerprint=%s
            AND request=%s AND state='completed' ORDER BY finished_at DESC LIMIT 1""",
            (config.fingerprint, Jsonb(request)),
        ).fetchone()
        if cached:
            job_id = cached["job_id"]
        oversized = any(len(i["text"]) > 4000 for i in items)
        conn.execute(
            """INSERT INTO v2_comment_jobs(job_id,provider_fingerprint,request,state,error_code)
            VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
            (
                job_id,
                config.fingerprint,
                Jsonb(request),
                "failed" if oversized else "queued",
                "comment_too_long" if oversized else None,
            ),
        )
        for item in items:
            conn.execute(
                """UPDATE v2_comment_items SET job_id=%s,ref=%s
                WHERE collection_id=%s AND comment_key=%s""",
                (job_id, item["ref"], collection["collection_id"], item["comment_key"]),
            )
    return len(items)


def reserve_request(config, alternatives=()):
    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(363012)")
        conn.execute("""UPDATE v2_comment_jobs SET state='failed',error_code='request_outcome_unknown',
            finished_at=now() WHERE state='running' AND lease_until<now()""")
        conn.execute("""UPDATE v2_comment_attempts a SET state='outcome_unknown',
            error_code='request_outcome_unknown',finished_at=now() FROM v2_comment_jobs j
            WHERE a.attempt_id=j.claim_token AND a.state='reserved' AND j.error_code='request_outcome_unknown'""")
        row = conn.execute(
            CANONICAL
            + """SELECT j.* FROM v2_comment_jobs j WHERE j.state IN ('queued','budget_wait')
            AND j.provider_fingerprint=%s AND EXISTS (
                SELECT 1 FROM v2_comment_items i JOIN v2_comment_collections c USING(collection_id)
                JOIN canonical s ON s.content_key=c.content_key AND s.source_revision=c.post_revision
                WHERE i.job_id=j.job_id AND c.state='completed' AND NOT EXISTS (
                    SELECT 1 FROM v2_comment_collections n WHERE n.content_key=c.content_key
                    AND (n.created_at,n.collection_id)>(c.created_at,c.collection_id)))
            ORDER BY j.created_at LIMIT 1 FOR UPDATE OF j SKIP LOCKED""",
            (config.fingerprint,),
        ).fetchone()
        if not row:
            return None
        providers = ([("claude", config, DAILY_REQUEST_CAP)] if config.key else []) + [
            (p.name, p, p.cap) for p in alternatives
        ]
        chosen = None
        for name, candidate, cap in providers:
            counts = conn.execute(
                """SELECT count(*) FILTER (WHERE budget_day=
                (now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date) AS n,
                max(retry_at)-now() AS delay FROM v2_comment_attempts WHERE provider=%s""",
                (name,),
            ).fetchone()
            if cap is not None and counts["n"] >= cap:
                continue
            delay = counts["delay"]
            if delay and delay.total_seconds() > 0:
                if name == "groq" and delay.total_seconds() <= 60:
                    break
                continue
            if (
                name == "local"
                and conn.execute("""SELECT EXISTS (
                SELECT 1 FROM v2_jobs WHERE state IN ('queued','running')) AS busy""").fetchone()[
                    "busy"
                ]
            ):
                break
            chosen = candidate
            break
        if chosen is None:
            conn.execute(
                "UPDATE v2_comment_jobs SET state='budget_wait' WHERE job_id=%s", (row["job_id"],)
            )
            return None
        token = uuid.uuid4().hex
        # Committed before HTTP: even a timeout/crash consumes one attempt. Never auto-resend it.
        conn.execute(
            """INSERT INTO v2_comment_attempts(attempt_id,job_id,budget_day,provider)
            VALUES (%s,%s,(now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date,%s)""",
            (token, row["job_id"], name),
        )
        conn.execute(
            """UPDATE v2_comment_jobs SET state='running',claim_token=%s,
            lease_until=now()+interval '3 minutes' WHERE job_id=%s""",
            (token, row["job_id"]),
        )
    return {**row, "claim_token": token, "provider": name, "config": chosen}


def finish_request(task, result=None, error=None):
    code = getattr(error, "code", "external_worker_error") if error else None
    with connect() as conn:
        cooldown = None
        if getattr(error, "http_status", None) in (402, 429) and task.get("provider") in (
            "claude",
            "groq",
        ):
            value = getattr(error, "retry_after", None)
            try:
                cooldown = max(1, min(86400, int(float(value))))
            except (ValueError, TypeError, OverflowError):
                cooldown = 60 if task["provider"] == "groq" and error.http_status == 429 else 86400
        owned = conn.execute(
            """UPDATE v2_comment_jobs SET state=%s,result=%s,error_code=%s,
            lease_until=NULL,finished_at=now() WHERE job_id=%s AND claim_token=%s AND state='running'
            RETURNING job_id""",
            (
                "budget_wait" if cooldown else ("completed" if result is not None else "failed"),
                Jsonb(result) if result else None,
                code,
                task["job_id"],
                task["claim_token"],
            ),
        ).fetchone()
        if not owned:
            return False
        conn.execute(
            """UPDATE v2_comment_attempts SET state=%s,error_code=%s,http_status=%s,
            usage=%s,retry_at=now()+(%s * interval '1 second'),finished_at=now() WHERE attempt_id=%s""",
            (
                "completed" if result is not None else "failed",
                code,
                getattr(error, "http_status", None),
                Jsonb(result.get("usage", {})) if result else None,
                cooldown,
                task["claim_token"],
            ),
        )
    return True


def retry_job(job_id):
    """Explicit retry only; keep the failed attempt/history and recheck current source/sample."""
    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(363011)")
        job = conn.execute(
            "SELECT * FROM v2_comment_jobs WHERE job_id=%s AND state='failed'", (job_id,)
        ).fetchone()
        worker = conn.execute("""SELECT details FROM v2_comment_workers WHERE name='external_api'
            AND heartbeat>now()-interval '4 minutes'""").fetchone()
        if not job or not worker or not worker["details"].get("configured"):
            raise ValueError("retry_unavailable")
        items = conn.execute(
            CANONICAL
            + """SELECT i.collection_id,i.comment_key FROM v2_comment_items i
            JOIN v2_comment_collections c USING(collection_id)
            JOIN canonical s ON s.content_key=c.content_key AND s.source_revision=c.post_revision
            WHERE i.job_id=%s AND c.state='completed' AND NOT EXISTS (
                SELECT 1 FROM v2_comment_collections n WHERE n.content_key=c.content_key
                AND (n.created_at,n.collection_id)>(c.created_at,c.collection_id))""",
            (job_id,),
        ).fetchall()
        if not items:
            raise ValueError("stale_or_already_retried")
        new_id = digest({"retry_of": job_id, "nonce": uuid.uuid4().hex})
        conn.execute(
            "INSERT INTO v2_comment_jobs(job_id,provider_fingerprint,request) VALUES (%s,%s,%s)",
            (new_id, worker["details"]["provider_fingerprint"], Jsonb(job["request"])),
        )
        for item in items:
            conn.execute(
                "UPDATE v2_comment_items SET job_id=%s WHERE collection_id=%s AND comment_key=%s",
                (new_id, item["collection_id"], item["comment_key"]),
            )
    return new_id


def progress(collection_id):
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM v2_comment_collections WHERE collection_id=%s", (collection_id,)
        ).fetchone()
        if not row:
            return None
        counts = conn.execute(
            """SELECT count(*) AS sampled,
            count(*) FILTER(WHERE j.state='completed') AS completed,
            count(*) FILTER(WHERE j.state='failed') AS failed,
            count(*) FILTER(WHERE j.state='budget_wait') AS budget_wait
            FROM v2_comment_items i LEFT JOIN v2_comment_jobs j USING(job_id) WHERE collection_id=%s""",
            (collection_id,),
        ).fetchone()
    return {
        k: v
        for k, v in {
            **row,
            "processing": counts,
            "complete": row["state"] == "completed" and counts["sampled"] == counts["completed"],
        }.items()
        if k not in ("claim_token", "post_context")
    }


def _account_filter(creator_key):
    if not creator_key:
        return None
    if creator_key.startswith("p1-"):
        from kol.identity_links import person_accounts

        keys, _, _ = person_accounts(creator_key)
        return [account_identity(k) for k in keys]
    return [account_identity(creator_key)]


def profile(creator_key=None, content_key=None):
    accounts = _account_filter(creator_key)
    with connect() as conn:
        account_sql = (
            ""
            if accounts is None
            else " WHERE ("
            + " OR ".join("(c.source=%s AND c.creator_id=%s)" for _ in accounts)
            + ")"
        )
        params = [] if accounts is None else [value for account in accounts for value in account]
        if content_key:
            account_sql += (" AND " if account_sql else " WHERE ") + "c.content_key=%s"
            params.append(content_key)
        posts = conn.execute(
            CANONICAL
            + """SELECT c.content_key,c.source,c.creator_id,c.request,
            x.collection_id,x.state AS collection_state,x.report,x.error_code,x.created_at AS collected_at,
            x.post_revision FROM canonical c LEFT JOIN LATERAL (
                SELECT * FROM v2_comment_collections x WHERE x.content_key=c.content_key
                ORDER BY created_at DESC,collection_id DESC LIMIT 1) x ON true
            """
            + account_sql
            + " ORDER BY c.published_at DESC LIMIT 500",
            params,
        ).fetchall()
        post_processing = {}
        failed_jobs = {}
        evidence, groups = [], {}
        totals = Counter()
        for post in posts:
            stale = post["post_revision"] != post["request"]["content"]["source_revision"]
            if not post["collection_id"] or post["collection_state"] != "completed" or stale:
                continue
            items = conn.execute(
                """SELECT i.*,j.state AS analysis_state,j.result,j.provider_fingerprint
                FROM v2_comment_items i LEFT JOIN v2_comment_jobs j USING(job_id)
                WHERE collection_id=%s ORDER BY position""",
                (post["collection_id"],),
            ).fetchall()
            totals["sampled"] += len(items)
            post_processing[post["content_key"]] = dict(
                Counter(item["analysis_state"] or "queued" for item in items)
            )
            failed_jobs[post["content_key"]] = sorted(
                {item["job_id"] for item in items if item["analysis_state"] == "failed"}
            )
            for item in items:
                if item["analysis_state"] != "completed":
                    totals["unprocessed"] += 1
                    continue
                result = item["result"]
                decision = next(d for d in result["comments"] if d["ref"] == item["ref"])
                totals[decision["status"]] += 1
                evidence.append(
                    {
                        "content_key": post["content_key"],
                        "comment_key": item["comment_key"],
                        "text": item["body"]["text"],
                        "published_at": item["body"]["published_at"],
                        "observed_at": item["body"]["observed_at"],
                        "decision": decision,
                        "model": result["requested_model"],
                        "provider_fingerprint": result.get(
                            "provider_fingerprint", item["provider_fingerprint"]
                        ),
                    }
                )
                seen = set()
                for opinion in decision["opinions"]:
                    key = (
                        result.get("provider_fingerprint", item["provider_fingerprint"]),
                        opinion["target"],
                        opinion["aspect"],
                        opinion["sentiment"],
                    )
                    if key in seen:
                        continue
                    seen.add(key)
                    group = groups.setdefault(
                        key,
                        {
                            "provider_fingerprint": key[0],
                            "target": key[1],
                            "aspect": key[2],
                            "sentiment": key[3],
                            "comments": 0,
                            "posts": set(),
                        },
                    )
                    group["comments"] += 1
                    group["posts"].add(post["content_key"])
        output_posts = []
        for p in posts:
            post = p["request"]["content"]
            output_posts.append(
                {
                    k: p[k]
                    for k in (
                        "content_key",
                        "source",
                        "creator_id",
                        "collection_id",
                        "collection_state",
                        "report",
                        "error_code",
                        "collected_at",
                    )
                }
                | {
                    "title": post.get("title")
                    or post.get("caption")
                    or post.get("description")
                    or post["source_id"],
                    "url": post["url"],
                    "stale": p["collection_id"] is not None
                    and p["post_revision"] != post["source_revision"],
                    "processing": post_processing.get(p["content_key"], {}),
                    "failed_jobs": failed_jobs.get(p["content_key"], []),
                }
            )
    return {
        "creator_key": creator_key,
        "totals": dict(totals),
        "posts": output_posts,
        "groups": [{**g, "posts": len(g["posts"])} for g in groups.values()],
        "evidence": evidence[:500],
        "sampling_policy": "platform_default_top_level",
        "label_origin": "llm_proposal",
        "review_status": "pending",
        "scope": "latest_sample_per_post_current_source_revision",
        "post_limit": 500,
    }
