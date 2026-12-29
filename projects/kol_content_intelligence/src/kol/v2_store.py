"""Durable PostgreSQL V2 jobs, canonical results and transactional Kafka outbox."""

from collections import Counter, defaultdict
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone

from psycopg.types.json import Jsonb

from kol.db import connect
from kol.multimodal import AnalysisValidationRequest, digest
from kol.post_preview import thumbnail_url
from kol.streaming_profiles import lock_content, refresh
from kol.taxonomy import Taxonomy, taxonomy_scope
from kol.v2_events import ContentEnvelope

JOB_HISTORY_COLUMNS = """job_id,run_id,content_key,state,error,attempts,updated_at,
    left(coalesce(nullif(request->'content'->>'title',''),
        nullif(request->'content'->>'caption',''),
        nullif(request->'content'->>'text','')),240) AS title"""


def submit(envelope: ContentEnvelope, transport="database", *, connection=None, automatic=False):
    request = envelope.request
    content = request.content
    key, job_id = content.content_key, envelope.job_id
    transaction = connect() if connection is None else nullcontext(connection)
    with transaction as conn:
        lock_content(conn, key)
        if automatic:
            current = conn.execute(
                """SELECT j.result ? 'manual_review' AS is_manual
                FROM v2_contents c LEFT JOIN v2_jobs j ON j.job_id=c.desired_job_id
                WHERE c.content_key=%s
                ORDER BY c.observed_at DESC,j.sequence DESC NULLS LAST,c.run_id DESC LIMIT 1""",
                (key,),
            ).fetchone()
            if current and current["is_manual"]:
                return {"job_id": job_id, "state": "manual_preserved"}
        conn.execute(
            "INSERT INTO v2_raw_receipts(job_id) VALUES (%s) ON CONFLICT DO NOTHING", (job_id,)
        )
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (envelope.run_id + key,)
        )
        previous = conn.execute(
            "SELECT * FROM v2_contents WHERE run_id=%s AND content_key=%s", (envelope.run_id, key)
        ).fetchone()
        if (
            previous
            and content.source_revision != previous["source_revision"]
            and content.observed_at < previous["observed_at"]
        ):
            return {"job_id": previous["desired_job_id"], "state": "stale_input"}
        existing = conn.execute("SELECT state FROM v2_jobs WHERE job_id=%s", (job_id,)).fetchone()
        if existing:
            return {"job_id": job_id, "state": existing["state"], "duplicate": True}
        conn.execute(
            """INSERT INTO v2_contents
            (run_id,content_key,creator_id,source,published_at,observed_at,source_revision,request,desired_job_id)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(run_id,content_key) DO UPDATE SET creator_id=excluded.creator_id,
            source_revision=excluded.source_revision, observed_at=GREATEST(v2_contents.observed_at,excluded.observed_at),
            published_at=excluded.published_at,request=excluded.request,desired_job_id=excluded.desired_job_id""",
            (
                envelope.run_id,
                key,
                content.creator_id,
                content.source,
                content.published_at,
                content.observed_at,
                content.source_revision,
                Jsonb(request.model_dump(mode="json")),
                job_id,
            ),
        )
        conn.execute(
            """INSERT INTO v2_jobs(job_id,run_id,content_key,request,policy,ingested_at,stream_mode)
            VALUES (%s,%s,%s,%s,%s,%s,%s)""",
            (
                job_id,
                envelope.run_id,
                key,
                Jsonb(request.model_dump(mode="json")),
                Jsonb(envelope.policy.model_dump()),
                envelope.ingested_at,
                envelope.mode,
            ),
        )
        if transport == "kafka":
            outbox(conn, "ai.v2.requests", job_id, {"job_id": job_id})
        refresh(conn, key)
    return {"job_id": job_id, "state": "queued", "duplicate": False}


def outbox(conn, topic, key, body):
    conn.execute(
        """INSERT INTO v2_outbox(event_key,topic,body) VALUES (%s,%s,%s)
        ON CONFLICT(event_key) DO NOTHING""",
        (topic + ":" + key, topic, Jsonb(body)),
    )


