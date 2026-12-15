import hashlib
import os
import uuid
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone

import pytest
from psycopg.types.json import Jsonb

from kol import media_archive, media_guard
from kol.db import connect, migrate
from kol.media_io import archive_path, local_path, read_media


@pytest.fixture
def video(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    archive = tmp_path / "archive"
    raw.mkdir()
    archive.mkdir()
    source = raw / "run" / "video.mp4"
    source.parent.mkdir()
    source.write_bytes(b"synthetic video bytes")
    old = (datetime.now(timezone.utc) - timedelta(days=10)).timestamp()
    os.utime(source, (old, old))
    row = {"uri": source.as_uri(), "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
    monkeypatch.setenv("V2_MEDIA_ROOT", str(raw))
    monkeypatch.setenv("MEDIA_ARCHIVE_ROOT", str(archive))
    monkeypatch.setenv("MEDIA_ARCHIVE_ENABLED", "1")
    monkeypatch.setenv("MEDIA_RETENTION_DAYS", "7")
    monkeypatch.delenv("MEDIA_PATH_MAP_FILE", raising=False)
    return raw, archive, source, row, datetime.now(timezone.utc) - timedelta(days=7)


def test_resolve_archive_preserves_uri_checksum_and_rejects_bad_bytes(video, monkeypatch):
    raw, archive, source, row, _ = video
    monkeypatch.setattr(media_guard, "media_use", nullcontext)
    target = archive_path(source, raw)
    target.parent.mkdir()
    target.write_bytes(source.read_bytes())
    # Prefer the original while both copies exist.
    assert local_path(row["uri"], raw) == source
    source.unlink()
    assert local_path(row["uri"], raw) == target
    assert read_media(row["uri"], row["sha256"], raw, 100) == b"synthetic video bytes"
    target.write_bytes(b"corrupted")
    with pytest.raises(ValueError, match="checksum"):
        read_media(row["uri"], row["sha256"], raw, 100)
    assert row["uri"] == source.as_uri()


def test_archive_root_overlap_and_traversal_rejected(video, monkeypatch):
    raw, archive, source, _, _ = video
    monkeypatch.setenv("MEDIA_ARCHIVE_ROOT", str(raw / "archive"))
    with pytest.raises(ValueError, match="separate"):
        archive_path(source, raw)
    monkeypatch.setenv("MEDIA_ARCHIVE_ROOT", str(archive))
    with pytest.raises(ValueError):
        archive_path(raw / ".." / "escape.mp4", raw)


db_test = pytest.mark.skipif(os.getenv("RUN_DB_TESTS") != "1", reason="Requires PostgreSQL")


@pytest.fixture
def archive_db():
    assert os.getenv("AUTOMATION_TEST_ISOLATED") == "1"
    migrate()
    with connect() as conn:
        conn.autocommit = True
        yield conn


@db_test
def test_copy_verify_archive_receipt_and_read_again(video, archive_db, monkeypatch):
    raw, _, source, row, cutoff = video
    assert media_archive.move_video(archive_db, row, raw, cutoff)["state"] == "eligible"
    assert source.exists()
    result = media_archive.move_video(archive_db, row, raw, cutoff, dry_run=False, min_free=0)
    assert result == {"state": "archived", "bytes": len(b"synthetic video bytes")}
    assert not source.exists()
    receipt = archive_db.execute(
        "SELECT * FROM v2_media_archives WHERE original_uri=%s", (row["uri"],)
    ).fetchone()
    assert receipt["state"] == "archived" and receipt["sha256"] == row["sha256"]
    assert read_media(row["uri"], row["sha256"], raw, 100) == b"synthetic video bytes"
    # Idempotent retry, including recovery after unlink but before receipt update.
    archive_db.execute(
        "UPDATE v2_media_archives SET state='copied',archived_at=NULL WHERE original_uri=%s",
        (row["uri"],),
    )
    assert (
        media_archive.move_video(archive_db, row, raw, cutoff, dry_run=False)["state"] == "archived"
    )


@db_test
@pytest.mark.parametrize("failure", ["corrupt_archive", "low_space", "copy_failure", "recent"])
def test_archive_failures_keep_original(video, archive_db, monkeypatch, failure):
    raw, _, source, row, cutoff = video
    original = source.read_bytes()
    if failure == "corrupt_archive":
        target = archive_path(source, raw)
        target.parent.mkdir()
        target.write_bytes(b"wrong")
        with pytest.raises(ValueError, match="Archive checksum"):
            media_archive.move_video(archive_db, row, raw, cutoff, dry_run=False)
    elif failure == "low_space":
        assert (
            media_archive.move_video(archive_db, row, raw, cutoff, dry_run=False, min_free=10**18)[
                "state"
            ]
            == "archive_low_space"
        )
    elif failure == "copy_failure":

        def fail(*args, **kwargs):
            raise OSError("simulated full disk")

        monkeypatch.setattr(media_archive.shutil, "copyfileobj", fail)
        with pytest.raises(OSError):
            media_archive.move_video(archive_db, row, raw, cutoff, dry_run=False, min_free=0)
        assert not list(source.parent.parent.parent.rglob("*.part"))
    else:
        os.utime(source, None)
        assert (
            media_archive.move_video(archive_db, row, raw, cutoff, dry_run=False)["state"]
            == "recent_file"
        )
    assert source.read_bytes() == original


@db_test
def test_reader_lock_prevents_mover_and_unlocks_after_exception(video, archive_db):
    with pytest.raises(RuntimeError):
        with media_guard.media_use():
            assert media_archive.run_once(dry_run=False)["state"] == "media_busy"
            raise RuntimeError("reader failed")
    assert media_archive.run_once()["state"] == "checked"


@db_test
def test_eligibility_requires_completed_video_and_latest_activity_old(video, archive_db):
    from test_creator_profiles import event, finish

    raw, _, source, row, cutoff = video
    fixture = ("archive-" + uuid.uuid4().hex, ["archive-run-" + uuid.uuid4().hex])
    e = event(fixture)
    document = e.request.model_dump(mode="json")
    document["content"]["media"] = [
        {
            "media_id": "archive-video",
            "kind": "video",
            "role": "attachment",
            "status": "ready",
            "storage_uri": row["uri"],
            "sha256": row["sha256"],
        }
    ]
    # Keep validator-compliant source request; fixture classifier is not a real model.
    e = e.model_copy(update={"request": e.request.model_validate(document)})
    finish(e)
    assert not any(r["uri"] == row["uri"] for r in media_archive.candidates(archive_db, cutoff))
    archive_db.execute(
        "UPDATE v2_jobs SET updated_at=now()-interval '10 days' WHERE job_id=%s", (e.job_id,)
    )
    assert row in media_archive.candidates(archive_db, cutoff)
    archive_db.execute("UPDATE v2_jobs SET state='failed' WHERE job_id=%s", (e.job_id,))
    assert row not in media_archive.candidates(archive_db, cutoff)
    assert row in media_archive.candidates(archive_db, cutoff, action="delete")
    archive_db.execute("UPDATE v2_jobs SET state='completed' WHERE job_id=%s", (e.job_id,))
    from kol import v2_store
    from kol.v2_events import ProcessingPolicy

    retry = e.model_copy(
        update={"policy": ProcessingPolicy(stt=False, ocr=False, reprocess_key="new")}
    )
    v2_store.submit(retry)
    archive_db.execute(
        "UPDATE v2_jobs SET updated_at=now()-interval '10 days' WHERE job_id=%s", (retry.job_id,)
    )
    # Another queued reference blocks an older completed result of the same file.
    assert row not in media_archive.candidates(archive_db, cutoff)
    assert row not in media_archive.candidates(archive_db, cutoff, action="delete")
    archive_db.execute("UPDATE v2_jobs SET state='failed' WHERE job_id=%s", (retry.job_id,))
    assert row in media_archive.candidates(archive_db, cutoff)
    other = retry.request.model_dump(mode="json")
    other["content"]["media"][0]["sha256"] = "f" * 64
    archive_db.execute(
        "UPDATE v2_jobs SET request=%s WHERE job_id=%s", (Jsonb(other), retry.job_id)
    )
    assert row not in media_archive.candidates(archive_db, cutoff)
    archive_db.execute("DELETE FROM v2_jobs WHERE job_id=%s", (retry.job_id,))
    # Image assets must never become candidates even if old and completed.
    archive_db.execute(
        "UPDATE v2_jobs SET request=jsonb_set(request,'{content,media,0,kind}','\"image\"'),"
        "result=jsonb_set(result,'{request,content,media,0,kind}','\"image\"') WHERE job_id=%s",
        (e.job_id,),
    )
    assert row not in media_archive.candidates(archive_db, cutoff)
    archive_db.execute("DELETE FROM v2_current WHERE run_id=%s", (e.run_id,))
    archive_db.execute("DELETE FROM v2_jobs WHERE job_id=%s", (e.job_id,))
    archive_db.execute("DELETE FROM v2_contents WHERE run_id=%s", (e.run_id,))


@db_test
def test_delete_both_copies_preserves_metadata_thumbnail_and_audit(video, archive_db):
    raw, _, source, row, cutoff = video
    target = archive_path(source, raw)
    target.parent.mkdir()
    target.write_bytes(source.read_bytes())
    os.utime(target, (source.stat().st_mtime, source.stat().st_mtime))
    metadata = source.with_name("content.jsonl")
    thumbnail = source.with_suffix(".jpg")
    metadata.write_bytes(b"source metadata")
    thumbnail.write_bytes(b"thumbnail")
    size = 2 * source.stat().st_size
    assert media_archive.delete_video(archive_db, row, raw, cutoff) == {
        "state": "eligible_delete",
        "bytes": size,
    }
    assert source.exists() and target.exists()
    assert media_archive.delete_video(archive_db, row, raw, cutoff, dry_run=False) == {
        "state": "purged",
        "bytes": size,
    }
    assert not source.exists() and not target.exists()
    assert metadata.read_bytes() == b"source metadata" and thumbnail.read_bytes() == b"thumbnail"
    receipt = archive_db.execute(
        "SELECT * FROM v2_media_deletions WHERE original_uri=%s", (row["uri"],)
    ).fetchone()
    assert receipt["state"] == "purged" and receipt["size_bytes"] == size
    assert media_archive.delete_video(archive_db, row, raw, cutoff, dry_run=False)["bytes"] == 0
    assert not local_path(row["uri"], raw).exists()


@db_test
@pytest.mark.parametrize("failure", ["checksum", "recent", "receipt"])
def test_delete_refuses_unverified_recent_or_unaudited_file(video, archive_db, failure):
    raw, _, source, row, cutoff = video
    original = source.read_bytes()
    if failure == "checksum":
        with pytest.raises(ValueError, match="checksum"):
            media_archive.delete_video(
                archive_db, {**row, "sha256": "f" * 64}, raw, cutoff, dry_run=False
            )
    elif failure == "recent":
        os.utime(source, None)
        assert (
            media_archive.delete_video(archive_db, row, raw, cutoff, dry_run=False)["state"]
            == "recent_file"
        )
    else:

        class BrokenReceipt:
            autocommit = True

            def execute(self, *args):
                raise OSError("simulated audit failure")

        with pytest.raises(OSError):
            media_archive.delete_video(BrokenReceipt(), row, raw, cutoff, dry_run=False)
    assert source.read_bytes() == original


@db_test
def test_delete_recovers_after_unlink_before_final_receipt(video, archive_db):
    raw, _, source, row, cutoff = video
    archive_db.execute(
        "INSERT INTO v2_media_deletions(original_uri,sha256,state,size_bytes) VALUES (%s,%s,'planned',%s)",
        (row["uri"], row["sha256"], source.stat().st_size),
    )
    source.unlink()
    assert (
        media_archive.delete_video(archive_db, row, raw, cutoff, dry_run=False)["state"] == "purged"
    )
