import os
import uuid

import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from kol import creator_profiles as profiles
from kol import v2_store
from kol.api import app
from kol.db import connect, migrate
from kol.multimodal import prepare
from kol.taxonomy import load_taxonomy
from kol.v2_events import ContentEnvelope, ProcessingPolicy


def test_identity_is_stable_platform_scoped_and_preserves_exact_source_id():
    for identity in [("tiktok", "123"), ("youtube", "123"), ("synthetic", "a/b? Đẹp")]:
        key = profiles.account_key(*identity)
        assert profiles.account_identity(key) == identity
        assert "/" not in key and "?" not in key
        assert key == profiles.account_key(*identity)
    assert profiles.account_key("tiktok", "123") != profiles.account_key("youtube", "123")
    assert profiles.account_key("tiktok", "Ab") != profiles.account_key("tiktok", "ab")


@pytest.mark.parametrize("key", ["bad", "v1-!", "v1-e30", "v1-WyJhIiwiIl0", "v2-WyJhIiwiYiJd"])
def test_invalid_identity_is_a_404_without_database_access(key):
    assert TestClient(app).get("/v2/pipeline/creators/" + key + "/profile").status_code == 404


db_test = pytest.mark.skipif(os.getenv("RUN_DB_TESTS") != "1", reason="Requires PostgreSQL")


@pytest.fixture
def account():
    migrate()
    suffix = uuid.uuid4().hex
    creator = "creator-test-" + suffix
    runs = ["creator-run-a-" + suffix, "creator-run-b-" + suffix]
    yield creator, runs
    with connect() as conn:
        conn.execute("DELETE FROM v2_imports WHERE run_id=ANY(%s)", (runs,))
        conn.execute("DELETE FROM v2_current WHERE run_id=ANY(%s)", (runs,))
        conn.execute("DELETE FROM v2_jobs WHERE run_id=ANY(%s)", (runs,))
        conn.execute("DELETE FROM v2_contents WHERE run_id=ANY(%s)", (runs,))


def event(
    account,
    run=0,
    item="one",
    revision="r1",
    observed="2026-12-01T00:00:00Z",
    source="synthetic",
    creator=None,
    policy=None,
):
    name, runs = account
    return ContentEnvelope(
        run_id=runs[run],
        request={
            "content": {
                "source": source,
                "source_id": name + item,
                "creator_id": creator or name,
                "source_revision": revision,
                "published_at": "2026-11-20T12:00:00Z",
                "observed_at": observed,
                "content_type": "post",
                "text": "A skincare guide.",
                "data_origin": "synthetic",
            }
        },
        policy=policy or ProcessingPolicy(stt=False, ocr=False),
    )


def finish(e, model="mock-a"):
    v2_store.submit(e)
    body = {
        "request": e.request.model_dump(mode="json"),
        "taxonomy": load_taxonomy().document,
        "result": {
            "analysis": {
                "content_key": e.request.content.content_key,
                "input_version": prepare(e.request).input_version,
                "model_version": model,
                "taxonomy_id": "kol-content-topics",
                "taxonomy_version": "draft-0.2",
                "status": "classified",
                "topic_paths": [["beauty", "beauty.skincare"], ["beauty", "beauty.haircare"]],
                "used_modalities": ["text"],
            }
        },
    }
    v2_store.complete(e.job_id, body)
    return body


