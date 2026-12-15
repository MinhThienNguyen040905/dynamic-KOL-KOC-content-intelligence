import json
import os
import sys
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from kol import collector_agent, streaming_profiles, streaming_status, v2_store
from kol.api import app
from kol.db import connect, migrate
from kol.streaming_replay import replay
from kol.v2_events import ContentEnvelope


def test_independent_outbox_replaces_failed_publisher(monkeypatch):
    from kol import outbox_worker

    instances = []
    seen = []

    def create():
        publisher = object()
        instances.append(publisher)
        return publisher

    def flush(publisher):
        seen.append(publisher)
        if len(seen) == 1:
            raise RuntimeError("Simulated delivery failure")
        return 1

    class Finished(Exception):
        pass

    def sleep(seconds):
        if len(seen) == 2:
            raise Finished()

    monkeypatch.setattr(outbox_worker, "Publisher", create)
    monkeypatch.setattr(outbox_worker, "flush_outbox", flush)
    monkeypatch.setattr(outbox_worker.time, "sleep", sleep)
    with pytest.raises(Finished):
        outbox_worker.main()
    assert len(instances) == 2 and seen == instances


def test_paced_replay_validates_before_sending_preserves_source_and_flushes_per_item(tmp_path):
    from test_creator_profiles import event

    events = [event(("replay-fixture", ["run-a", "run-b"]), item=str(i)) for i in range(3)]
    path = tmp_path / "requests.jsonl"
    path.write_text("\n".join(e.request.model_dump_json() for e in events), encoding="utf-8")
    calls = []

    class Publisher:
        def send(self, topic, key, body):
            calls.append(("send", body))

        def flush(self):
            calls.append(("flush",))

    report = replay(
        path,
        "paced-replay",
        interval=2,
        publisher=Publisher(),
        sleep=lambda n: calls.append(("sleep", n)),
    )
    assert [c[0] for c in calls] == [
        "send",
        "flush",
        "sleep",
        "send",
        "flush",
        "sleep",
        "send",
        "flush",
    ]
    assert report["published"] == 3
    for sent, e in zip([c[1] for c in calls if c[0] == "send"], events):
        assert sent["mode"] == "replay" and sent["request"] == e.request.model_dump(mode="json")
        assert not sent["policy"]["stt"] and not sent["policy"]["ocr"]
    assert replay(path, "paced-replay", dry_run=True)["published"] == 0
    path.write_text(path.read_text(encoding="utf-8") + '\n{"invalid":true}', encoding="utf-8")
    calls.clear()
    with pytest.raises(ValueError):
        replay(path, "paced-replay", publisher=Publisher())
    assert calls == []


def test_checkpoint_pump_coalesces_generations_and_respects_owned_pause(tmp_path, monkeypatch):
    task = {"claim_token": "owned", "task_id": "test"}
    folder = tmp_path / "run"
    folder.mkdir()
    pump = collector_agent.CheckpointPump(task, folder)
    paused = {"paused": True}
    monkeypatch.setattr(collector_agent, "pressure", lambda root: paused)
    assert pump.backpressure()
    assert json.loads((folder / "control.json").read_text())["action"] == "pause"
    paused["paused"] = False
    pump.backpressure()
    assert not (folder / "control.json").exists()
    (folder / "control.json").write_text('{"action":"cancel"}')
    paused["paused"] = True
    pump.backpressure()
    assert json.loads((folder / "control.json").read_text())["action"] == "cancel"


def test_pressure_checks_queue_and_free_space_without_deleting_data(tmp_path, monkeypatch):
    monkeypatch.setenv("COLLECTOR_MAX_PENDING", "2")
    monkeypatch.setenv("COLLECTOR_MIN_FREE_MB", "1")
    monkeypatch.setattr(streaming_status, "backlog", lambda: {"pending": 2})
    monkeypatch.setattr(
        streaming_status.shutil, "disk_usage", lambda root: SimpleNamespace(free=999)
    )
    assert streaming_status.pressure(tmp_path)["reasons"] == ["backlog_limit", "disk_space_low"]


db_test = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1" or os.getenv("AUTOMATION_TEST_ISOLATED") != "1",
    reason="Requires isolated PostgreSQL",
)


@pytest.fixture
def isolated_stream():
    migrate()
    with connect() as conn:
        assert (
            conn.execute("SELECT current_schema() AS s")
            .fetchone()["s"]
            .startswith("creator_checks_")
        )
        conn.execute(
            "TRUNCATE v2_profile_buckets,v2_profile_contributions,v2_raw_receipts,v2_collection_items,v2_collection_tasks,v2_watches,v2_current,v2_jobs,v2_contents,v2_outbox CASCADE"
        )
    yield
    with connect() as conn:
        conn.execute(
            "TRUNCATE v2_profile_buckets,v2_profile_contributions,v2_raw_receipts,v2_collection_items,v2_collection_tasks,v2_watches,v2_current,v2_jobs,v2_contents,v2_outbox CASCADE"
        )


