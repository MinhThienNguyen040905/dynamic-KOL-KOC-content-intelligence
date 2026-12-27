"""Small read-only dashboard snapshot, separating original posts from job history."""

from kol.creator_profiles import CANONICAL
from kol.db import connect
from kol.post_preview import thumbnail_url

RECENT_POSTS = (
    CANONICAL
    + """SELECT content_key,source,state,updated_at,desired_job_id,
      request->'content'->>'url' AS url,
      coalesce(result->'request',request)->'content'->'media' AS media,
      coalesce(nullif(request->'content'->>'title',''),
        nullif(request->'content'->>'text',''),nullif(request->'content'->>'caption',''),
        'Bài đăng chưa có tiêu đề') AS title FROM canonical """
)


def snapshot():
    with connect() as conn:
        current = conn.execute(
            CANONICAL
            + """SELECT count(*) AS total,
              count(*) FILTER(WHERE state='completed') AS completed,
              count(*) FILTER(WHERE state='failed') AS failed,
              count(*) FILTER(WHERE state='completed' AND
                result->'result'->'analysis'->>'status'='needs_review') AS needs_review,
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