@db_test
def test_duplicate_crawls_merge_counts_and_preserve_run_and_import_provenance(account):
    first = event(account)
    finish(first)
    second = event(account, run=1, observed="2026-12-02T00:00:00Z")
    finish(second)
    other = event(account, run=1, item="two")
    finish(other)
    key = profiles.account_key("synthetic", account[0])
    p = profiles.profile(key)
    assert p["total_contents"] == 2
    assert p["partitions"][0]["nodes"]["beauty"] == 2
    assert p["coverage"] == {"total_contents": 2, "with_analysis": 2}
    assert p["run_ids"] == sorted(account[1])
    source = next(i for i in p["evidence"] if i["content_key"] == first.request.content.content_key)
    assert source["run_ids"] == sorted(account[1])
    assert source["run_id"] == account[1][1]
    directory = profiles.creators(account[0])
    assert len(directory) == 1
    assert directory[0]["total_contents"] == 2 and directory[0]["run_count"] == 2
    with connect() as conn:
        for import_id, source_run, job_id in [
            ("import-" + account[0], "crawl-original", first.job_id),
            ("unrelated-" + account[0], "crawl-other", other.job_id),
        ]:
            conn.execute(
                """INSERT INTO v2_imports(import_id,run_id,source_run,options,state,report)
                VALUES (%s,%s,%s,%s,'completed',%s)""",
                (
                    import_id,
                    account[1][0],
                    source_run,
                    Jsonb({}),
                    Jsonb({"jobs": [{"job_id": job_id}]}),
                ),
            )
    detail = profiles.content_detail(key, first.request.content.content_key)
    assert len(detail["memberships"]) == 2
    assert len(detail["history"]) == 2
    assert [i["source_run"] for i in detail["imports"]] == ["crawl-original"]


@db_test
def test_new_revision_pending_suppresses_old_results_even_when_filtering_history(account):
    old = event(account)
    finish(old, "old-model")
    newer = event(account, run=1, revision="r2", observed="2026-12-02T00:00:00Z")
    v2_store.submit(newer)
    key = profiles.account_key("synthetic", account[0])
    current = profiles.profile(key)
    assert current["total_contents"] == 1 and current["partitions"] == []
    assert current["coverage"]["with_analysis"] == 0
    history = profiles.profile(key, model_version="old-model")
    assert history["total_contents"] == 1 and history["partitions"] == []
    finish(newer, "new-model")
    assert profiles.profile(key)["partitions"][0]["model_version"] == "new-model"
    assert profiles.profile(key, model_version="old-model")["partitions"] == []
    # Receiving an old source observation later cannot replace the newer revision.
    stale = event(account, revision="r0", observed="2026-11-01T00:00:00Z")
    assert v2_store.submit(stale)["state"] == "stale_input"


@db_test
def test_same_revision_model_history_is_separate_and_selected_once_per_content(account):
    first = event(account)
    finish(first, "model-a")
    second = event(account, run=1, observed="2026-12-02T00:00:00Z")
    finish(second, "model-b")
    key = profiles.account_key("synthetic", account[0])
    assert profiles.profile(key)["partitions"][0]["model_version"] == "model-b"
    historical = profiles.profile(key, taxonomy_version="draft-0.2")
    assert historical["total_contents"] == 1
    assert {p["model_version"] for p in historical["partitions"]} == {"model-a", "model-b"}
    assert all(p["nodes"]["beauty"] == 1 for p in historical["partitions"])
    assert profiles.profile(key, model_version="missing")["coverage"]["with_analysis"] == 0
    assert profiles.profile(key, model_version="missing")["partitions"] == []


@db_test
def test_evidence_review_replaces_old_labels_in_current_profile_and_keeps_history(account):
    import copy

    first = event(account)
    previous = finish(first, "before-evidence-guard")
    second = event(account, run=1, observed="2026-12-02T00:00:00Z")
    v2_store.submit(second)
    reviewed = copy.deepcopy(previous)
    reviewed["request"] = second.request.model_dump(mode="json")
    reviewed["result"]["analysis"].update(
        model_version="after-evidence-guard",
        status="needs_review",
        topic_paths=[],
        input_version=prepare(second.request).input_version,
    )
    v2_store.complete(second.job_id, reviewed)
    key = profiles.account_key("synthetic", account[0])
    current = profiles.profile(key)
    assert current["total_contents"] == 1
    assert current["partitions"][0]["statuses"] == {"needs_review": 1}
    assert current["partitions"][0]["nodes"] == {}
    assert (
        profiles.profile(key, model_version="before-evidence-guard")["partitions"][0]["nodes"][
            "beauty"
        ]
        == 1
    )
    assert len(profiles.content_detail(key, second.request.content.content_key)["history"]) == 2


