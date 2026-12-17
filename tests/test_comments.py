import json
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import httpx
import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from kol import comment_store as store
from kol import comment_worker, v2_store
from kol.api import app
from kol.comment_model import CommentAPIError, ProviderConfig, analyze, validate_decision
from kol.comment_providers import Fallback, analyze_chat
from kol.comment_source import CommentSourceError, collect, paged_sample, parse_comments
from kol.db import connect, migrate
from kol.multimodal import digest


def config():
    return ProviderConfig(key="test-secret-never-log")


def test_paginated_unique_sample_and_cursor_loop():
    def page(start):
        return {
            "status_code": 0,
            "cursor": start + 19,
            "has_more": 1,
            "comments": [{"cid": str(i), "text": "x"} for i in range(start, start + 20)],
        }

    result = paged_sample(page(0), lambda cursor: page(int(cursor)), "123", 100)
    assert len({i["source_comment_id"] for i in result["comments"]}) == 100
    assert result["report"]["pages"] == 6
    assert (
        paged_sample(page(0), lambda _: page(0), "123", 100)["report"]["stop_reason"]
        == "pagination_stopped"
    )


@pytest.mark.parametrize("name", ["groq", "local"])
def test_fallback_adapter(name):
    provider = Fallback(name, "mock-model", 10, "fake")

    def reply(req):
        assert "private-native-id" not in req.content.decode()
        assert ("authorization" in req.headers) == (name == "groq")
        payload = decision()
        if name == "local":
            assert json.loads(req.content)["format"]["required"] == ["c0"]
            payload = {
                d["ref"]: {k: v for k, v in d.items() if k != "ref"} for d in payload["comments"]
            }
        msg = {"content": json.dumps(payload)}
        body = (
            {"choices": [{"finish_reason": "stop", "message": msg}]}
            if name == "groq"
            else {"done": True, "done_reason": "stop", "message": msg}
        )
        return httpx.Response(200, json=dict(body, model=provider.model))

    result = analyze_chat(provider, request(), httpx.MockTransport(reply))
    assert result["provider"] == name and result["provider_fingerprint"] == provider.fingerprint


def request():
    return {
        "context": {"text": "Review son", "is_excerpt": False},
        "items": [
            {
                "ref": "c0",
                "text": "Màu đẹp nhưng giá cao",
                "comment_key": "private-native-id",
                "revision": "r1",
            }
        ],
    }


def decision(items=None):
    return {
        "comments": [
            {
                "ref": item["ref"],
                "status": "analyzed",
                "opinions": [
                    {
                        "target": "product",
                        "aspect": "Giá",
                        "sentiment": "negative",
                        "evidence": item["text"],
                    }
                ],
            }
            for item in (items or request()["items"])
        ]
    }


def response(payload=None, **changes):
    return {
        **{
            "stop_reason": "end_turn",
            "model": "gateway-reported-alias",
            "content": [{"type": "text", "text": json.dumps(payload or decision())}],
            "usage": {"input_tokens": 100, "output_tokens": 50},
        },
        **changes,
    }


def test_messages_payload_has_no_identifiers_and_never_calls_local_model():
    seen = []

    def handle(r):
        seen.append(r)
        assert str(r.url) == "https://1gw.gwai.cloud/v1/messages"
        assert r.headers["x-api-key"] == config().key
        body = json.loads(r.content)
        assert "private-native-id" not in json.dumps(body)
        assert "comment_key" not in body["messages"][0]["content"]
        return httpx.Response(200, json=response())

    result = analyze(config(), request(), httpx.MockTransport(handle))
    assert len(seen) == 1 and result["review_status"] == "pending"
    assert result["requested_model"] == "claude-sonnet-4-6"
    assert result["reported_model"] == "gateway-reported-alias"
    assert result["usage"]["input_tokens"] == 100


@pytest.mark.parametrize(
    "change",
    [
        {"stop_reason": "max_tokens"},
        {"content": [{"type": "tool_use"}]},
        {"content": [{"type": "text", "text": "not json"}]},
    ],
)
def test_incomplete_or_invalid_provider_output_is_not_a_label(change):
    with pytest.raises(CommentAPIError):
        analyze(
            config(),
            request(),
            httpx.MockTransport(lambda _: httpx.Response(200, json=response(**change))),
        )


@pytest.mark.parametrize("status", [302, 403, 429, 502])
def test_http_errors_no_retry_no_redirect_or_secret_in_errors(status):
    calls = []

    def handle(r):
        calls.append(r)
        return httpx.Response(status, text=config().key, headers={"Location": "https://evil.test/"})

    with pytest.raises(CommentAPIError) as error:
        analyze(config(), request(), httpx.MockTransport(handle))
    assert len(calls) == 1 and error.value.http_status == status
    assert config().key not in str(error.value)


