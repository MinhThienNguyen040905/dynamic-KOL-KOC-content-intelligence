"""Read-only account profiles across V2 runs; source records and jobs stay intact."""

import base64
import binascii
import json
import re
from urllib.parse import unquote, urlsplit

from kol.db import connect
from kol.source_profiles import public_avatar_url
from kol.v2_store import summarize


def account_key(source, creator_id):
    """Versioned, reversible identity of an exact platform/account pair, never a name match."""
    raw = json.dumps([source, creator_id], ensure_ascii=False, separators=(",", ":")).encode()
    return "v1-" + base64.urlsafe_b64encode(raw).decode().rstrip("=")


def account_identity(key):
    try:
        if not key.startswith("v1-"):
            raise ValueError("Unknown account key version")
        value = json.loads(
            base64.b64decode(key[3:] + "=" * (-len(key[3:]) % 4), altchars=b"-_", validate=True)
        )
        if (
            not isinstance(value, list)
            or len(value) != 2
            or any(not isinstance(v, str) or not v for v in value)
            or account_key(*value) != key
        ):
            raise ValueError("Invalid account identity")
        return tuple(value)
    except (ValueError, UnicodeError, binascii.Error) as exc:
        raise ValueError("Invalid creator key") from exc


# Rank before creator/date/version filtering: an older run cannot resurrect an old
# revision or previous creator attribution. Completion time must not rank revisions.
CANONICAL = """
WITH ranked AS (
    SELECT c.*, j.state,j.result,j.error,j.updated_at,j.sequence,
        row_number() OVER (PARTITION BY c.content_key
            ORDER BY c.observed_at DESC,j.sequence DESC NULLS LAST,c.run_id DESC) AS rank
    FROM v2_contents c LEFT JOIN v2_jobs j ON j.job_id=c.desired_job_id
), canonical AS (SELECT * FROM ranked WHERE rank=1)
"""


def display_name(source, creator_id, url=""):
    """Use the public handle from an observed TikTok post URL as a display fallback."""
    parsed = urlsplit(url)
    if source == "tiktok" and parsed.scheme == "https" and parsed.hostname == "www.tiktok.com":
        match = re.fullmatch(r"/@([^/]+)/video/[0-9]+/?", parsed.path)
        if match:
            handle = unquote(match.group(1))
            if re.fullmatch(r"[A-Za-z0-9_.]{1,100}", handle):
                return "@" + handle
    return creator_id


def unfollowed_accounts(conn):
    rows = conn.execute(
        """WITH watch_accounts AS (
            SELECT w.removed_at,p.creator_key
            FROM v2_watches w JOIN v2_account_profiles p ON p.url=w.url AND p.source=w.source
            UNION ALL
            SELECT w.removed_at,i.creator_key
            FROM v2_watches w JOIN v2_collection_tasks t USING(watch_id)
            JOIN v2_collection_items i USING(task_id)
            WHERE i.disposition='accepted' AND i.creator_key IS NOT NULL
            UNION ALL
            SELECT w.removed_at,p.creator_key
            FROM v2_watches w JOIN v2_collection_tasks t USING(watch_id)
            JOIN v2_account_profiles p ON p.creator_key=t.report->'profile'->>'creator_key'
            WHERE p.source=w.source
        )
        SELECT creator_key FROM watch_accounts GROUP BY creator_key
        HAVING bool_and(removed_at IS NOT NULL)"""
    )
    return {row["creator_key"] for row in rows}