def flush_outbox(publisher, limit=20):
    # Locks are held through bounded Kafka delivery; a crash retries the same event key.
    with connect() as conn:
        rows = conn.execute(
            """SELECT * FROM v2_outbox WHERE NOT delivered ORDER BY id
            LIMIT %s FOR UPDATE SKIP LOCKED""",
            (limit,),
        ).fetchall()
        for row in rows:
            publisher.send(row["topic"], row["event_key"], row["body"])
        if rows:
            publisher.flush()
            conn.execute(
                "UPDATE v2_outbox SET delivered=true WHERE id=ANY(%s)", ([r["id"] for r in rows],)
            )
    return len(rows)


def claim(job_id=None, lease_seconds=3600):
    with connect() as conn:
        conn.execute(
            "UPDATE v2_jobs SET state='failed',error=%s WHERE state='running' AND lease_until<now() AND attempts>=3",
            (Jsonb({"error_type": "LeaseExhausted"}),),
        )
        row = conn.execute(
            """SELECT * FROM v2_jobs WHERE
            (state='queued' OR (state='running' AND lease_until < now())) AND attempts<3
            AND (%s::text IS NULL OR job_id=%s) ORDER BY sequence
            LIMIT 1 FOR UPDATE SKIP LOCKED""",
            (job_id, job_id),
        ).fetchone()
        if row is None:
            return None
        conn.execute(
            """UPDATE v2_jobs SET state='running', attempts=attempts+1,started_at=COALESCE(started_at,now()),
            lease_until=now()+%s*interval '1 second',updated_at=now() WHERE job_id=%s""",
            (lease_seconds, row["job_id"]),
        )
        return {**row, "attempts": row["attempts"] + 1}


def validate_result(body, *, manual_review=False):
    if ("manual_review" in body) != manual_review:
        raise ValueError("Manual review provenance must come from the manual labeling action")
    tree = Taxonomy(body["taxonomy"])

    def resolve(version=None):
        if version is not None and version != tree.version:
            raise ValueError("Result taxonomy version mismatch")
        return tree

    with taxonomy_scope(resolve):
        checked = AnalysisValidationRequest.model_validate(
            {"request": body["request"], "analysis": body["result"]["analysis"]},
            context={"manual_review": manual_review},
        )
    return tree, checked


def complete(job_id, body, transport="database", *, connection=None, manual_review=False):
    tree, checked = validate_result(body, manual_review=manual_review)
    transaction = connect() if connection is None else nullcontext(connection)
    with transaction as conn:
        lock_content(conn, checked.request.content.content_key)
        job = conn.execute("SELECT * FROM v2_jobs WHERE job_id=%s FOR UPDATE", (job_id,)).fetchone()
        if job is None:
            raise ValueError("Unknown job")
        original = job["request"]["content"]
        processed = checked.request.content.model_dump(mode="json")
        for field in (
            "source",
            "source_id",
            "creator_id",
            "source_revision",
            "published_at",
            "observed_at",
            "title",
            "description",
            "caption",
            "text",
            "content_type",
        ):
            if original.get(field) != processed.get(field):
                raise ValueError("Processing cannot rewrite immutable source metadata")
        immutable_media = ("media_id", "kind", "role", "position", "parent_media_id", "sha256")

        def signatures(assets):
            return {
                asset["media_id"]: tuple(asset.get(field) for field in immutable_media)
                for asset in assets
            }

        if signatures(original.get("media", [])) != signatures(processed.get("media", [])):
            raise ValueError("Processing cannot replace media identity or source checksum")
        target = job["policy"].get("taxonomy_version")
        if target and checked.analysis.taxonomy_version != target:
            raise ValueError("Result does not match the requested taxonomy version")
        if (
            checked.request.content.content_key != job["content_key"]
            or checked.request.content.source_revision
            != job["request"]["content"]["source_revision"]
        ):
            raise ValueError("Result belongs to another source revision")
        if job["state"] == "completed":
            if digest(job["result"]) != digest(body):
                raise ValueError("Conflicting result for immutable job")
            return
        original = conn.execute(
            "SELECT document FROM v2_taxonomies WHERE taxonomy_id=%s AND version=%s",
            (tree.taxonomy_id, tree.version),
        ).fetchone()
        if original and digest(original["document"]) != digest(tree.document):
            raise ValueError("Taxonomy version already has different bytes")
        conn.execute(
            "INSERT INTO v2_taxonomies VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
            (tree.taxonomy_id, tree.version, Jsonb(tree.document)),
        )
        if transport == "kafka":
            conn.execute(
                "UPDATE v2_jobs SET state='awaiting_sink', result=%s,updated_at=now() WHERE job_id=%s",
                (Jsonb(body), job_id),
            )
            outbox(conn, "ai.v2.results", job_id, {"job_id": job_id, "body": body})
            return
        conn.execute(
            "UPDATE v2_jobs SET state='completed',result=%s,served_release=%s,error=NULL,lease_until=NULL,finished_at=now(),updated_at=now() WHERE job_id=%s",
            (Jsonb(body), body.get("service_release"), job_id),
        )
        # A delayed result can never displace a newly requested revision/model/taxonomy.
        current = conn.execute(
            "SELECT desired_job_id FROM v2_contents WHERE run_id=%s AND content_key=%s FOR UPDATE",
            (job["run_id"], job["content_key"]),
        ).fetchone()
        if current["desired_job_id"] == job_id:
            conn.execute(
                """INSERT INTO v2_current VALUES (%s,%s,%s)
                ON CONFLICT(run_id,content_key) DO UPDATE SET job_id=excluded.job_id""",
                (job["run_id"], job["content_key"], job_id),
            )
        refresh(conn, job["content_key"])


