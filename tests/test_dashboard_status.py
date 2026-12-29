import os
import uuid

import pytest
from fastapi.testclient import TestClient

from kol import v2_store
from kol.api import app
from kol.dashboard_status import snapshot
from kol.db import connect, migrate
from kol.v2_events import ProcessingPolicy

pytestmark = pytest.mark.skipif(os.getenv("RUN_DB_TESTS") != "1", reason="Requires PostgreSQL")


@pytest.fixture
def data():
    assert os.getenv("AUTOMATION_TEST_ISOLATED") == "1"
    migrate()
    token = uuid.uuid4().hex
    rows = ("dashboard-" + token, ["dashboard-a-" + token, "dashboard-b-" + token])
    yield rows
    with connect() as conn:
        conn.execute("DELETE FROM v2_current WHERE run_id=ANY(%s)", (rows[1],))
        conn.execute("DELETE FROM v2_jobs WHERE run_id=ANY(%s)", (rows[1],))
        conn.execute("DELETE FROM v2_contents WHERE run_id=ANY(%s)", (rows[1],))


def test_overview_counts_original_posts_and_excludes_recovered_historical_failures(data):
    from test_creator_profiles import event, finish

    before = snapshot()["current"]
    first = event(data)
    finish(first)
    with connect() as conn:
        conn.execute("UPDATE v2_jobs SET state='failed' WHERE job_id=%s", (first.job_id,))
    finish(event(data, run=1, observed="2026-12-02T00:00:00Z"))
    result = TestClient(app).get("/v2/pipeline/dashboard/status")
    assert result.status_code == 200
    body = result.json()
    assert body["scope"] == "global_current_original_contents"
    assert body["current"]["total"] == before["total"] + 1
    assert body["current"]["completed"] == before["completed"] + 1
    assert body["current"]["failed"] == before["failed"]


def test_attention_posts_matches_current_failures_and_reviews(data):
    from test_creator_profiles import event, finish

    old, recovered, failed, review = (
        event(data, item="recovered"),
        event(data, run=1, item="recovered", observed="2026-12-02T00:00:00Z"),
        event(data, item="failed"),
        event(data, item="review"),
    )
    for envelope in (old, recovered, failed, review):
        finish(envelope)
    with connect() as conn:
        conn.execute(
            "UPDATE v2_jobs SET state='failed' WHERE job_id=ANY(%s)",
            ([old.job_id, failed.job_id],),
        )
        conn.execute(
            """UPDATE v2_jobs SET result=jsonb_set(result,'{result,analysis,status}',
            '"needs_review"') WHERE job_id=%s""",
            (review.job_id,),
        )
    client = TestClient(app)
    path = "/v2/pipeline/dashboard/attention-posts"
    first = client.get(path, params={"limit": 1}).json()
    assert first["has_more"]
    second = client.get(path, params={"limit": 1, "offset": 1}).json()
    rows = first["items"] + second["items"]
    assert {r["desired_job_id"]: r["status"] for r in rows} == {
        failed.job_id: "failed",
        review.job_id: "needs_review",
    }
    assert {r["run_id"] for r in rows} == {failed.run_id, review.run_id}
    candidates = client.get(f"{path}/reprocess-candidates").json()["job_ids"]
    assert set(candidates) == {failed.job_id, review.job_id}
    response = client.post(f"{path}/reprocess-batch", json={"job_ids": [*candidates, old.job_id]})
    assert response.status_code == 202
    assert response.json() == {"queued": 2, "skipped": 1}
    assert client.post(f"{path}/reprocess-batch", json={"job_ids": candidates}).json() == {
        "queued": 0,
        "skipped": 2,
    }
    assert client.get(f"{path}/reprocess-candidates").json()["job_ids"] == []


def test_reprocess_attention_post_keeps_policy_and_only_queues_current_issue(data):
    from test_creator_profiles import event, finish

    policy = ProcessingPolicy(stt=False, ocr=True, classifier_backend="trained")
    failed = event(data, item="failed", policy=policy)
    classified = event(data, item="classified")
    finish(failed)
    finish(classified)
    with connect() as conn:
        conn.execute("UPDATE v2_jobs SET state='failed' WHERE job_id=%s", (failed.job_id,))

    client = TestClient(app)
    path = "/v2/pipeline/dashboard/attention-posts"
    assert client.post(f"{path}/{classified.job_id}/reprocess").status_code == 409
    response = client.post(f"{path}/{failed.job_id}/reprocess")
    assert response.status_code == 202
    new = v2_store.job_status(response.json()["job_id"])
    assert new["state"] == "queued"
    assert new["content_key"] == failed.request.content.content_key
    assert new["policy"] | {"reprocess_key": ""} == policy.model_dump()
    assert v2_store.job_status(failed.job_id)["state"] == "failed"
    assert client.post(f"{path}/{failed.job_id}/reprocess").status_code == 409
    assert not client.get(path).json()["items"]