def test_quote_reference_and_status_guards():
    raw = decision()
    raw["comments"][0]["opinions"][0]["evidence"] = "bịa bằng chứng"
    with pytest.raises(CommentAPIError, match="evidence"):
        validate_decision(raw, request()["items"])

    raw = decision()
    raw["comments"][0]["ref"] = "c1"
    with pytest.raises(CommentAPIError, match="comment_mismatch"):
        validate_decision(raw, request()["items"])
    raw = decision()
    raw["comments"][0]["status"] = "needs_review"
    with pytest.raises(CommentAPIError, match="status"):
        validate_decision(raw, request()["items"])
    raw["comments"][0]["opinions"] = []
    assert validate_decision(raw, request()["items"])["comments"][0]["opinions"] == []
    raw["comments"].append(raw["comments"][0])
    with pytest.raises(CommentAPIError, match="mismatch"):
        validate_decision(raw, request()["items"])


def test_reasoning_blocks_are_discarded_and_only_final_json_is_validated():
    body = response()
    body["content"].insert(0, {"type": "thinking", "thinking": "private reasoning never stored"})
    result = analyze(
        config(), request(), httpx.MockTransport(lambda _: httpx.Response(200, json=body))
    )
    assert result["comments"] and "private reasoning" not in json.dumps(result)


def test_provider_config_is_dedicated_and_fingerprint_excludes_key(tmp_path, monkeypatch):
    file = tmp_path / ".env.comments"
    file.write_text("COMMENT_API_KEY=first\nCOMMENT_API_MODEL=test-model\n", encoding="utf-8")
    monkeypatch.setenv("COMMENT_API_ENV_FILE", str(file))
    loaded = ProviderConfig.load()
    assert loaded.model == "test-model"
    assert replace(loaded, key="other").fingerprint == loaded.fingerprint
    assert replace(loaded, model="new-model").fingerprint != loaded.fingerprint
    monkeypatch.setenv("COMMENT_API_BASE_URL", "https://user:secret@evil.test/path")
    with pytest.raises(CommentAPIError, match="invalid_provider"):
        ProviderConfig.load()


def source_body(n=2):
    return {
        "status_code": 0,
        "has_more": 1,
        "comments": [
            {
                "cid": str(i),
                "aweme_id": "123",
                "text": "Giá cao " + str(i),
                "create_time": 1700000000,
                "reply_id": "0",
                "user": {"nickname": "do not retain"},
            }
            for i in range(1, n + 1)
        ],
    }


def test_comment_sample_limit_dedup_source_timestamps_and_no_author_metadata():
    body = source_body(30)
    body["comments"].insert(0, body["comments"][0])
    result = parse_comments(body, "123", 20)
    assert len(result["comments"]) == 20
    assert result["report"]["has_more"] and not result["report"]["includes_replies"]
    assert result["comments"][0]["published_at"].startswith("2023-")
    assert "nickname" not in json.dumps(result)
    result = parse_comments({"status_code": 0, "comments": None, "has_more": 0}, "123", 20)
    assert result["comments"] == []
    with pytest.raises(CommentSourceError, match="access"):
        parse_comments({}, "123", 20)
    bad = source_body()
    bad["comments"][0]["aweme_id"] = "999"
    with pytest.raises(CommentSourceError, match="mismatch"):
        parse_comments(bad, "123", 20)
    with pytest.raises(CommentSourceError, match="invalid_source_url"):
        collect({"source": "tiktok", "source_id": "123", "url": "http://127.0.0.1/video/123"})


db_test = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1" or os.getenv("AUTOMATION_TEST_ISOLATED") != "1",
    reason="Requires explicitly isolated PostgreSQL schema",
)


@pytest.fixture
def clean_comments(monkeypatch):
    migrate()
    monkeypatch.setenv("COMMENTS_ENABLED", "1")
    with connect() as conn:
        assert (
            conn.execute("SELECT current_schema() AS s")
            .fetchone()["s"]
            .startswith("creator_checks_")
        )
    yield
    with connect() as conn:
        conn.execute("""TRUNCATE v2_comment_attempts,v2_comment_items,v2_comment_jobs,
            v2_comment_collections,v2_comment_dispatches,v2_comment_workers,
            v2_collection_items,v2_collection_tasks,v2_watches,v2_contents,v2_current,
            v2_jobs,v2_outbox,v2_profile_contributions,v2_profile_buckets CASCADE""")