def fail(job_id, error, retryable=False):
    # Provider timeout/quota never retries automatically; transient infrastructure may retry.
    with connect() as conn:
        conn.execute(
            """UPDATE v2_jobs SET state=CASE WHEN %s AND attempts<3 THEN 'queued' ELSE 'failed' END,
            error=%s,lease_until=NULL,finished_at=CASE WHEN %s THEN NULL ELSE now() END,
            updated_at=now() WHERE job_id=%s AND state='running' """,
            (retryable, Jsonb(error), retryable, job_id),
        )
        outbox(conn, "pipeline.v2.dlq", job_id, {"job_id": job_id, "error": error})


def job_status(job_id):
    with connect() as conn:
        return conn.execute("SELECT * FROM v2_jobs WHERE job_id=%s", (job_id,)).fetchone()


def content_rows(run_id, creator_id=None, since=None, until=None):
    with connect() as conn:
        return conn.execute(
            """SELECT c.*,j.state,j.result,j.error,j.updated_at,j.policy AS processing_policy,j.served_release
            FROM v2_contents c LEFT JOIN v2_jobs j ON c.desired_job_id=j.job_id
            WHERE c.run_id=%s AND (%s::text IS NULL OR creator_id=%s)
            AND (%s::timestamptz IS NULL OR published_at >= %s)
            AND (%s::timestamptz IS NULL OR published_at < %s)
            ORDER BY published_at DESC,content_key""",
            (run_id, creator_id, creator_id, since, since, until, until),
        ).fetchall()


def historical_rows(
    run_id, creator_id=None, since=None, until=None, taxonomy_version=None, model_version=None
):
    with connect() as conn:
        return conn.execute(
            """SELECT DISTINCT ON (j.content_key,
            j.result->'result'->'analysis'->>'taxonomy_version',j.result->'result'->'analysis'->>'model_version')
            j.content_key,j.job_id AS desired_job_id,j.state,j.result,j.error,j.updated_at,
            j.result->'request'->'content'->>'creator_id' AS creator_id,
            (j.result->'request'->'content'->>'published_at')::timestamptz AS published_at
            FROM v2_jobs j WHERE j.run_id=%s AND j.state='completed'
            AND (%s::text IS NULL OR j.result->'request'->'content'->>'creator_id'=%s)
            AND (%s::timestamptz IS NULL OR (j.result->'request'->'content'->>'published_at')::timestamptz >= %s)
            AND (%s::timestamptz IS NULL OR (j.result->'request'->'content'->>'published_at')::timestamptz < %s)
            AND (%s::text IS NULL OR j.result->'result'->'analysis'->>'taxonomy_version'=%s)
            AND (%s::text IS NULL OR j.result->'result'->'analysis'->>'model_version'=%s)
            ORDER BY j.content_key,j.result->'result'->'analysis'->>'taxonomy_version',
                j.result->'result'->'analysis'->>'model_version',j.sequence DESC""",
            (
                run_id,
                creator_id,
                creator_id,
                since,
                since,
                until,
                until,
                taxonomy_version,
                taxonomy_version,
                model_version,
                model_version,
            ),
        ).fetchall()


