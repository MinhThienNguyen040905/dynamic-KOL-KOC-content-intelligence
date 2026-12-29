"""V2 application API: queue, profiles, evidence, Drive imports and reprocessing."""

import os
import uuid
from datetime import date, datetime

import httpx
from fastapi import APIRouter, HTTPException, Query
from psycopg.types.json import Jsonb
from pydantic import Field

from kol import creator_profiles, streaming_profiles, streaming_status, v2_store
from kol.db import connect
from kol.multimodal import Contract, Source, digest
from kol.taxonomy import Taxonomy
from kol.v2_events import ContentEnvelope, ProcessingPolicy

router = APIRouter(prefix="/v2/pipeline", tags=["V2 application"])


@router.get("/classifiers")
def classifiers():
    url = os.getenv("V2_AI_SERVICE_URL", "http://127.0.0.1:8002").rstrip("/")
    try:
        with httpx.Client(timeout=5, trust_env=False) as client:
            response = client.get(url + "/v2/classifiers")
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(503, "Chưa đọc được cấu hình model từ dịch vụ AI") from exc


class SimulationCreator(Contract):
    source: Source
    creator_id: str = Field(min_length=1)


class SimulationRequest(Contract):
    continuous: bool = True
    source_run: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=10, ge=1, le=1000)
    interval_seconds: int = Field(default=30, ge=1, le=3600)
    policy: ProcessingPolicy = ProcessingPolicy(stt=False, ocr=True)
    creator: SimulationCreator | None = None


@router.get("/simulations")
def simulation_status():
    from kol.stream_simulation import status

    return {"simulation": status()}


@router.get("/simulations/history")
def simulation_history(limit: int = Query(default=8, ge=1, le=30)):
    from kol.stream_simulation import recent_sessions

    return {"items": recent_sessions(limit)}


@router.post("/simulations")
def start_simulation(body: SimulationRequest):
    from kol.stream_simulation import create

    try:
        return {
            "simulation_id": create(
                body.source_run,
                body.limit,
                body.interval_seconds,
                body.policy,
                body.continuous,
                creator=(body.creator.source, body.creator.creator_id) if body.creator else None,
            )
        }
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None


@router.post("/simulations/{simulation_id}/stop")
def stop_simulation(simulation_id: str):
    from kol.stream_simulation import stop

    return {"stopped": stop(simulation_id)}


@router.post("/simulations/{simulation_id}/pause")
def pause_simulation(simulation_id: str):
    from kol.stream_simulation import pause

    return {"paused": pause(simulation_id)}


@router.post("/simulations/{simulation_id}/resume")
def resume_simulation(simulation_id: str):
    from kol.stream_simulation import resume

    return {"resumed": resume(simulation_id)}


@router.get("/dashboard/status")
def dashboard_status():
    from kol.dashboard_status import snapshot

    return snapshot()


@router.get("/storage/status")
def storage_status():
    from kol.media_archive import status

    return status()


@router.get("/dashboard/attention-posts")
def dashboard_attention_posts(
    limit: int = Query(default=10, ge=1, le=100), offset: int = Query(default=0, ge=0)
):
    from kol.dashboard_status import attention_posts

    return attention_posts(limit, offset)


@router.post("/dashboard/attention-posts/{job_id}/reprocess", status_code=202)
def reprocess_dashboard_attention_post(job_id: str):
    from kol.dashboard_status import reprocess_attention_post

    result = reprocess_attention_post(job_id)
    if result is None:
        raise HTTPException(404, "Không tìm thấy lượt xử lý")
    if result["state"] in ("not_current", "stale_input"):
        raise HTTPException(409, "Bài đã đổi trạng thái. Danh sách sẽ được cập nhật.")
    return result


class AttentionReprocessBatch(Contract):
    job_ids: list[str] = Field(min_length=1, max_length=20)


@router.get("/dashboard/attention-posts/reprocess-candidates")
def dashboard_attention_reprocess_candidates():
    from kol.dashboard_status import attention_reprocess_candidates

    return {"job_ids": attention_reprocess_candidates()}


@router.post("/dashboard/attention-posts/reprocess-batch", status_code=202)
def reprocess_dashboard_attention_batch(body: AttentionReprocessBatch):
    from kol.dashboard_status import reprocess_attention_post

    queued = skipped = 0
    for job_id in dict.fromkeys(body.job_ids):
        result = reprocess_attention_post(job_id)
        if result and result["state"] == "queued" and not result["duplicate"]:
            queued += 1
        else:
            skipped += 1
    return {"queued": queued, "skipped": skipped}


class ManualTopicLabel(Contract):
    annotator: str = Field(min_length=1, max_length=100)
    taxonomy_checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    node_ids: list[str] = Field(min_length=1)


def current_manual_taxonomy():
    url = os.getenv("V2_AI_SERVICE_URL", "http://127.0.0.1:8002").rstrip("/")
    try:
        response = httpx.get(f"{url}/v2/taxonomy", timeout=5)
        response.raise_for_status()
        return Taxonomy(response.json())
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        raise HTTPException(503, "Chưa đọc được cây chủ đề hiện hành.") from exc


