"""Transactional current-source contributions and incremental daily topic counts."""

from datetime import timedelta, timezone

from psycopg.types.json import Jsonb

from kol.db import connect


def lock_content(conn, key):
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("profile:" + key,))


def refresh(conn, key):
    """Caller holds lock_content before changing jobs/source; runs in its transaction."""
    row = conn.execute(
        """SELECT c.*,j.state,j.result FROM v2_contents c
        LEFT JOIN v2_jobs j ON j.job_id=c.desired_job_id WHERE c.content_key=%s
        ORDER BY c.observed_at DESC,j.sequence DESC NULLS LAST,c.run_id DESC LIMIT 1""",
        (key,),
    ).fetchone()
    old = conn.execute(
        "SELECT * FROM v2_profile_contributions WHERE content_key=%s", (key,)
    ).fetchone()
    if old and row and row["state"] == "completed" and old["job_id"] == row["desired_job_id"]:
        return
    # Serialize only accounts affected by this move, in stable order. Cross-content
    # reattribution must not lock X->Y and Y->X buckets in opposite orders.
    accounts = {(r["source"], r["creator_id"]) for r in (old, row) if r}
    for source, creator in sorted(accounts):
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
            ("profile-account:" + source + ":" + creator,),
        )
    if old:
        change_buckets(conn, old, -1)
        conn.execute("DELETE FROM v2_profile_contributions WHERE content_key=%s", (key,))
    if not row or row["state"] != "completed" or not row["result"]:
        return
    a = row["result"]["result"]["analysis"]
    new = {
        "content_key": key,
        "job_id": row["desired_job_id"],
        "source": row["source"],
        "creator_id": row["creator_id"],
        "published_day": row["published_at"].astimezone(timezone(timedelta(hours=7))).date(),
        "taxonomy_id": a["taxonomy_id"],
        "taxonomy_version": a["taxonomy_version"],
        "model_version": a["model_version"],
        "status": a["status"],
        "nodes": sorted({node for path in a["topic_paths"] for node in path}),
    }
    conn.execute(
        """INSERT INTO v2_profile_contributions
        (content_key,job_id,source,creator_id,published_day,taxonomy_id,taxonomy_version,
        model_version,status,nodes) VALUES (%(content_key)s,%(job_id)s,%(source)s,%(creator_id)s,
        %(published_day)s,%(taxonomy_id)s,%(taxonomy_version)s,%(model_version)s,%(status)s,%(nodes)s)""",
        {**new, "nodes": Jsonb(new["nodes"])},
    )
    change_buckets(conn, new, 1)


def change_buckets(conn, contribution, delta):
    dimensions = tuple(
        contribution[k]
        for k in (
            "source",
            "creator_id",
            "published_day",
            "taxonomy_id",
            "taxonomy_version",
            "model_version",
        )
    )
    for kind, label in [("status", contribution["status"])] + [
        ("node", node) for node in contribution["nodes"]
    ]:
        values = (*dimensions, kind, label)
        if delta > 0:
            conn.execute(
                """INSERT INTO v2_profile_buckets VALUES (%s,%s,%s,%s,%s,%s,%s,%s,1)
                ON CONFLICT(source,creator_id,published_day,taxonomy_id,taxonomy_version,
                model_version,kind,label) DO UPDATE SET contents=v2_profile_buckets.contents+1""",
                values,
            )
        else:
            conn.execute(
                """UPDATE v2_profile_buckets SET contents=contents-1
                WHERE source=%s AND creator_id=%s AND published_day=%s AND taxonomy_id=%s
                AND taxonomy_version=%s AND model_version=%s AND kind=%s AND label=%s""",
                values,
            )
            conn.execute(
                """DELETE FROM v2_profile_buckets WHERE source=%s AND creator_id=%s
                AND published_day=%s AND taxonomy_id=%s AND taxonomy_version=%s
                AND model_version=%s AND kind=%s AND label=%s AND contents=0""",
                values,
            )


def buckets(source=None, creator_id=None, since=None, until=None, limit=500, offset=0):
    with connect() as conn:
        return conn.execute(
            """SELECT * FROM v2_profile_buckets
            WHERE (%s::text IS NULL OR source=%s) AND (%s::text IS NULL OR creator_id=%s)
            AND (%s::date IS NULL OR published_day>=%s)
            AND (%s::date IS NULL OR published_day<%s)
            ORDER BY source,creator_id,published_day,taxonomy_id,taxonomy_version,model_version,kind,label
            LIMIT %s OFFSET %s""",
            (source, source, creator_id, creator_id, since, since, until, until, limit, offset),
        ).fetchall()
