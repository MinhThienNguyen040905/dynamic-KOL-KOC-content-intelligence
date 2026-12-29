import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from psycopg.types.json import Jsonb

from kol import stream_simulation as sim
from kol.db import connect, migrate
from kol.drive_import import list_creators
from kol.v2_events import ProcessingPolicy

pytestmark = pytest.mark.skipif(
    os.getenv("AUTOMATION_TEST_ISOLATED") != "1", reason="Needs isolated PostgreSQL schema"
)


@pytest.fixture
def simulation():
    migrate()
    yield
    with connect() as conn:
        conn.execute("TRUNCATE v2_stream_simulations,v2_outbox")


def test_pacing_atomic_cursor_and_stop(simulation):
    from test_creator_profiles import event

    sid = sim.create("drive-source", 2, 30, ProcessingPolicy(stt=False, ocr=False))
    with pytest.raises(ValueError, match="already_active"):
        sim.create("other", 2, 30, ProcessingPolicy())
    request = event(("demo", ["a", "b"])).request.model_dump(mode="json")
    with connect() as conn:
        conn.execute(
            """UPDATE v2_stream_simulations SET state='running',prepared=%s,
            next_send_at=now() WHERE simulation_id=%s""",
            (Jsonb([request, request]), sid),
        )
    with ThreadPoolExecutor(max_workers=3) as pool:
        sent = list(pool.map(lambda _: sim.send_one(), range(3)))
    assert sum(sent) == 1
    current = sim.status()
    assert current["sent"] == 1
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM v2_outbox WHERE topic='content.v2.raw' AND body->>'run_id'=%s",
            (current["run_id"],),
        ).fetchall()
    assert len(rows) == 1
    assert rows[0]["topic"] == "content.v2.raw"
    assert rows[0]["body"]["mode"] == "replay"
    assert rows[0]["body"]["request"] == request
    assert sim.stop(sid)
    assert not sim.send_one()
    assert sim.status()["state"] == "stopped"
    assert sim.status()["policy"]["stt"] is False
    next_id = sim.create("another-source", 2, 30, ProcessingPolicy())
    history = sim.recent_sessions(limit=2)
    assert [row["simulation_id"] for row in history] == [next_id, sid]
    assert history[1]["state"] == "stopped" and history[1]["sent"] == 1


def test_prepare_and_finish_with_mock_drive(simulation, monkeypatch, tmp_path):
    from test_creator_profiles import event

    monkeypatch.setenv("V2_MEDIA_ROOT", str(tmp_path))
    request = event(("demo", ["a", "b"])).request.model_dump_json()

    def importing(reader, source, run_id, output, limit):
        output.mkdir(parents=True)
        (output / "multimodal.jsonl").write_text(request + "\n", encoding="utf8")
        return {"accepted": 1, "quarantined": 0}

    monkeypatch.setattr(sim, "import_run", importing)
    sim.create("drive-source", 10, 30, ProcessingPolicy(stt=False))
    assert sim.prepare_one(reader_factory=lambda: None)
    assert sim.status()["total"] == 1
    assert sim.send_one()
    assert not sim.send_one()
    assert sim.status()["state"] == "sent"