@router.get("/dashboard/manual-taxonomy")
def dashboard_manual_taxonomy():
    tree = current_manual_taxonomy()
    return {"document": tree.document, "checksum": digest(tree.document)}


@router.post("/dashboard/attention-posts/{job_id}/manual-label", status_code=201)
def label_dashboard_attention_post(job_id: str, body: ManualTopicLabel):
    from kol.dashboard_status import label_attention_post

    annotator = body.annotator.strip()
    if not annotator:
        raise HTTPException(422, "Nhập tên người gán.")
    tree = current_manual_taxonomy()
    if digest(tree.document) != body.taxonomy_checksum:
        raise HTTPException(409, "Cây chủ đề đã thay đổi. Mở lại biểu mẫu để chọn chủ đề.")
    try:
        result = label_attention_post(job_id, tree, body.node_ids, annotator)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if result is None:
        raise HTTPException(404, "Không tìm thấy lượt xử lý.")
    if result["state"] in ("not_current", "stale_input"):
        raise HTTPException(409, "Bài đã đổi trạng thái. Tải lại danh sách trước khi gán.")
    return result


@router.get("/streaming/metrics")
def streaming_metrics(minutes: int = Query(default=60, ge=1, le=1440), run_id: str | None = None):
    return streaming_status.metrics(minutes, run_id)