@db_test
def test_incremental_handoff_pending_to_ready_resume_and_raw_receipts(isolated_stream, tmp_path):
    from test_automation import watch
    from test_creator_profiles import event

    from kol import automation

    watch()
    automation.schedule()
    task = automation.claim()
    record = event(
        ("incremental-fixture", ["run-a", "run-b"]), source="tiktok"
    ).request.content.model_dump(mode="json")
    record["media"] = [
        {
            "media_id": "image",
            "kind": "image",
            "role": "attachment",
            "position": 0,
            "status": "pending",
        }
    ]
    raw = tmp_path / "content.jsonl"
    raw.write_text(json.dumps(record) + "\n", encoding="utf-8")
    assert collector_agent.publish_records(task, raw, final=False)["accepted"] == 0
    record["media"][0].update(status="unavailable", reason="no_image")
    raw.write_text(json.dumps(record) + "\n", encoding="utf-8")
    assert collector_agent.publish_records(task, raw, final=False)["accepted"] == 1
    assert streaming_status.backlog()["pending"] == 1
    with connect() as conn:
        row = conn.execute("SELECT * FROM v2_outbox WHERE topic='content.v2.raw'").fetchone()
        conn.execute("UPDATE v2_outbox SET delivered=true")
    assert streaming_status.backlog()["pending"] == 1  # Kafka delivery is not Spark receipt.
    envelope = ContentEnvelope.model_validate(row["body"])
    v2_store.submit(envelope, "kafka")
    collector_agent.publish_records(task, raw, final=False)
    assert streaming_status.backlog()["pending"] == 1  # no raw+job double count
    with connect() as conn:
        assert conn.execute("SELECT count(*) AS n FROM v2_collection_items").fetchone()["n"] == 1
        assert conn.execute("SELECT accepted_at FROM v2_collection_items").fetchone()["accepted_at"]


@db_test
def test_projection_replaces_revision_across_runs_and_keeps_model_partitions(isolated_stream):
    from test_creator_profiles import event, finish

    account = ("projection-fixture", ["run-a", "run-b"])
    first = event(account)
    body = finish(first)

    def rows():
        return streaming_profiles.buckets(creator_id=account[0])

    assert {r["label"]: r["contents"] for r in rows() if r["kind"] == "node"}["beauty"] == 1
    v2_store.complete(first.job_id, body)
    assert {r["label"]: r["contents"] for r in rows() if r["kind"] == "node"}["beauty"] == 1
    next_event = event(account, run=1, revision="r2", observed="2026-12-02T00:00:00Z")
    v2_store.submit(next_event)
    assert rows() == []  # revision pending retracts the old contribution
    v2_store.complete(first.job_id, body)
    assert rows() == []
    finish(next_event, model="mock-b")
    assert {r["model_version"] for r in rows()} == {"mock-b"}
    older = event(account, item="two")
    finish(older, model="mock-a")
    assert {r["model_version"] for r in rows()} == {"mock-a", "mock-b"}
    stale = event(account, revision="r0", observed="2026-11-01T00:00:00Z")
    assert v2_store.submit(stale)["state"] == "stale_input"
    assert sum(r["contents"] for r in rows() if r["kind"] == "node" and r["label"] == "beauty") == 2
    # Reattribution moves current contribution, preserving the other creator's article.
    corrected = event(
        account, run=1, revision="r3", creator="new-owner", observed="2026-12-03T00:00:00Z"
    )
    finish(corrected)
    assert sum(r["contents"] for r in rows() if r["kind"] == "status") == 1
    assert len(streaming_profiles.buckets(creator_id="new-owner")) == 4


@db_test
def test_metrics_real_timing_and_claim_recovery_are_separate_from_classification(isolated_stream):
    from test_creator_profiles import event, finish

    e = event(("metrics-fixture", ["run-a", "run-b"]))
    v2_store.submit(e)
    v2_store.claim(e.job_id)
    with connect() as conn:
        conn.execute("UPDATE v2_jobs SET lease_until=now()-interval '1 second'")
    assert v2_store.claim(e.job_id)["attempts"] == 2
    finish(e)
    response = TestClient(app).get("/v2/pipeline/streaming/metrics?run_id=run-a")
    assert response.status_code == 200
    m = response.json()
    assert m["timings"][0]["completed_samples"] == 1
    assert m["timings"][0]["latency_p95_seconds"] >= 0
    assert m["global_backlog"]["pending"] == 0
    assert (
        TestClient(app)
        .get("/v2/pipeline/streaming/profile?since=2026-12-02&until=2026-12-01")
        .status_code
        == 422
    )