@db_test
def test_quota_routes_same_job_and_local_yields_to_posts(clean_comments):
    collected(post_fixture())
    store.prepare_jobs(config())
    providers = [Fallback("groq", "groq-model", 1, "fake"), Fallback("local", "local-model", None)]
    first = store.reserve_request(config(), providers)
    store.finish_request(first, error=CommentAPIError("provider_http_error", 429, "3600"))
    second = store.reserve_request(config(), providers)
    assert second["job_id"] == first["job_id"] and second["provider"] == "groq"
    store.finish_request(second, error=CommentAPIError("provider_http_error", 429, "3600"))
    with connect() as conn:
        conn.execute("UPDATE v2_jobs SET state='queued'")
    assert store.reserve_request(config(), providers) is None
    with connect() as conn:
        conn.execute("UPDATE v2_jobs SET state='completed'")
    third = store.reserve_request(config(), providers)
    assert third["job_id"] == first["job_id"] and third["provider"] == "local"
    assert store.status()["requests_today"] == store.status()["groq_requests_today"] == 1


@db_test
def test_post_comment_filter_keeps_other_posts_out(clean_comments):
    collected(post_fixture())
    comment_worker.step(config(), infer_fake)
    data = store.profile()
    key = data["posts"][0]["content_key"]
    filtered = store.profile(content_key=key)
    assert {p["content_key"] for p in filtered["posts"]} == {key}
    assert filtered["evidence"]
    assert all(e["content_key"] == key for e in filtered["evidence"])
    missing = store.profile(content_key="f" * 64)
    assert missing["posts"] == missing["evidence"] == []


def post_fixture(revision="r1", observed="2026-12-01T00:00:00Z"):
    from test_creator_profiles import event

    e = event(
        ("comment-fixture", ["comment-run", "comment-run-2"]),
        source="tiktok",
        revision=revision,
        observed=observed,
    )
    v2_store.submit(e)
    return e


def collected(e, count=2):
    cid = store.enqueue(e.request.content.content_key)
    task = store.claim_collection()
    task_source = task["source_id"]
    data = source_body(count)
    for item in data["comments"]:
        item["aweme_id"] = task_source
    sample = parse_comments(data, task_source, 20)
    assert store.finish_collection(task, sample=sample)
    assert not store.finish_collection(task, sample=sample)
    return cid


def infer_fake(cfg, req):
    return {
        **decision(req["items"]),
        "requested_model": cfg.model,
        "reported_model": "mock",
        "provider_fingerprint": cfg.fingerprint,
        "usage": {"input_tokens": 20},
        "label_origin": "llm_proposal",
        "review_status": "pending",
    }


@db_test
def test_end_to_end_comments_do_not_change_post_labels_or_counts(clean_comments):
    from test_creator_profiles import finish

    from kol.creator_profiles import account_key, profile

    e = post_fixture()
    finish(e)
    before = profile(account_key("tiktok", "comment-fixture"))
    cid = collected(e)
    assert not store.progress(cid)["complete"]
    assert comment_worker.step(config(), infer_fake)
    assert store.progress(cid)["complete"]
    assert store.status()["requests_today"] == 1
    result = store.profile(account_key("tiktok", "comment-fixture"))
    assert result["totals"]["sampled"] == result["totals"]["analyzed"] == 2
    assert result["groups"][0]["comments"] == 2 and result["groups"][0]["posts"] == 1
    assert result["review_status"] == "pending"
    after = profile(account_key("tiktok", "comment-fixture"))
    assert before["total_contents"] == after["total_contents"] == 1
    assert before["partitions"] == after["partitions"]


@db_test
def test_daily_budget_atomic_including_timeout_and_crash_no_resend(clean_comments):
    e = post_fixture()
    cid = collected(e, count=12)
    with connect() as conn:
        items = conn.execute(
            "SELECT comment_key FROM v2_comment_items WHERE collection_id=%s ORDER BY comment_key",
            (cid,),
        ).fetchall()
        for i in range(12):
            conn.execute(
                """INSERT INTO v2_comment_jobs(job_id,provider_fingerprint,request)
                VALUES (%s,%s,%s)""",
                (str(i), config().fingerprint, Jsonb(request())),
            )
            conn.execute(
                "UPDATE v2_comment_items SET job_id=%s,ref='c0' WHERE collection_id=%s AND comment_key=%s",
                (str(i), cid, items[i]["comment_key"]),
            )
    with ThreadPoolExecutor(max_workers=4) as pool:
        tasks = list(pool.map(lambda _: store.reserve_request(config()), range(12)))
    assert len([t for t in tasks if t]) == 10
    assert store.status()["requests_today"] == 10
    assert store.reserve_request(config()) is None
    first = next(t for t in tasks if t)
    store.finish_request(first, error=CommentAPIError("provider_timeout"))
    with connect() as conn:
        conn.execute(
            "UPDATE v2_comment_jobs SET lease_until=now()-interval '1 second' WHERE state='running'"
        )
    assert store.reserve_request(config()) is None
    with connect() as conn:
        assert (
            conn.execute(
                "SELECT count(*) AS n FROM v2_comment_jobs WHERE error_code='request_outcome_unknown'"
            ).fetchone()["n"]
            == 9
        )
        conn.execute("UPDATE v2_comment_attempts SET budget_day=budget_day-1")
    next_day = store.reserve_request(config())
    assert next_day and next_day["job_id"] not in {t["job_id"] for t in tasks if t}
    assert not store.finish_request(first, result=infer_fake(config(), request()))