@router.get("/streaming/profile")
def streaming_profile(
    source: str | None = None,
    creator_id: str | None = None,
    since: date | None = None,
    until: date | None = None,
    limit: int = Query(default=500, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
):
    if since and until and since >= until:
        raise HTTPException(422, "Use since < until")
    return {
        "scope": "current_source_across_runs",
        "timeline_timezone": "+07:00",
        "limit": limit,
        "offset": offset,
        "buckets": streaming_profiles.buckets(source, creator_id, since, until, limit, offset),
    }


@router.get("/health")
def health():
    with connect() as conn:
        conn.execute("SELECT 1 FROM v2_jobs LIMIT 1")
    return {"status": "ok", "schema_version": "2"}


@router.get("/capabilities")
def capabilities():
    return {
        "implemented": [
            "drive_import",
            "media_materialization",
            "stt_audio_segmentation",
            "ocr",
            "text_image_inference",
            "content_chunking",
            "kafka_spark_v2",
            "postgresql_canonical_sink",
            "topic_profiles",
            "creator_profiles_across_runs",
            "topic_dashboard",
            "automatic_reclassification",
            "airflow_v2_workflow",
            "incremental_collection_handoff",
            "independent_outbox",
            "streaming_metrics",
            "incremental_profile_buckets",
        ],
        "transport": os.getenv("V2_TRANSPORT", "database"),
        "drive_configured": bool(os.getenv("DRIVE_CONFIG_PATH")),
    }


@router.get("/jobs")
def jobs(run_id: str, limit: int = Query(default=100, ge=1, le=1000)):
    with connect() as conn:
        return conn.execute(
            f"""SELECT {v2_store.JOB_HISTORY_COLUMNS} FROM v2_jobs
                WHERE run_id=%s ORDER BY sequence DESC LIMIT %s""",
            (run_id, limit),
        ).fetchall()


@router.post("/submit")
def submit(envelope: ContentEnvelope):
    return v2_store.submit(envelope, os.getenv("V2_TRANSPORT", "database"))


@router.get("/jobs/{job_id}")
def job(job_id: str):
    result = v2_store.job_status(job_id)
    if result is None:
        raise HTTPException(404, "Job not found")
    return result


@router.get("/jobs/{job_id}/thumbnail")
def post_thumbnail(
    job_id: str, sha256: str | None = Query(default=None, pattern=r"^[a-f0-9]{64}$")
):
    from kol.post_preview import thumbnail_response

    return thumbnail_response(job_id, sha256)


@router.get("/runs")
def runs():
    with connect() as conn:
        return conn.execute("""SELECT c.run_id,count(*) AS contents,max(j.updated_at) AS updated_at,
            count(*) FILTER(WHERE j.state='completed') AS completed,
            count(*) FILTER(WHERE j.state='failed') AS failed
            FROM v2_contents c LEFT JOIN v2_jobs j ON j.job_id=c.desired_job_id
            GROUP BY c.run_id ORDER BY updated_at DESC""").fetchall()


@router.get("/profile")
def profile(
    run_id: str,
    creator_id: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    taxonomy_version: str | None = None,
    model_version: str | None = None,
    node_id: str | None = None,
):
    if any(t is not None and t.tzinfo is None for t in (since, until)) or (
        since and until and since >= until
    ):
        raise HTTPException(422, "Use timezone-aware timestamps and since < until")
    rows = (
        v2_store.historical_rows(run_id, creator_id, since, until, taxonomy_version, model_version)
        if taxonomy_version or model_version
        else v2_store.content_rows(run_id, creator_id, since, until)
    )
    return v2_store.summarize(
        rows,
        taxonomy_version,
        model_version,
        node_id,
    )


def require_creator(key):
    try:
        found = creator_profiles.exists(key)
    except ValueError:
        found = False
    if not found:
        raise HTTPException(404, "Creator not found")


@router.get("/creators")
def creators(
    search: str = Query(default="", max_length=200),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    hide_unfollowed: bool = False,
    source: Source | None = None,
):
    return creator_profiles.creators(
        search.strip(), limit, offset, hide_unfollowed=hide_unfollowed, source=source
    )


@router.get("/creators/{creator_key}/profile")
def creator_profile(
    creator_key: str,
    since: datetime | None = None,
    until: datetime | None = None,
    taxonomy_version: str | None = None,
    model_version: str | None = None,
    node_id: str | None = None,
):
    if any(t is not None and t.tzinfo is None for t in (since, until)) or (
        since and until and since >= until
    ):
        raise HTTPException(422, "Use timezone-aware timestamps and since < until")
    require_creator(creator_key)
    return creator_profiles.profile(
        creator_key, since, until, taxonomy_version, model_version, node_id
    )


@router.get("/creators/{creator_key}/jobs")
def creator_jobs(creator_key: str, limit: int = Query(default=100, ge=1, le=1000)):
    require_creator(creator_key)
    return creator_profiles.jobs(creator_key, limit)


@router.get("/creators/{creator_key}/contents/{content_key}")
def creator_content(creator_key: str, content_key: str):
    require_creator(creator_key)
    result = creator_profiles.content_detail(creator_key, content_key)
    if result is None:
        raise HTTPException(404, "Content not found for this creator")
    return result


@router.get("/contents/{content_key}")
def content(content_key: str, run_id: str):
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM v2_contents WHERE run_id=%s AND content_key=%s", (run_id, content_key)
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Content not found")
        jobs = conn.execute(
            "SELECT * FROM v2_jobs WHERE run_id=%s AND content_key=%s ORDER BY sequence DESC",
            (run_id, content_key),
        ).fetchall()
    return {"content": row, "history": jobs}


@router.get("/taxonomies")
def taxonomies():
    with connect() as conn:
        rows = conn.execute(
            "SELECT taxonomy_id,version,document FROM v2_taxonomies ORDER BY version"
        ).fetchall()
    if not rows:
        from kol.taxonomy import load_taxonomy

        tree = load_taxonomy()
        return [
            {"taxonomy_id": tree.taxonomy_id, "version": tree.version, "document": tree.document}
        ]
    return rows


class ReprocessRequest(Contract):
    run_id: str
    policy: ProcessingPolicy
    limit: int = 100


@router.post("/reprocess")
def reprocess(body: ReprocessRequest):
    if not 1 <= body.limit <= 10000:
        raise HTTPException(422, "Limit must be between 1 and 10000")
    policy = body.policy.model_copy(
        update={"reprocess_key": body.policy.reprocess_key or uuid.uuid4().hex}
    )
    return {"jobs": v2_store.reprocess(body.run_id, policy, body.limit)}


class DriveImportRequest(Contract):
    run_id: str
    source_run: str
    limit: int = 10
    policy: ProcessingPolicy = ProcessingPolicy()


@router.get("/drive-runs")
def drive_runs():
    if not os.getenv("DRIVE_CONFIG_PATH"):
        raise HTTPException(503, "Configure DRIVE_CONFIG_PATH")
    from kol.media_io import DriveReader

    try:
        reader = DriveReader()
        return [
            {"name": row["name"]}
            for row in reader.children(reader.root_id)
            if row["mimeType"] == "application/vnd.google-apps.folder"
        ]
    except Exception as exc:
        raise HTTPException(503, "Drive connection unavailable; sign in using the crawler") from exc


@router.get("/drive-run-creators")
def drive_run_creators(source_run: str = Query(min_length=1, max_length=500)):
    from kol.drive_import import list_creators
    from kol.media_io import DriveReader

    try:
        return list_creators(DriveReader(), source_run)
    except Exception as exc:
        raise HTTPException(
            503, "Không đọc được creator của lượt Drive. Kiểm tra kết nối Drive rồi thử lại."
        ) from exc


@router.post("/import-drive")
def import_drive(body: DriveImportRequest):
    if not os.getenv("DRIVE_CONFIG_PATH"):
        raise HTTPException(503, "Configure DRIVE_CONFIG_PATH")
    if not 1 <= body.limit <= 10000:
        raise HTTPException(422, "Limit must be between 1 and 10000")
    import_id = uuid.uuid4().hex
    with connect() as conn:
        conn.execute(
            "INSERT INTO v2_imports(import_id,run_id,source_run,options) VALUES (%s,%s,%s,%s)",
            (
                import_id,
                body.run_id,
                body.source_run,
                Jsonb({"limit": body.limit, "policy": body.policy.model_dump()}),
            ),
        )
    return {"import_id": import_id, "state": "queued"}


@router.get("/imports/{import_id}")
def import_status(import_id: str):
    with connect() as conn:
        row = conn.execute("SELECT * FROM v2_imports WHERE import_id=%s", (import_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Import not found")
    return row


@router.get("/status")
def status(run_id: str):
    rows = v2_store.content_rows(run_id)
    summary = v2_store.summarize(rows)
    summary["complete"] = bool(rows) and all(row["state"] == "completed" for row in rows)
    return summary