@db_test
def test_migration_backfills_current_sources_without_inventing_old_timings(isolated_stream):
    from psycopg.types.json import Jsonb
    from test_creator_profiles import event
    from test_v2_database import result

    events = [
        event(("backfill-fixture", ["old", "new"])),
        event(
            ("backfill-fixture", ["old", "new"]),
            run=1,
            revision="r2",
            observed="2026-12-02T00:00:00Z",
        ),
        event(("backfill-fixture", ["old", "new"]), item="two"),
    ]
    with connect() as conn:
        conn.execute("DROP TABLE v2_profile_buckets,v2_profile_contributions,v2_raw_receipts")
        conn.execute("DROP INDEX v2_raw_outbox")
        conn.execute(
            "ALTER TABLE v2_jobs DROP COLUMN ingested_at,DROP COLUMN started_at,DROP COLUMN finished_at,DROP COLUMN stream_mode"
        )
        conn.execute("ALTER TABLE v2_collection_items DROP COLUMN accepted_at")
        conn.execute("DELETE FROM schema_migrations WHERE version='006'")
        for i, e in enumerate(events):
            c = e.request.content
            conn.execute(
                """INSERT INTO v2_contents(run_id,content_key,creator_id,source,published_at,
              observed_at,source_revision,request,desired_job_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (
                    e.run_id,
                    c.content_key,
                    c.creator_id,
                    c.source,
                    c.published_at,
                    c.observed_at,
                    c.source_revision,
                    Jsonb(e.request.model_dump(mode="json")),
                    e.job_id,
                ),
            )
            conn.execute(
                """INSERT INTO v2_jobs(job_id,run_id,content_key,request,policy,state,result)
              VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                (
                    e.job_id,
                    e.run_id,
                    c.content_key,
                    Jsonb(e.request.model_dump(mode="json")),
                    Jsonb(e.policy.model_dump()),
                    "queued" if i == 1 else "completed",
                    None if i == 1 else Jsonb(result(e)),
                ),
            )
    migrate()
    migrate()  # tracking prevents a second backfill
    rows = streaming_profiles.buckets(creator_id="backfill-fixture")
    assert len(rows) == 4 and all(r["contents"] == 1 for r in rows)
    with connect() as conn:
        assert (
            conn.execute(
                "SELECT count(*) AS n FROM v2_jobs WHERE ingested_at IS NOT NULL"
            ).fetchone()["n"]
            == 0
        )


@db_test
@pytest.mark.skipif(
    sys.platform == "win32", reason="Real collector subprocess uses Linux process groups"
)
def test_crawl_publishes_and_analyzes_before_subprocess_exit(
    isolated_stream, tmp_path, monkeypatch
):
    """Actual Linux child writes two atomic checkpoints; deterministic AI runs while it lives."""
    from test_automation import watch
    from test_creator_profiles import event, finish

    from kol import automation

    watch()
    automation.schedule()
    task = automation.claim()
    e = event(("overlap-fixture", ["run-a", "run-b"]), source="tiktok")
    folder = tmp_path / ("auto-" + task["task_id"])
    script = tmp_path / "fake_crawler.py"
    script.write_text("""import json,sys,time
from pathlib import Path
folder=Path(sys.argv[1]);folder.mkdir()
record=json.loads(sys.argv[2])
def save(rows):
 p=folder/'content.jsonl.tmp';p.write_text('\\n'.join(json.dumps(r) for r in rows)+'\\n');p.replace(folder/'content.jsonl')
save([record]);time.sleep(4)
other=dict(record,source_id=record['source_id']+'two');save([record,other]);time.sleep(3)
""")
    monkeypatch.setenv("COLLECTOR_MIN_FREE_MB", "0")
    original = collector_agent.CheckpointPump.poll
    analyzed = []

    def poll(pump):
        original(pump)
        with connect() as conn:
            rows = conn.execute(
                "SELECT body FROM v2_outbox WHERE topic='content.v2.raw'"
            ).fetchall()
        for row in rows:
            env = ContentEnvelope.model_validate(row["body"])
            if env.job_id not in analyzed:
                finish(env)
                analyzed.append(env.job_id)
                # The parent has not returned; fake crawler is still sleeping/downloading.
                assert not (tmp_path / "parent_returned").exists()

    monkeypatch.setattr(collector_agent.CheckpointPump, "poll", poll)
    argv = [
        sys.executable,
        str(script),
        str(folder),
        json.dumps(e.request.content.model_dump(mode="json")),
        "se363_crawler",
        "crawl",
        "--output-root",
        str(tmp_path),
    ]
    assert collector_agent.run_command(argv, task, tmp_path / "crawl.log", 30) == 0
    (tmp_path / "parent_returned").touch()
    assert len(analyzed) == 2
    assert (
        sum(
            r["contents"]
            for r in streaming_profiles.buckets(creator_id="overlap-fixture")
            if r["kind"] == "status"
        )
        == 2
    )