@db_test
def test_cache_identical_sample_but_edit_context_invalidates_and_failure_hides_old(clean_comments):
    e = post_fixture()
    first = collected(e)
    comment_worker.step(config(), infer_fake)
    assert store.enqueue(e.request.content.content_key) == first
    with connect() as conn:
        conn.execute("UPDATE v2_comment_collections SET created_at=now()-interval '7 hours'")
    second = collected(e)
    assert second != first
    store.prepare_jobs(config())
    assert store.progress(second)["complete"]
    assert store.status()["requests_today"] == 1
    post_fixture(revision="r2", observed="2026-12-02T00:00:00Z")
    assert not store.profile()["evidence"]
    with connect() as conn:
        conn.execute("UPDATE v2_comment_collections SET created_at=now()-interval '7 hours'")
    third = store.enqueue(e.request.content.content_key)
    task = store.claim_collection()
    store.finish_collection(task, error_code="source_access_required")
    assert store.progress(third)["state"] == "failed" and not store.profile()["evidence"]


@db_test
def test_dispatch_adopts_only_tracked_posts_idempotency_and_no_local_model(clean_comments):
    from kol import automation

    e = post_fixture()
    assert store.dispatch("before-watch") == []
    w = automation.register(automation.WatchRequest(url="https://www.tiktok.com/@fixture"))
    automation.schedule()
    task = automation.claim()
    with connect() as conn:
        conn.execute(
            """INSERT INTO v2_collection_items(task_id,item_key,line_number,content_key,
            disposition,raw_sha256) VALUES (%s,'fixture',1,%s,'accepted',%s)""",
            (task["task_id"], e.request.content.content_key, digest("raw")),
        )
    ids = store.dispatch("after-watch")
    assert len(ids) == 1 and store.dispatch("after-watch") == ids
    assert store.dispatch("second-tick") == []
    automation.toggle(w["watch_id"], False)
    with connect() as conn:
        conn.execute(
            "UPDATE v2_comment_collections SET state='failed',created_at=now()-interval '7 hours'"
        )
    assert store.dispatch("paused-watch") == []


@db_test
def test_comments_http_configuration_empty_and_guarded_inputs(clean_comments, monkeypatch):
    client = TestClient(app)
    assert client.get("/v2/comments/profile").json()["posts"] == []
    assert client.get("/v2/comments/collections/missing").status_code == 404
    assert client.get("/v2/comments/profile?creator_key=bad").status_code == 404
    assert (
        client.post("/v2/comments/collections", json={"content_key": "not-a-key"}).status_code
        == 422
    )
    assert (
        client.post("/v2/comments/collections", json={"content_key": "a" * 64}).status_code == 404
    )
    monkeypatch.setenv("COMMENTS_ENABLED", "0")
    assert (
        client.post("/v2/comments/dispatch", json={"dispatch_id": "disabled"}).json()[
            "collection_ids"
        ]
        == []
    )
    assert (
        client.post("/v2/comments/collections", json={"content_key": "a" * 64}).status_code == 409
    )
    assert not comment_worker.step(
        replace(config(), key=""), lambda *a: pytest.fail("must not call")
    )


@db_test
def test_explicit_retry_preserves_attempts_and_reuses_success_cache(clean_comments):
    e = post_fixture()
    cid = collected(e)
    store.heartbeat(
        "external_api", {"configured": True, "provider_fingerprint": config().fingerprint}
    )

    def rejected(*args):
        raise CommentAPIError("provider_http_error", 500)

    comment_worker.step(config(), rejected)
    failed = store.profile()["posts"][0]["failed_jobs"][0]
    new_id = store.retry_job(failed)
    assert new_id != failed
    with pytest.raises(ValueError, match="already_retried"):
        store.retry_job(failed)
    assert comment_worker.step(config(), infer_fake)
    assert store.progress(cid)["complete"] and store.status()["requests_today"] == 2
    with connect() as conn:
        assert (
            conn.execute("SELECT state FROM v2_comment_jobs WHERE job_id=%s", (failed,)).fetchone()[
                "state"
            ]
            == "failed"
        )
        conn.execute("UPDATE v2_comment_collections SET created_at=now()-interval '7 hours'")
    next_sample = collected(e)
    store.prepare_jobs(config())
    assert store.progress(next_sample)["complete"] and store.status()["requests_today"] == 2
