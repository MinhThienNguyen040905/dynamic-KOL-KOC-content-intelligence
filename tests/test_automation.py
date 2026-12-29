import copy
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from kol import automation, collector_agent, identity_links
from kol.api import app
from kol.creator_profiles import account_key
from kol.db import connect, migrate
from kol.source_profiles import collect_profile, profile_url, tiktok_facts
from kol.v2_events import ContentEnvelope


@pytest.mark.parametrize(
    "value",
    [
        "file:///tmp/x",
        "http://127.0.0.1/profile",
        "https://youtube.com.evil.test/@a",
        "https://www.tiktok.com:8443/@a",
        "https://user:secret@www.tiktok.com/@a",
        "https://www.tiktok.com/@a/video/123",
        "https://youtu.be/abc",
        "https://www.instagram.com/p/abc",
        "https://www.facebook.com/groups/123",
        "https://www.youtube.com/watch?v=x",
    ],
)
def test_watch_rejects_arbitrary_hosts_credentials_and_post_urls(value):
    with pytest.raises(ValueError):
        profile_url(value)


def test_watch_url_and_budget_validation():
    body = automation.WatchRequest(url="https://www.tiktok.com/@duyluandethuong?lang=en")
    assert body.url == "https://www.tiktok.com/@duyluandethuong"
    assert body.content_limit == 10 and body.interval_hours == 6
    for updates in [{"content_limit": 31}, {"interval_hours": 0}, {"unexpected": True}]:
        with pytest.raises(ValueError):
            automation.WatchRequest.model_validate({"url": body.url, **updates})