@db_test
def test_old_observation_arriving_in_later_run_does_not_win_and_platforms_do_not_merge(account):
    newer = event(account, observed="2026-12-03T00:00:00Z")
    finish(newer, "newer")
    late = event(account, run=1, revision="old", observed="2026-12-01T00:00:00Z")
    finish(late, "late-old")
    other_platform = event(account, source="tiktok")
    finish(other_platform)
    key = profiles.account_key("synthetic", account[0])
    assert profiles.profile(key)["partitions"][0]["model_version"] == "newer"
    directory = profiles.creators(account[0])
    assert {c["source"] for c in directory} == {"synthetic", "tiktok"}
    assert all(c["total_contents"] == 1 for c in directory)


@db_test
def test_attribution_correction_is_filtered_after_global_revision_selection(account):
    finish(event(account))
    correction = event(
        account,
        run=1,
        creator=account[0] + "-corrected",
        revision="r2",
        observed="2026-12-02T00:00:00Z",
    )
    finish(correction)
    assert not profiles.exists(profiles.account_key("synthetic", account[0]))
    assert profiles.exists(profiles.account_key("synthetic", account[0] + "-corrected"))
    assert profiles.profile(profiles.account_key("synthetic", account[0]))["total_contents"] == 0


@db_test
def test_http_creator_profile_filters_jobs_detail_and_stable_deep_link(account):
    e = event(account)
    finish(e)
    finish(event(account, run=1, item="two", observed="2026-12-02T00:00:00Z"))
    client = TestClient(app)
    key = profiles.account_key("synthetic", account[0])
    base = "/v2/pipeline/creators/" + key
    directory = client.get("/v2/pipeline/creators", params={"search": account[0]}).json()
    assert directory[0]["creator_key"] == key
    for route in ("creators", "people"):
        url = f"/v2/pipeline/{route}"
        assert client.get(url, params={"search": account[0], "source": "synthetic"}).json()
        assert client.get(url, params={"search": account[0], "source": "tiktok"}).json() == []
    p = client.get(base + "/profile").json()
    assert p["total_contents"] == 2 and p["scope"] == "creator_across_runs"
    assert client.get(base + "/profile", params={"node_id": "food"}).json()["evidence"] == []
    assert (
        client.get(base + "/profile", params={"since": "2026-12-01T00:00:00+07:00"}).json()[
            "total_contents"
        ]
        == 0
    )
    assert client.get(base + "/profile", params={"since": "2026-12-01T00:00:00"}).status_code == 422
    assert (
        client.get(
            base + "/profile",
            params={"since": "2026-12-02T00:00:00Z", "until": "2026-12-01T00:00:00Z"},
        ).status_code
        == 422
    )
    creator_jobs = client.get(base + "/jobs").json()
    assert {j["run_id"] for j in creator_jobs} == set(account[1])
    assert {j["title"] for j in creator_jobs} == {"A skincare guide."}
    run_jobs = client.get("/v2/pipeline/jobs", params={"run_id": account[1][0]}).json()
    assert [j["title"] for j in run_jobs] == ["A skincare guide."]
    assert client.get(base + "/contents/" + e.request.content.content_key).status_code == 200
    assert client.get(base + "/contents/not-owned").status_code == 404
    assert (
        client.get(
            "/v2/pipeline/creators/" + profiles.account_key("synthetic", "missing") + "/profile"
        ).status_code
        == 404
    )
    assert client.get("/v2/pipeline/creators?limit=0").status_code == 422
    # Legacy per-run profiles remain isolated.
    assert (
        client.get("/v2/pipeline/profile", params={"run_id": account[1][0]}).json()[
            "total_contents"
        ]
        == 1
    )
