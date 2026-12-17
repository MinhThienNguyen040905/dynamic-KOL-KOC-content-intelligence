import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from psycopg.types.json import Jsonb

from kol import stream_simulation as sim
from kol.db import connect, migrate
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
    assert sim.status()["sent"] == 1
    with connect() as conn:
        rows = conn.execute("SELECT * FROM v2_outbox").fetchall()
    assert len(rows) == 1
    assert rows[0]["topic"] == "content.v2.raw"
    assert rows[0]["body"]["mode"] == "replay"
    assert rows[0]["body"]["request"] == request
    assert sim.stop(sid)
    assert not sim.send_one()
    assert sim.status()["state"] == "stopped"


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