def snapshot(source, native_id, url, links=(), name="Example Creator", avatar_url=None):
    result = {
        "source": source,
        "creator_id": native_id,
        "url": url,
        "display_name": name,
        "aliases": [url],
        "links": list(links),
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "provider": "public-profile-v1",
        "bio": "Public profile fixture",
    }
    if avatar_url:
        result["avatar_url"] = avatar_url
    result["sha256"] = hashlib.sha256(
        json.dumps(result, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    return result


def test_identity_requires_reciprocal_profile_links_and_name_corroboration():
    a = snapshot("youtube", "native-a", "https://www.youtube.com/@example")
    b = snapshot("tiktok", "native-b", "https://www.tiktok.com/@example")
    assert not identity_links.matching(a, b)  # Same name alone is never enough.
    a["links"] = [b["url"]]
    assert not identity_links.matching(a, b)
    b["links"] = [a["url"]]
    assert identity_links.matching(a, b)
    b["display_name"] = "Unrelated Guest"
    assert not identity_links.matching(a, b)
    b["display_name"] = a["display_name"]
    b["source"] = a["source"]
    assert not identity_links.matching(a, b)


def test_profile_parser_uses_tiktok_native_id_and_profile_bio_not_video_text():
    payload = {
        "__DEFAULT_SCOPE__": {
            "webapp.user-detail": {
                "userInfo": {
                    "user": {
                        "secUid": "native-secondary-id",
                        "uniqueId": "handle",
                        "nickname": "Display name",
                        "avatarMedium": "https://p16-sign.tiktokcdn.com/avatar.jpeg",
                        "signature": "My bio",
                        "bioLink": {"link": "https://www.youtube.com/@example"},
                    }
                }
            }
        }
    }
    html = '<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__">' + json.dumps(payload) + "</script>"
    result = tiktok_facts(html)
    assert result["creator_id"] == "native-secondary-id"
    assert result["avatar_url"] == "https://p16-sign.tiktokcdn.com/avatar.jpeg"
    assert "youtube.com" in result["bio"]
    with pytest.raises(ValueError):
        collect_profile("https://www.facebook.com/example")


def test_profile_fallback_is_bounded_and_name_variants_are_only_corroboration(monkeypatch):
    from kol import source_profiles

    user = {
        "secUid": "native",
        "uniqueId": "handle",
        "nickname": "Duy Luân",
        "bioLink": None,
        "avatarMedium": "https://tiktokcdn.com.evil.test/avatar.jpeg",
        "avatarThumb": "https://p16.tiktokcdn.com/avatar.jpeg",
    }
    html = (
        '<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__">'
        + json.dumps({"__DEFAULT_SCOPE__": {"webapp.user-detail": {"userInfo": {"user": user}}}})
        + "</script>"
    )
    calls = []
    monkeypatch.setattr(
        source_profiles, "public_html", lambda url: "<html>No server metadata</html>"
    )

    def browser(url):
        calls.append(url)
        return html

    monkeypatch.setattr(source_profiles, "browser_html", browser)
    result = source_profiles.collect_profile("https://www.tiktok.com/@handle")
    assert result["creator_id"] == "native" and len(calls) == 1
    assert result["avatar_url"] == user["avatarThumb"]
    assert identity_links.normalized_name("Duy Luân") == identity_links.normalized_name("Duy Luan")


db_test = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1" or os.getenv("AUTOMATION_TEST_ISOLATED") != "1",
    reason="Requires an explicitly isolated PostgreSQL test schema",
)


@pytest.fixture
def clean_automation():
    migrate()
    with connect() as conn:
        assert (
            conn.execute("SELECT current_schema() AS s")
            .fetchone()["s"]
            .startswith("creator_checks_")
        )
    yield
    with connect() as conn:
        conn.execute("""TRUNCATE v2_collection_items,v2_collection_tasks,v2_watches,
        v2_collection_dispatches,
        v2_identity_edges,v2_identity_audit,v2_profile_history,v2_account_profiles,
        v2_collector_status,v2_current,v2_jobs,v2_contents,v2_outbox,v2_imports CASCADE""")


def watch():
    return automation.register(automation.WatchRequest(url="https://www.tiktok.com/@example"))


@db_test
def test_schedule_idempotency_pause_resume_lease_and_fenced_results(clean_automation):
    first = watch()
    assert watch()["watch_id"] == first["watch_id"]
    assert automation.schedule() == 1
    assert automation.schedule() == 0
    task = automation.claim()
    assert task["attempts"] == 1
    assert automation.claim() is None
    assert automation.heartbeat(task)
    automation.toggle(first["watch_id"], False)
    assert not automation.heartbeat(task)
    assert automation.finish(task, "cancelled")
    automation.toggle(first["watch_id"], True)
    assert automation.schedule() == 1
    resumed = automation.claim()
    assert resumed["task_id"] != task["task_id"]
    assert resumed["claim_token"] != task["claim_token"]
    assert not automation.finish(task, "completed")
    with connect() as conn:
        conn.execute("UPDATE v2_collection_tasks SET lease_until=now()-interval '1 second'")
    recovered = automation.claim()
    assert recovered["claim_token"] != resumed["claim_token"]
    assert not automation.heartbeat(resumed)
    assert automation.finish(recovered, "completed", {"accepted": 1})


@db_test
def test_remove_watch_stops_collection_and_preserves_history(clean_automation):
    first = watch()
    key = identity_links.save_profile(snapshot("tiktok", "native-example", first["url"]))
    assert automation.schedule() == 1
    task = automation.claim()
    client = TestClient(app)
    watches_path = "/v2/pipeline/automation/watches"
    path = f"{watches_path}/{first['watch_id']}"

    assert client.delete(path).status_code == 200
    assert client.delete(path).status_code == 200
    assert client.get(watches_path).json() == []
    people_path = "/v2/pipeline/people"
    assert client.get(people_path, params={"hide_unfollowed": True}).json() == []
    assert client.get(f"{people_path}/p1-{key}/profile").status_code == 200
    assert client.patch(path, json={"enabled": True}).status_code == 404
    assert automation.schedule() == 0
    assert automation.claim() is None
    assert not automation.heartbeat(task)
    assert automation.tasks()[0]["state"] == "cancelled"

    restored = client.post(watches_path, json={"url": first["url"], "interval_hours": 12})
    assert restored.status_code == 200
    assert restored.json()["watch_id"] == first["watch_id"]
    assert restored.json()["interval_hours"] == 12
    assert len(client.get(people_path, params={"hide_unfollowed": True}).json()) == 1
    assert automation.schedule() == 1
    assert automation.claim()["task_id"] != task["task_id"]
    assert not automation.finish(task, "completed")


@db_test
def test_airflow_dispatch_retry_keeps_batch_and_does_not_advance_schedule(clean_automation):
    first = watch()
    client = TestClient(app)
    path = "/v2/pipeline/automation/dispatch"
    response = client.post(path, json={"dispatch_id": "scheduled__one"})
    assert response.status_code == 200
    ids = response.json()["task_ids"]
    assert len(ids) == 1
    due = automation.watches()[0]["next_run_at"]
    assert due > first["next_run_at"]
    task = automation.claim()
    assert automation.finish(task, "completed")
    # Even if the next collection is now due, a retry must return the original batch.
    with connect() as conn:
        conn.execute("UPDATE v2_watches SET next_run_at=now()-interval '1 second'")
    assert client.post(path, json={"dispatch_id": "scheduled__one"}).json()["task_ids"] == ids
    assert len(automation.tasks()) == 1
    assert len(automation.schedule("scheduled__two")) == 1
    assert automation.scheduler_status()["online"]
    assert client.post(path, json={"dispatch_id": ""}).status_code == 422
    automation.toggle(first["watch_id"], False)
    assert automation.schedule("scheduled__paused") == []


@db_test
def test_dispatch_adopts_active_tasks_and_exhausted_lease_is_failed(clean_automation):
    watch()
    automation.schedule()
    active = automation.tasks()[0]["task_id"]
    assert automation.schedule("cutover") == [active]
    assert automation.schedule("next") == []
    with connect() as conn:
        conn.execute(
            """UPDATE v2_collection_tasks SET state='running',attempts=3,
        lease_until=now()-interval '1 second' WHERE task_id=%s""",
            (active,),
        )
    automation.schedule("lease-check")
    assert automation.task_progress(active)["state"] == "failed"


@db_test
def test_parallel_airflow_dispatches_create_one_active_task(clean_automation):
    watch()
    with ThreadPoolExecutor(max_workers=2) as pool:
        batches = list(pool.map(automation.schedule, ["parallel-a", "parallel-b"]))
    assert sorted(map(len, batches)) == [0, 1]
    assert len(automation.tasks()) == 1
    task_id = automation.tasks()[0]["task_id"]
    automation.toggle(automation.watches()[0]["watch_id"], False)
    assert automation.task_progress(task_id)["state"] == "cancelled"
    with connect() as conn:
        conn.execute("UPDATE v2_collection_dispatches SET created_at=now()-interval '4 minutes'")
    assert not automation.scheduler_status()["online"]


@db_test
def test_workflow_waits_for_raw_normalization_and_canonical_result(clean_automation, tmp_path):
    from test_creator_profiles import event, finish

    watch()
    automation.schedule("workflow")
    task = automation.claim()
    assert not automation.task_progress(task["task_id"])["complete"]
    e = event(("workflow-fixture", ["one", "two"]), source="tiktok")
    raw = tmp_path / "content.jsonl"
    raw.write_text(json.dumps(e.request.content.model_dump(mode="json")) + "\n", encoding="utf-8")
    collector_agent.publish_records(task, raw)
    automation.finish(task, "completed")
    p = automation.task_progress(task["task_id"])
    assert p["processing"]["pending"] == 1 and not p["complete"]
    with connect() as conn:
        envelope = ContentEnvelope.model_validate(
            conn.execute("SELECT body FROM v2_outbox").fetchone()["body"]
        )
    finish(envelope)
    p = automation.task_progress(task["task_id"])
    assert p["complete"] and p["processing"]["completed"] == 1
    with connect() as conn:
        conn.execute("UPDATE v2_jobs SET state='failed'")
    p = automation.task_progress(task["task_id"])
    assert not p["complete"] and p["processing"]["failed"] == 1
    client = TestClient(app)
    assert client.get("/v2/pipeline/automation/tasks/missing/progress").status_code == 404
    assert (
        client.get("/v2/pipeline/automation/tasks/" + task["task_id"] + "/progress").status_code
        == 200
    )


@db_test
def test_atomic_raw_outbox_resume_reordered_records_and_quarantine(clean_automation, tmp_path):
    from test_creator_profiles import event, finish

    watch()
    automation.schedule()
    task = automation.claim()
    e = event(("automation-fixture", ["unused-a", "unused-b"]), source="tiktok")
    record = e.request.content.model_dump(mode="json")
    raw = tmp_path / "content.jsonl"
    raw.write_text(json.dumps(record) + "\n", encoding="utf-8")
    assert collector_agent.publish_records(task, raw) == {"accepted": 1, "quarantined": 0}
    collector_agent.publish_records(task, raw)
    other = copy.deepcopy(record)
    other["source_id"] += "-two"
    invalid = {**record, "creator_id": None}
    raw.write_text("\n".join(map(json.dumps, [other, record, invalid])) + "\n", encoding="utf-8")
    assert collector_agent.publish_records(task, raw) == {"accepted": 2, "quarantined": 1}
    assert len(list(tmp_path.glob("source-content-*.jsonl"))) == 2
    with connect() as conn:
        assert conn.execute("SELECT count(*) AS n FROM v2_collection_items").fetchone()["n"] == 3
        outbox = conn.execute("SELECT * FROM v2_outbox").fetchall()
    assert len(outbox) == 2 and all(r["topic"] == "content.v2.raw" for r in outbox)
    # Simulate raw normalization and a deterministic model fixture, without Kafka/API calls.
    for row in outbox:
        envelope = ContentEnvelope.model_validate(row["body"])
        finish(envelope)
    from kol import creator_profiles

    avatar_url = "https://p16.tiktokcdn.com/avatar.jpeg"
    name = "Nghệ danh mẫu"
    key = identity_links.save_profile(
        snapshot(
            "tiktok", "automation-fixture", task["watch"]["url"], name=name, avatar_url=avatar_url
        )
    )
    p = creator_profiles.profile(account_key("tiktok", "automation-fixture"))
    assert p["total_contents"] == 2 and p["partitions"][0]["nodes"]["beauty"] == 2
    assert (p["creator"]["display_name"], p["creator"]["avatar_url"]) == (name, avatar_url)
    client = TestClient(app)
    base = "/v2/pipeline"
    for directory in ("creators", "people"):
        records = client.get(f"{base}/{directory}", params={"search": name}).json()
        assert [(r["display_name"], r["avatar_url"]) for r in records] == [(name, avatar_url)]
    person = client.get(f"{base}/people/p1-{key}/profile").json()["creator"]
    assert (person["display_name"], person["avatar_url"]) == (name, avatar_url)
    detail = creator_profiles.content_detail(
        p["creator"]["creator_key"], e.request.content.content_key
    )
    assert detail["collections"][0]["task_id"] == task["task_id"]
    automation.toggle(task["watch_id"], False)
    with pytest.raises(collector_agent.CollectionCancelled):
        collector_agent.publish_records(task, raw)
    client = TestClient(app)
    directory = "/v2/pipeline/creators"
    assert len(client.get(directory, params={"hide_unfollowed": True}).json()) == 1
    automation.remove(task["watch_id"])
    assert client.get(directory, params={"hide_unfollowed": True}).json() == []
    assert (
        client.get(f"{directory}/{p['creator']['creator_key']}/profile").json()["total_contents"]
        == 2
    )


@db_test
def test_evidence_activation_retraction_history_and_person_profile(clean_automation):
    from test_creator_profiles import event, finish

    a = snapshot(
        "youtube",
        "native-a",
        "https://www.youtube.com/@example",
        ["https://www.tiktok.com/@example"],
    )
    b = snapshot("tiktok", "native-b", "https://www.tiktok.com/@example", [a["url"]])
    ak, bk = identity_links.save_profile(a), identity_links.save_profile(b)
    assert identity_links.reconcile() == 1
    finish(event(("native-a", ["one", "two"]), source="youtube"))
    finish(event(("native-b", ["one", "two"]), source="tiktok"))
    p = identity_links.profile("p1-" + ak)
    assert p["total_contents"] == 2
    assert p["partitions"][0]["nodes"]["beauty"] == 2
    assert set(p["identity"]["accounts"]) == {ak, bk}
    assert identity_links.people()[0]["account_count"] == 2
    assert identity_links.people()[0]["run_count"] == 1
    # Every account-anchored old link still resolves after a merge.
    assert identity_links.profile("p1-" + bk)["total_contents"] == 2
    tampered = {**b, "display_name": "tampered"}
    with pytest.raises(ValueError):
        identity_links.save_profile(tampered)
    new_b = snapshot("tiktok", "native-b", b["url"], [])
    identity_links.save_profile(new_b)
    assert identity_links.reconcile() == 0
    assert identity_links.profile("p1-" + ak)["total_contents"] == 1
    with connect() as conn:
        assert conn.execute("SELECT count(*) AS n FROM v2_profile_history").fetchone()["n"] == 3
        assert (
            conn.execute(
                "SELECT active FROM v2_identity_audit ORDER BY id DESC LIMIT 1"
            ).fetchone()["active"]
            is False
        )


@db_test
def test_expiry_and_reassigned_handle_do_not_keep_merging_accounts(clean_automation):
    a = snapshot(
        "youtube",
        "native-a",
        "https://www.youtube.com/@example",
        ["https://www.tiktok.com/@example"],
    )
    b = snapshot("tiktok", "native-b", "https://www.tiktok.com/@example", [a["url"]])
    ak, bk = identity_links.save_profile(a), identity_links.save_profile(b)
    identity_links.reconcile()
    with connect() as conn:
        conn.execute(
            "UPDATE v2_account_profiles SET expires_at=now()-interval '1 second' WHERE creator_key=%s",
            (bk,),
        )
    assert identity_links.profile("p1-" + ak)["identity"]["status"] == "single_account"
    identity_links.save_profile(snapshot("tiktok", "new-native-id", b["url"], [a["url"]]))
    with connect() as conn:
        assert conn.execute(
            "SELECT expires_at<=now() AS expired FROM v2_account_profiles WHERE creator_key=%s",
            (bk,),
        ).fetchone()["expired"]


@db_test
def test_related_watch_is_automatic_bounded_and_nonrecursive(clean_automation, tmp_path):
    a = snapshot(
        "tiktok",
        "native-a",
        "https://www.tiktok.com/@example",
        ["https://www.youtube.com/@example"],
    )
    b = snapshot("youtube", "native-b", "https://www.youtube.com/@example", [a["url"]])
    watch()
    automation.schedule()
    task = automation.claim()

    def runner(argv, task, log, timeout):
        payload = a if argv[argv.index("--url") + 1] == a["url"] else b
        output = argv[argv.index("--output") + 1]
        from pathlib import Path

        Path(output).write_text(json.dumps(payload), encoding="utf-8")
        return 0

    result = collector_agent.profiles_for_watch(task, tmp_path, runner)
    assert result["related_watches"] == 1
    child = next(w for w in automation.watches() if w["root_watch_id"])
    assert child["discover_related"] is False
    collector_agent.profiles_for_watch(task, tmp_path, runner)
    assert len(automation.watches()) == 2
    automation.remove(child["watch_id"])
    assert collector_agent.profiles_for_watch(task, tmp_path, runner)["related_watches"] == 0
    assert len(automation.watches()) == 1


@db_test
def test_automation_http_validation_and_empty_person_directory(clean_automation):
    client = TestClient(app)
    assert client.get("/v2/pipeline/people").json() == []
    assert client.get("/v2/pipeline/automation/status").json()["collector"]["online"] is False
    response = client.post(
        "/v2/pipeline/automation/watches", json={"url": "https://www.tiktok.com/@example"}
    )
    assert response.status_code == 200
    key = response.json()["watch_id"]
    assert (
        client.patch("/v2/pipeline/automation/watches/" + key, json={"enabled": False}).json()[
            "enabled"
        ]
        is False
    )
    assert (
        client.post(
            "/v2/pipeline/automation/watches", json={"url": "http://127.0.0.1/"}
        ).status_code
        == 422
    )
    assert (
        client.patch("/v2/pipeline/automation/watches/missing", json={"enabled": False}).status_code
        == 404
    )
    assert client.get("/v2/pipeline/people/not-a-person/profile").status_code == 404
