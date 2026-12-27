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
