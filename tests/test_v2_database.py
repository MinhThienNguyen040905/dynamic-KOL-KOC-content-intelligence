import os
import uuid

import pytest
from fastapi.testclient import TestClient

from kol import v2_store
from kol.api import app
from kol.db import connect, migrate
from kol.multimodal import prepare
from kol.taxonomy import load_taxonomy
from kol.v2_events import ContentEnvelope, ProcessingPolicy

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1", reason="Requires local PostgreSQL"
)


@pytest.fixture
def run_id():
    migrate()
    run = "v2-test-" + uuid.uuid4().hex
    yield run
    with connect() as conn:
        ids = [
            r["job_id"] for r in conn.execute("SELECT job_id FROM v2_jobs WHERE run_id=%s", (run,))
        ]
        conn.execute("DELETE FROM v2_outbox WHERE body->>'job_id'=ANY(%s)", (ids,))
        for table in ["v2_current", "v2_jobs", "v2_contents"]:
            conn.execute(f"DELETE FROM {table} WHERE run_id=%s", (run,))


def envelope(run_id, revision="r1", observed="2026-12-11T00:00:00Z", policy=None):
    return ContentEnvelope(
        run_id=run_id,
        request={
            "content": {
                "source": "synthetic",
                "source_id": "content",
                "creator_id": "creator-a",
                "source_revision": revision,
                "published_at": "2026-12-10T00:00:00Z",
                "observed_at": observed,
                "content_type": "post",
                "text": "Hướng dẫn chăm sóc da.",
            }
        },
        policy=policy or ProcessingPolicy(stt=False, ocr=False),
    )


def result(event):
    prepared = prepare(event.request)
    return {
        "request": event.request.model_dump(mode="json"),
        "taxonomy": load_taxonomy().document,
        "result": {
            "analysis": {
                "content_key": prepared.content_key,
                "input_version": prepared.input_version,
                "model_version": "mock-model",
                "taxonomy_id": "kol-content-topics",
                "taxonomy_version": "draft-0.2",
                "status": "classified",
                "topic_paths": [["beauty", "beauty.skincare"], ["beauty", "beauty.haircare"]],
                "used_modalities": ["text"],
            }
        },
        "stages": [],
        "service_release": "release-1",
    }


def test_duplicate_late_result_and_reprocess_do_not_inflate_profile(run_id):
    old = envelope(run_id)
    assert not v2_store.submit(old)["duplicate"]
    assert v2_store.submit(old)["duplicate"]
    v2_store.complete(old.job_id, result(old))
    v2_store.complete(old.job_id, result(old))
    profile = v2_store.summarize(v2_store.content_rows(run_id))
    assert profile["partitions"][0]["nodes"]["beauty"] == 1
    newer = envelope(run_id, "r2", "2026-12-11T01:00:00Z")
    v2_store.submit(newer)
    assert v2_store.summarize(v2_store.content_rows(run_id))["partitions"] == []
    v2_store.complete(newer.job_id, result(newer))
    v2_store.complete(old.job_id, result(old))
    assert v2_store.content_rows(run_id)[0]["desired_job_id"] == newer.job_id
    assert v2_store.summarize(v2_store.content_rows(run_id))["total_contents"] == 1
    history = v2_store.summarize(v2_store.historical_rows(run_id, taxonomy_version="draft-0.2"))
    assert history["total_contents"] == 1 and history["partitions"][0]["nodes"]["beauty"] == 1
    stale = envelope(run_id, "r0", "2026-12-09T01:00:00Z")
    assert v2_store.submit(stale)["state"] == "stale_input"


def test_kafka_staging_claim_recovery_and_http_profiles(run_id):
    event = envelope(run_id)
    v2_store.submit(event, "kafka")
    claimed = v2_store.claim(event.job_id)
    assert claimed["attempts"] == 1
    assert v2_store.claim(event.job_id) is None
    v2_store.complete(event.job_id, result(event), "kafka")
    assert v2_store.job_status(event.job_id)["state"] == "awaiting_sink"
    assert not v2_store.summarize(v2_store.content_rows(run_id))["partitions"]
    v2_store.complete(event.job_id, result(event))
    client = TestClient(app)
    response = client.get("/v2/pipeline/profile", params={"run_id": run_id, "node_id": "beauty"})
    assert response.status_code == 200, response.text
    assert response.json()["partitions"][0]["nodes"]["beauty"] == 1
    detail = client.get(
        "/v2/pipeline/contents/" + event.request.content.content_key, params={"run_id": run_id}
    )
    assert len(detail.json()["history"]) == 1
    assert client.get("/v2/pipeline/status", params={"run_id": run_id}).json()["complete"]


def test_result_from_other_revision_is_rejected_and_model_partitions_are_separate(run_id):
    event = envelope(run_id)
    v2_store.submit(event)
    wrong = result(envelope(run_id, "wrong"))
    with pytest.raises(ValueError):
        v2_store.complete(event.job_id, wrong)
    v2_store.complete(event.job_id, result(event))
    jobs = v2_store.reprocess(
        run_id, ProcessingPolicy(stt=False, ocr=False, reprocess_key="again"), limit=1
    )
    assert len(jobs) == 1
    assert v2_store.summarize(v2_store.content_rows(run_id))["partitions"] == []