@pytest.mark.parametrize("status", ["failed", "needs_review"])
def test_manual_label_updates_profile_and_preserves_original_job(data, monkeypatch, status):
    from test_creator_profiles import event, finish

    from kol import v2_api
    from kol.creator_profiles import account_key, profile
    from kol.taxonomy import load_taxonomy

    envelope = event(data)
    if status == "failed":
        v2_store.submit(envelope)
        assert v2_store.claim(envelope.job_id)
        v2_store.fail(envelope.job_id, {"error_type": "FixtureError"})
    else:
        finish(envelope)
        with connect() as conn:
            conn.execute(
                """UPDATE v2_jobs SET result=jsonb_set(
                result,'{result,analysis,status}','"needs_review"') WHERE job_id=%s""",
                (envelope.job_id,),
            )
    original = v2_store.job_status(envelope.job_id)
    monkeypatch.setattr(v2_api, "current_manual_taxonomy", load_taxonomy)
    client = TestClient(app)
    checksum = client.get("/v2/pipeline/dashboard/manual-taxonomy").json()["checksum"]
    path = f"/v2/pipeline/dashboard/attention-posts/{envelope.job_id}/manual-label"
    label = {"annotator": "Người duyệt", "taxonomy_checksum": checksum, "node_ids": ["food"]}
    assert client.post(path, json=label | {"taxonomy_checksum": "0" * 64}).status_code == 409
    assert client.post(path, json=label | {"node_ids": ["invalid"]}).status_code == 422
    response = client.post(path, json=label)
    assert response.status_code == 201, response.text
    new = v2_store.job_status(response.json()["job_id"])
    assert new["state"] == "completed"
    assert new["result"]["manual_review"]["annotator"] == label["annotator"]
    assert new["result"]["manual_review"]["source_job_id"] == envelope.job_id
    assert new["result"]["result"]["analysis"]["used_modalities"] == []
    with pytest.raises(ValueError, match="must identify its used modalities"):
        v2_store.validate_result(
            {key: value for key, value in new["result"].items() if key != "manual_review"}
        )
    assert v2_store.job_status(envelope.job_id) == original
    assert client.post(path, json=label).status_code == 409
    assert not client.get("/v2/pipeline/dashboard/attention-posts").json()["items"]
    assert not v2_store.reprocess(envelope.run_id, ProcessingPolicy(), automatic=True)
    current = profile(account_key("synthetic", data[0]))
    assert current["total_contents"] == 1
    assert current["partitions"][0]["nodes"] == {"food": 1}
    assert current["partitions"][0]["model_version"] == "human/manual-v1"
    with connect() as conn:
        assert conn.execute(
            "SELECT job_id,nodes FROM v2_profile_contributions WHERE content_key=%s",
            (new["content_key"],),
        ).fetchone() == {"job_id": new["job_id"], "nodes": ["food"]}


def test_active_progress_deduplicates_jobs_for_same_post_and_prioritizes_running(data):
    from test_creator_profiles import event

    before = snapshot()
    first = event(data)
    second = event(data, run=1, observed="2026-12-02T00:00:00Z")
    third = event(data, policy=ProcessingPolicy(reprocess_key="retry", stt=False, ocr=False))
    other = event(data, item="other")
    for envelope in (first, second, third, other):
        v2_store.submit(envelope)
    assert v2_store.claim(first.job_id)
    body = snapshot()
    assert body["current"]["total"] == before["current"]["total"] + 2
    assert body["processing"].get("running", 0) == before["processing"].get("running", 0) + 1
    assert body["processing"].get("queued", 0) == before["processing"].get("queued", 0) + 1
    assert any(r["content_key"] == other.request.content.content_key for r in body["recent"])
    assert all(r["state"] in {"completed", "failed"} for r in body["recent_results"])
    assert all(
        r["content_key"] != other.request.content.content_key for r in body["recent_results"]
    )
    selected = [
        r for r in body["active_items"] if r["content_key"] == first.request.content.content_key
    ]
    assert len(selected) == 1
    assert selected[0]["state"] == "running"
    assert selected[0]["run_id"] == first.run_id
    assert selected[0]["desired_job_id"] == first.job_id
    assert selected[0]["title"] == (
        first.request.content.title or first.request.content.caption or first.request.content.text
    )
    assert selected[0]["created_at"]


def test_profile_and_overview_share_verified_post_image_without_changing_counts(
    data, tmp_path, monkeypatch
):
    import hashlib

    from test_creator_profiles import event, finish

    from kol.creator_profiles import account_key, profile

    image = pytest.importorskip("PIL.Image")
    cover = tmp_path / "cover.png"
    image.new("RGB", (120, 160), "blue").save(cover)
    monkeypatch.setenv("V2_MEDIA_ROOT", str(tmp_path))
    monkeypatch.delenv("MEDIA_ARCHIVE_ROOT", raising=False)
    monkeypatch.delenv("MEDIA_PATH_MAP_FILE", raising=False)
    envelope = event(data)
    document = envelope.request.model_dump(mode="json")
    document["content"]["media"] = [
        {
            "media_id": "photo",
            "kind": "image",
            "role": "attachment",
            "status": "ready",
            "storage_uri": cover.as_uri(),
            "sha256": hashlib.sha256(cover.read_bytes()).hexdigest(),
        }
    ]
    envelope = envelope.model_copy(update={"request": envelope.request.model_validate(document)})
    finish(envelope)
    selected = profile(account_key("synthetic", data[0]))
    assert selected["total_contents"] == 1
    url = selected["evidence"][0]["thumbnail_url"]
    recent = next(
        row
        for row in snapshot()["recent_results"]
        if row["content_key"] == envelope.request.content.content_key
    )
    assert recent["thumbnail_url"] == url
    response = TestClient(app).get(url)
    assert response.status_code == 200 and response.headers["content-type"] == "image/jpeg"
    assert profile(account_key("synthetic", data[0]))["total_contents"] == 1