def test_continuous_wait_pause_resume_and_append(simulation, monkeypatch, tmp_path):
    from test_creator_profiles import event

    monkeypatch.setenv("V2_MEDIA_ROOT", str(tmp_path))
    requests = [event(("demo", ["a", "b"]), item=item).request for item in ("first", "second")]
    version = 0

    class Reader:
        root_id = "root"

        def children(self, parent):
            if parent == "root":
                return [
                    {
                        "id": "folder",
                        "name": "drive-source",
                        "mimeType": "application/vnd.google-apps.folder",
                    }
                ]
            return [{"name": "content.jsonl", "sha256Checksum": str(version)}]

    def importing(reader, source, run_id, output, limit, exclude_records):
        selected = [
            r
            for r in requests[: version + 1]
            if (r.content.source, r.content.source_id, r.content.source_revision)
            not in exclude_records
        ]
        output.mkdir(parents=True)
        (output / "multimodal.jsonl").write_text(
            "\n".join(r.model_dump_json() for r in selected), encoding="utf8"
        )
        return {"accepted": len(selected), "source_sha256": str(version)}

    monkeypatch.setattr(sim, "import_run", importing)
    sid = sim.create("drive-source", 1, 30, ProcessingPolicy(stt=False), continuous=True)
    assert sim.prepare_one(Reader)
    assert sim.send_one()
    assert sim.status()["state"] == "waiting"
    assert sim.pause(sid)
    assert not sim.send_one()
    assert not sim.prepare_one(Reader)
    with pytest.raises(ValueError, match="already_active"):
        sim.create("other", 1, 1, ProcessingPolicy())
    assert sim.resume(sid)
    assert sim.prepare_one(Reader)  # Same checksum, no new event.
    assert sim.status()["sent"] == 1
    version = 1
    with connect() as conn:
        conn.execute("UPDATE v2_stream_simulations SET next_scan_at=now()")
    assert sim.prepare_one(Reader)
    assert sim.status()["total"] == 2
    assert sim.send_one()
    assert sim.status()["sent"] == 2
    with connect() as conn:
        assert conn.execute("SELECT count(*) AS n FROM v2_outbox").fetchone()["n"] == 2
    assert sim.stop(sid)
    assert not sim.resume(sid)


def test_creator_filter_keeps_matching_source_across_continuous_scans(
    simulation, monkeypatch, tmp_path
):
    from test_creator_profiles import event

    def record(source, creator, item):
        content = event(("demo", ["a", "b"]), item=item).request.content.model_dump(mode="json")
        return {**content, "source": source, "creator_id": creator, "source_id": item}

    class Reader:
        root_id = "root"
        records = [
            record("youtube", "shared-id", "wrong-platform"),
            record("tiktok", "other", "wrong-creator"),
            record("tiktok", "shared-id", "selected-first"),
            record("tiktok", None, "unknown"),
        ]

        def data(self):
            return ("\n".join(json.dumps(item) for item in self.records) + "\n").encode()

        def children(self, parent):
            if parent == self.root_id:
                return [
                    {
                        "id": "folder",
                        "name": "mixed",
                        "mimeType": "application/vnd.google-apps.folder",
                    }
                ]
            return [
                {
                    "id": "file",
                    "name": "content.jsonl",
                    "sha256Checksum": hashlib.sha256(self.data()).hexdigest(),
                }
            ]

        def download(self, file_id, target, max_bytes):
            assert file_id == "file" and len(self.data()) <= max_bytes
            target.write_bytes(self.data())

    reader = Reader()
    creators = list_creators(reader, "mixed")
    assert {(row["source"], row["creator_id"], row["posts"]) for row in creators} == {
        ("tiktok", "shared-id", 1),
        ("tiktok", "other", 1),
        ("youtube", "shared-id", 1),
    }
    monkeypatch.setenv("V2_MEDIA_ROOT", str(tmp_path))
    sim.create("mixed", 1, 30, ProcessingPolicy(), continuous=True, creator=("tiktok", "shared-id"))
    assert sim.prepare_one(lambda: reader)
    assert sim.status()["creator_id"] == "shared-id"
    assert sim.status()["creator_source"] == "tiktok"
    assert sim.send_one()
    assert sim.status()["state"] == "waiting"
    reader.records += [
        record("tiktok", "other", "unrelated-new"),
        record("tiktok", "shared-id", "selected-second"),
    ]
    with connect() as conn:
        conn.execute("UPDATE v2_stream_simulations SET next_scan_at=now()")
    assert sim.prepare_one(lambda: reader)
    assert sim.send_one()
    assert sim.status()["state"] == "waiting"
    with connect() as conn:
        posts = [
            row["body"]["request"]["content"]
            for row in conn.execute("SELECT body FROM v2_outbox ORDER BY id")
        ]
    assert [(post["source"], post["creator_id"], post["source_id"]) for post in posts] == [
        ("tiktok", "shared-id", "selected-first"),
        ("tiktok", "shared-id", "selected-second"),
    ]