def creators(search="", limit=100, offset=0, *, hide_unfollowed=False, source=None):
    with connect() as conn:
        hidden = (
            [account_identity(key) for key in unfollowed_accounts(conn)] if hide_unfollowed else []
        )
        rows = conn.execute(
            CANONICAL
            + """
            , memberships AS (
                SELECT k.source,k.creator_id,count(DISTINCT c.run_id) AS run_count
                FROM canonical k JOIN v2_contents c ON c.content_key=k.content_key
                    AND c.source=k.source AND c.creator_id=k.creator_id
                GROUP BY k.source,k.creator_id
            )
            SELECT k.source,k.creator_id,count(*) AS total_contents,
                p.display_name AS profile_name,p.snapshot->>'avatar_url' AS profile_avatar,
                (array_agg(k.request->'content'->>'url' ORDER BY k.observed_at DESC))[1] AS source_url,
                count(*) FILTER(WHERE k.state='completed') AS completed,
                count(*) FILTER(WHERE k.state='failed') AS failed,
                count(*) FILTER(WHERE k.state='queued') AS queued,
                count(*) FILTER(WHERE k.state='running') AS running,
                count(*) FILTER(WHERE k.state='awaiting_sink') AS awaiting_sink,
                min(k.published_at) AS first_published_at,max(k.published_at) AS last_published_at,
                max(k.observed_at) AS last_observed_at,m.run_count
            FROM canonical k JOIN memberships m USING(source,creator_id)
            LEFT JOIN v2_account_profiles p ON p.source=k.source AND p.creator_id=k.creator_id
            WHERE (position(lower(%s) in lower(k.creator_id))>0
                OR position(lower(%s) in lower(k.source))>0
                OR position(lower(%s) in lower(p.display_name))>0
                OR position(lower(%s) in lower(k.request->'content'->>'url'))>0)
            AND (%s::text IS NULL OR k.source=%s)
            AND NOT EXISTS (
                SELECT 1 FROM unnest(%s::text[],%s::text[]) AS hidden(source,creator_id)
                WHERE hidden.source=k.source AND hidden.creator_id=k.creator_id
            )
            GROUP BY k.source,k.creator_id,m.run_count,p.display_name,p.snapshot->>'avatar_url'
            ORDER BY max(k.observed_at) DESC,k.source,k.creator_id LIMIT %s OFFSET %s
            """,
            (
                search,
                search,
                search,
                search,
                source,
                source,
                [platform for platform, _ in hidden],
                [creator_id for _, creator_id in hidden],
                limit,
                offset,
            ),
        ).fetchall()
    for row in rows:
        source, creator_id = row["source"], row["creator_id"]
        row["creator_key"] = account_key(source, creator_id)
        row["display_name"] = row.pop("profile_name") or display_name(
            source, creator_id, row["source_url"] or ""
        )
        row["avatar_url"] = public_avatar_url(source, row.pop("profile_avatar"))
    return rows


def rows_for_account(key, since=None, until=None, taxonomy_version=None, model_version=None):
    source, creator_id = account_identity(key)
    historical = bool(taxonomy_version or model_version)
    # A historical version must belong to the latest source revision and the same
    # account. A missing version stays uncovered, rather than falling back to old text.
    history = (
        """
        LEFT JOIN LATERAL (
            SELECT DISTINCT ON (
                j.result->'result'->'analysis'->>'taxonomy_id',
                j.result->'result'->'analysis'->>'taxonomy_version',
                j.result->'result'->'analysis'->>'model_version')
                j.run_id,j.job_id,j.state,j.result,j.error,j.updated_at
            FROM v2_jobs j WHERE j.content_key=c.content_key AND j.state='completed'
                AND j.request->'content'->>'source'=c.source
                AND j.request->'content'->>'creator_id'=c.creator_id
                AND j.request->'content'->>'source_revision'=c.source_revision
                AND (%s::text IS NULL OR j.result->'result'->'analysis'->>'taxonomy_version'=%s)
                AND (%s::text IS NULL OR j.result->'result'->'analysis'->>'model_version'=%s)
            ORDER BY j.result->'result'->'analysis'->>'taxonomy_id',
                j.result->'result'->'analysis'->>'taxonomy_version',
                j.result->'result'->'analysis'->>'model_version',j.sequence DESC
        ) h ON true
    """
        if historical
        else ""
    )
    selection = (
        """
        COALESCE(h.run_id,c.run_id) AS run_id,COALESCE(h.job_id,c.desired_job_id) AS desired_job_id,
        COALESCE(h.state,c.state) AS state,h.result,h.error,COALESCE(h.updated_at,c.updated_at) AS updated_at
    """
        if historical
        else """
        c.run_id,c.desired_job_id,c.state,c.result,c.error,c.updated_at
    """
    )
    params = []
    if historical:
        params.extend([taxonomy_version, taxonomy_version, model_version, model_version])
    params.extend([source, creator_id, since, since, until, until])
    with connect() as conn:
        return conn.execute(
            CANONICAL
            + """
            SELECT c.content_key,c.source,c.creator_id,c.source_revision,c.published_at,
                c.observed_at,c.request,c.run_id AS current_run_id,
            """
            + selection
            + """, membership.run_ids
            FROM canonical c """
            + history
            + """
            CROSS JOIN LATERAL (
                SELECT array_agg(DISTINCT m.run_id ORDER BY m.run_id) AS run_ids
                FROM v2_contents m WHERE m.content_key=c.content_key
                    AND m.source=c.source AND m.creator_id=c.creator_id
            ) membership
            WHERE c.source=%s AND c.creator_id=%s
                AND (%s::timestamptz IS NULL OR c.published_at >= %s)
                AND (%s::timestamptz IS NULL OR c.published_at < %s)
            ORDER BY c.published_at DESC,c.content_key
            """,
            params,
        ).fetchall()


