"""Small read-only dashboard snapshot, separating original posts from job history."""

from kol import v2_store
from kol.creator_profiles import CANONICAL
from kol.db import connect
from kol.post_preview import thumbnail_url
from kol.streaming_profiles import lock_content
from kol.v2_events import ContentEnvelope, ProcessingPolicy

FAILED = "state='failed'"
NEEDS_REVIEW = "state='completed' AND result->'result'->'analysis'->>'status'='needs_review'"

RECENT_POSTS = (
    CANONICAL
    + """SELECT content_key,source,state,updated_at,desired_job_id,
      request->'content'->>'url' AS url,
      coalesce(result->'request',request)->'content'->'media' AS media,
      coalesce(nullif(request->'content'->>'title',''),
        nullif(request->'content'->>'text',''),nullif(request->'content'->>'caption',''),
        'Bài đăng chưa có tiêu đề') AS title FROM canonical """
)


def attention_posts(limit, offset):
    with connect() as conn:
        rows = conn.execute(
            CANONICAL
            + f"""SELECT content_key,run_id,desired_job_id,source,updated_at,
            coalesce(nullif(request->'content'->>'title',''),
                nullif(request->'content'->>'caption',''),nullif(request->'content'->>'text',''),
                'Bài đăng chưa có tiêu đề') AS title,
            CASE WHEN {FAILED} THEN 'failed' ELSE 'needs_review' END AS status,
            error->>'error_type' AS error_type,error->>'http_status' AS http_status
            FROM canonical WHERE ({FAILED}) OR ({NEEDS_REVIEW})
            ORDER BY updated_at DESC NULLS LAST,content_key LIMIT %s OFFSET %s""",
            (limit + 1, offset),
        ).fetchall()
    return {"items": rows[:limit], "has_more": len(rows) > limit}


def reprocess_attention_post(job_id):
    with connect() as conn:
        job = conn.execute(
            "SELECT content_key,policy FROM v2_jobs WHERE job_id=%s", (job_id,)
        ).fetchone()
        if job is None:
            return None
        lock_content(conn, job["content_key"])
        row = conn.execute(
            CANONICAL
            + f"""SELECT run_id,desired_job_id,request,result,
              (({FAILED}) OR ({NEEDS_REVIEW})) AS needs_attention
            FROM canonical WHERE content_key=%s""",
            (job["content_key"],),
        ).fetchone()
        if not row or row["desired_job_id"] != job_id or not row["needs_attention"]:
            return {"state": "not_current"}
        policy = ProcessingPolicy.model_validate(job["policy"]).model_copy(
            update={"reprocess_key": "attention-" + job_id}
        )
        envelope = ContentEnvelope(
            run_id=row["run_id"],
            request=(row["result"] or {}).get("request") or row["request"],
            policy=policy,
        )
        return v2_store.submit(envelope, connection=conn)


def snapshot():
    with connect() as conn:
        current = conn.execute(
            CANONICAL
            + f"""SELECT count(*) AS total,
              count(*) FILTER(WHERE state='completed') AS completed,
              count(*) FILTER(WHERE {FAILED}) AS failed,
              count(*) FILTER(WHERE {NEEDS_REVIEW}) AS needs_review,
              count(DISTINCT (source,creator_id)) AS accounts
            FROM canonical"""
        ).fetchone()
        processing = conn.execute(
            """WITH active AS (
              SELECT content_key,CASE WHEN bool_or(state='running') THEN 'running'
                WHEN bool_or(state='awaiting_sink') THEN 'awaiting_sink' ELSE 'queued' END AS state
              FROM v2_jobs WHERE state IN ('queued','running','awaiting_sink') GROUP BY content_key
            ) SELECT state,count(*) AS contents FROM active GROUP BY state"""
        ).fetchall()
        recent = conn.execute(
            RECENT_POSTS
            + """ORDER BY CASE state WHEN 'running' THEN 0 WHEN 'awaiting_sink' THEN 1
              WHEN 'queued' THEN 2 WHEN 'failed' THEN 3 ELSE 4 END,updated_at DESC NULLS LAST
            LIMIT 6"""
        ).fetchall()
        recent_results = conn.execute(
            RECENT_POSTS
            + """WHERE state IN ('completed','failed')
            ORDER BY updated_at DESC NULLS LAST,content_key LIMIT 6"""
        ).fetchall()
        active_items = conn.execute(
            """WITH active AS (
              SELECT *,row_number() OVER (PARTITION BY content_key ORDER BY
                CASE state WHEN 'running' THEN 0 WHEN 'awaiting_sink' THEN 1 ELSE 2 END,
                created_at,job_id) AS rank
              FROM v2_jobs WHERE state IN ('queued','running','awaiting_sink')
            ) SELECT content_key,job_id AS desired_job_id,state,updated_at,created_at,
                request->'content'->>'source' AS source,
                request->'content'->>'creator_id' AS creator_id,
                request->'content'->>'url' AS url,
                coalesce(result->'request',request)->'content'->'media' AS media,
                coalesce(nullif(request->'content'->>'title',''),
                  nullif(request->'content'->>'caption',''),
                  nullif(request->'content'->>'text',''),'Bài đăng chưa có tiêu đề') AS title
              FROM active WHERE rank=1 ORDER BY
                CASE state WHEN 'running' THEN 0 WHEN 'awaiting_sink' THEN 1 ELSE 2 END,
                created_at,content_key LIMIT 20"""
        ).fetchall()
        for item in recent + active_items + recent_results:
            content = {"media": item.pop("media") or []}
            item["thumbnail_url"] = thumbnail_url(content, item.pop("desired_job_id"))
        watches = conn.execute(
            """SELECT count(*) FILTER(WHERE enabled) AS enabled,
              min(next_run_at) FILTER(WHERE enabled) AS next_run_at FROM v2_watches"""
        ).fetchone()
        checked_at = conn.execute("SELECT now() AS value").fetchone()["value"]
    return {
        "checked_at": checked_at,
        "scope": "global_current_original_contents",
        "current": current,
        "processing": {row["state"]: row["contents"] for row in processing},
        "recent": recent,
        "recent_results": recent_results,
        "active_items": active_items,
        "watches": watches,
    }