def summarize(rows, taxonomy_version=None, model_version=None, node_id=None):
    groups = {}
    seen_partitions = defaultdict(set)
    evidence = []
    states = Counter()
    seen_content = set()
    for row in rows:
        if row["content_key"] not in seen_content:
            states[row["state"] or "queued"] += 1
            seen_content.add(row["content_key"])
        if row["state"] != "completed" or not row.get("result"):
            continue
        body = row["result"]
        analysis = body["result"]["analysis"]
        if taxonomy_version and analysis["taxonomy_version"] != taxonomy_version:
            continue
        if model_version and analysis["model_version"] != model_version:
            continue
        nodes = {node for path in analysis["topic_paths"] for node in path}
        if node_id and node_id not in nodes:
            continue
        key = (analysis["taxonomy_id"], analysis["taxonomy_version"], analysis["model_version"])
        if row["content_key"] in seen_partitions[key]:
            continue
        seen_partitions[key].add(row["content_key"])
        if key not in groups:
            groups[key] = {
                "taxonomy_id": key[0],
                "taxonomy_version": key[1],
                "model_version": key[2],
                "contents": 0,
                "classified": 0,
                "statuses": Counter(),
                "nodes": Counter(),
                "timeline": defaultdict(Counter),
                "timeline_contents": Counter(),
            }
        group = groups[key]
        group["contents"] += 1
        group["statuses"][analysis["status"]] += 1
        group["classified"] += analysis["status"] == "classified"
        timestamp = row["published_at"]
        if isinstance(timestamp, str):
            timestamp = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        day = str(timestamp.astimezone(timezone(timedelta(hours=7))).date())
        group["timeline_contents"][day] += 1
        for node in nodes:
            group["nodes"][node] += 1
            group["timeline"][day][node] += 1
        source = body["request"]["content"]
        evidence.append(
            {
                "content_key": row["content_key"],
                "creator_id": row["creator_id"],
                "published_at": str(row["published_at"]),
                "url": source.get("url", ""),
                "title": source.get("title") or source.get("text") or source.get("caption", ""),
                "analysis": analysis,
                "job_id": row.get("desired_job_id"),
                "run_id": row.get("run_id"),
                "run_ids": row.get("run_ids", [row["run_id"]] if row.get("run_id") else []),
                "source": source.get("source"),
                "source_revision": source.get("source_revision"),
                "thumbnail_url": thumbnail_url(source, row.get("desired_job_id")),
            }
        )
    for group in groups.values():
        group["node_shares"] = {
            node: count / group["contents"] for node, count in group["nodes"].items()
        }
        group["share_denominator"] = "partition_contents"
    return {
        "total_contents": len(seen_content),
        "processing_states": dict(states),
        "partitions": list(groups.values()),
        "evidence": evidence,
        "timeline_timezone": "+07:00",
    }


def reprocess(run_id, policy, limit=100, automatic=False):
    rows = content_rows(run_id)
    jobs = []
    if automatic:
        rows = [
            row
            for row in rows
            if row["state"] == "completed"
            and not (row.get("result") or {}).get("manual_review")
            and row.get("served_release") != policy.model_release
            and row["processing_policy"].get("classifier_backend", "ollama") == "ollama"
        ]
    for row in rows[:limit]:
        request = (row.get("result") or {}).get("request") or row["request"]
        current = policy
        if automatic:
            from kol.v2_events import ProcessingPolicy

            current = ProcessingPolicy.model_validate(
                {
                    **row["processing_policy"],
                    "model_release": policy.model_release,
                    "taxonomy_version": policy.taxonomy_version,
                    "reprocess_key": policy.reprocess_key,
                }
            )
        result = submit(
            ContentEnvelope(run_id=run_id, request=request, policy=current), automatic=automatic
        )
        if result["state"] != "manual_preserved":
            jobs.append(result)
    return jobs