def exists(key):
    source, creator_id = account_identity(key)
    with connect() as conn:
        return bool(
            conn.execute(
                CANONICAL + "SELECT 1 FROM canonical WHERE source=%s AND creator_id=%s LIMIT 1",
                (source, creator_id),
            ).fetchone()
        )


def profile(key, since=None, until=None, taxonomy_version=None, model_version=None, node_id=None):
    rows = rows_for_account(key, since, until, taxonomy_version, model_version)
    result = summarize(rows, taxonomy_version, model_version, node_id)
    source, creator_id = account_identity(key)
    with connect() as conn:
        public = (
            conn.execute(
                """SELECT display_name,snapshot->>'avatar_url' AS avatar_url
            FROM v2_account_profiles WHERE creator_key=%s""",
                (key,),
            ).fetchone()
            or {}
        )
    result["creator"] = {
        "creator_key": key,
        "source": source,
        "creator_id": creator_id,
        "display_name": public.get("display_name")
        or display_name(source, creator_id, rows[0]["request"]["content"]["url"] if rows else ""),
        "avatar_url": public_avatar_url(source, public.get("avatar_url")),
    }
    result["scope"] = "creator_across_runs"
    result["run_ids"] = sorted({run for row in rows for run in row["run_ids"]})
    # Coverage refers to version-matching results before the topic-node filter.
    result["coverage"] = {
        "total_contents": len({row["content_key"] for row in rows}),
        "with_analysis": len(
            {
                row["content_key"]
                for row in rows
                if row["state"] == "completed" and row.get("result")
            }
        ),
    }
    return result


def jobs(key, limit=100):
    source, creator_id = account_identity(key)
    with connect() as conn:
        return conn.execute(
            """SELECT job_id,run_id,content_key,state,error,attempts,updated_at
            FROM v2_jobs WHERE request->'content'->>'source'=%s
                AND request->'content'->>'creator_id'=%s
            ORDER BY sequence DESC LIMIT %s""",
            (source, creator_id, limit),
        ).fetchall()


def content_detail(key, content_key):
    source, creator_id = account_identity(key)
    with connect() as conn:
        current = conn.execute(
            CANONICAL
            + """
            SELECT * FROM canonical WHERE content_key=%s AND source=%s AND creator_id=%s
            """,
            (content_key, source, creator_id),
        ).fetchone()
        if current is None:
            return None
        membership = conn.execute(
            """SELECT run_id,source_revision,observed_at,desired_job_id FROM v2_contents
            WHERE content_key=%s AND source=%s AND creator_id=%s
            ORDER BY observed_at DESC,run_id""",
            (content_key, source, creator_id),
        ).fetchall()
        history = conn.execute(
            """SELECT * FROM v2_jobs WHERE content_key=%s
            AND request->'content'->>'source'=%s AND request->'content'->>'creator_id'=%s
            ORDER BY sequence DESC""",
            (content_key, source, creator_id),
        ).fetchall()
        imports = conn.execute(
            """SELECT i.import_id,i.run_id,i.source_run,i.state,i.created_at FROM v2_imports i
            WHERE EXISTS (
                SELECT 1 FROM v2_jobs j WHERE j.content_key=%s
                AND j.request->'content'->>'source'=%s
                AND j.request->'content'->>'creator_id'=%s AND j.run_id=i.run_id
                AND (i.report->'jobs') @> jsonb_build_array(jsonb_build_object('job_id',j.job_id))
            ) ORDER BY i.created_at DESC,i.import_id""",
            (content_key, source, creator_id),
        ).fetchall()
        collections = conn.execute(
            """SELECT t.task_id,t.state,w.url,t.created_at,i.raw_sha256,i.line_number
            FROM v2_collection_items i JOIN v2_collection_tasks t USING(task_id)
            JOIN v2_watches w USING(watch_id)
            WHERE i.content_key=%s AND i.creator_key=%s AND i.disposition='accepted'
            ORDER BY t.created_at DESC""",
            (content_key, key),
        ).fetchall()
    return {
        "content": current,
        "history": history,
        "memberships": membership,
        "imports": imports,
        "collections": collections,
    }
