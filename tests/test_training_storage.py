import hashlib
import json
import time
from types import SimpleNamespace

from kol import training_storage as storage
from kol.colab_training import write


def checkpoint(root, name, finished, cleanup):
    training = root / "autolearn" / name / "round-01/training"
    write(
        training / "run.json",
        {"state": "finished" if finished else "running", "cleanup_confirmed": cleanup},
    )
    contents = name.encode()
    path = training / "objects" / hashlib.sha256(contents).hexdigest()
    path.parent.mkdir()
    path.write_bytes(contents)
    return path


def test_storage_only_compresses_finished_verified_checkpoint_objects(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "MIN_CHECKPOINT_OBJECT_BYTES", 1)
    completed = checkpoint(tmp_path, "finished", True, True)
    active = checkpoint(tmp_path, "active", False, False)
    incomplete = checkpoint(tmp_path, "unconfirmed", True, False)
    assert storage.completed_checkpoint_objects(tmp_path) == [completed]
    campaign = tmp_path / "autolearn/current"
    campaign.mkdir()
    free = storage.MIN_CAMPAIGN_FREE_BYTES - 100
    monkeypatch.setattr(storage.shutil, "disk_usage", lambda _: SimpleNamespace(free=free))
    monkeypatch.setattr(storage.shutil, "which", lambda _: "compact.exe")
    monkeypatch.setattr(storage, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(storage, "allocated_bytes", lambda path: path.stat().st_size)

    def compress(path):
        nonlocal free
        assert path == completed
        free += storage.GIB + 100
        return {"status": "compressed", "saved_bytes": storage.GIB + 100}

    monkeypatch.setattr(storage, "compress_object", compress)
    report = storage.reclaim_finished_checkpoints(
        tmp_path, campaign, campaign / "stop.request", time.time() + 30
    )
    assert report["status"] == "space_available"
    assert (
        json.loads(next((campaign / "recovery-audits").glob("*.json")).read_text())["objects"]
        == report["objects"]
    )
    assert completed.exists() and active.exists() and incomplete.exists()


def test_compress_object_checks_content_before_and_after(tmp_path, monkeypatch):
    data = b"checkpoint bytes"
    path = tmp_path / hashlib.sha256(data).hexdigest()
    path.write_bytes(data)
    sizes = iter([len(data), len(data) - 2])
    monkeypatch.setattr(storage, "allocated_bytes", lambda _: next(sizes))
    monkeypatch.setattr(
        storage.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=0)
    )
    assert storage.compress_object(path) == {"status": "compressed", "saved_bytes": 2}
    assert path.read_bytes() == data
