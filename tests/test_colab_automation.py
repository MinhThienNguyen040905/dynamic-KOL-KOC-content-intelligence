import hashlib
import json
import zipfile
from types import SimpleNamespace

import pytest

from kol.colab_training import (
    Colab,
    digest,
    inspect_bundle,
    inventory_code,
    restore_inventory,
    run_lock,
    safe_relative,
    sync,
    write,
)


@pytest.mark.parametrize("name", ["../token", "C:/token", "/etc/passwd", "a\\b", ""])
def test_artifact_path_rejects_escape(name):
    with pytest.raises(ValueError):
        safe_relative(name)


def test_training_bundle_requires_exact_members_and_hashes(tmp_path):
    archive = tmp_path / "bundle.zip"
    content = json.dumps(
        {"dataset_digest": "dataset", "labels": ["a"], "taxonomy_checksum": "tree"}
    ).encode()
    manifest = {
        "bundle_digest": "bundle",
        "files": {"dataset/manifest.json": hashlib.sha256(content).hexdigest()},
    }
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("dataset/manifest.json", content)
        z.writestr("bundle-manifest.json", json.dumps(manifest))
    assert inspect_bundle(archive, digest(archive))["dataset_digest"] == "dataset"
    with zipfile.ZipFile(archive, "a") as z:
        z.writestr(".env", "must not ship")
    with pytest.raises(ValueError, match="Unexpected"):
        inspect_bundle(archive, digest(archive))


def test_sync_commits_pointer_after_artifact_and_retains_objects(tmp_path):
    checksum = hashlib.sha256(b"checkpoint").hexdigest()
    pointer = json.dumps({"sha256": checksum}).encode()
    pointer_sha = hashlib.sha256(pointer).hexdigest()
    files = [
        {"name": "resume.json", "size": len(pointer), "sha256": pointer_sha},
        {"name": "resume-0.pt", "size": 10, "sha256": checksum},
    ]
    calls = []

    def download(remote, target, expected, size):
        calls.append(remote)
        target.write_bytes(pointer if expected == pointer_sha else b"checkpoint")

    fake = SimpleNamespace(
        execute=lambda code: {"files": files, "job": {"phase": "training"}}, download=download
    )
    assert sync(fake, "/content/kol-auto-test", tmp_path)["phase"] == "training"
    assert calls[0].endswith("resume-0.pt")
    assert json.loads((tmp_path / "artifacts/resume.json").read_text())["sha256"] == checksum
    assert (tmp_path / "objects" / checksum).read_bytes() == b"checkpoint"


def test_remote_snapshot_survives_concurrent_atomic_checkpoint_replacement(tmp_path, capsys):
    remote = tmp_path / "remote"
    source = remote / "persist/resume-0.pt"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"complete-epoch-one")
    exec(inventory_code(str(remote)), {})
    listing = json.loads(capsys.readouterr().out)
    frozen = __import__("pathlib").Path(listing["snapshot"]) / "resume-0.pt"
    replacement = source.with_suffix(".uploading")
    replacement.write_bytes(b"complete-epoch-three")
    replacement.replace(source)
    assert frozen.read_bytes() == b"complete-epoch-one"
    assert source.read_bytes() == b"complete-epoch-three"
    assert listing["files"][0]["sha256"] == digest(frozen)


def test_sync_downloads_from_owned_immutable_snapshot(tmp_path):
    checksum = hashlib.sha256(b"epoch-one").hexdigest()
    remote = "/content/kol-auto-test"
    frozen = remote + "/snapshots/" + "a" * 32
    calls = []

    def download(path, target, expected, size):
        calls.append(path)
        target.write_bytes(b"epoch-one")

    client = SimpleNamespace(
        execute=lambda code: {
            "job": {"phase": "training"},
            "snapshot": frozen,
            "files": [{"name": "resume-0.pt", "sha256": checksum, "size": 9}],
        },
        download=download,
    )
    sync(client, remote, tmp_path)
    assert calls == [frozen.lstrip("/") + "/resume-0.pt"]


def test_atomic_status_write_retries_transient_windows_reader_lock(tmp_path, monkeypatch):
    from pathlib import Path

    original = Path.replace
    calls = []

    def busy_then_replace(self, target):
        calls.append(target)
        if len(calls) == 1:
            raise PermissionError("synthetic temporary reader lock")
        return original(self, target)

    monkeypatch.setattr(Path, "replace", busy_then_replace)
    monkeypatch.setattr("kol.colab_training.time.sleep", lambda _: None)
    path = tmp_path / "state.json"
    write(path, {"state": "running"})
    assert json.loads(path.read_text()) == {"state": "running"} and len(calls) == 2


def test_restore_uses_committed_pointer_and_keeps_redundant_slot_local(tmp_path):
    objects = tmp_path / "objects"
    objects.mkdir()
    pointer = json.dumps({"file": "resume-0.pt", "sha256": "a" * 64, "epoch": 2}).encode()
    pointer_sha = hashlib.sha256(pointer).hexdigest()
    (objects / pointer_sha).write_bytes(pointer)
    files = [
        {"name": "resume-0.pt", "sha256": "a" * 64, "size": 100},
        {"name": "resume-1.pt", "sha256": "b" * 64, "size": 100},
        {"name": "resume.json", "sha256": pointer_sha, "size": len(pointer)},
        {"name": "best-epoch-00/encoder.safetensors", "sha256": "c" * 64, "size": 30},
    ]
    write(tmp_path / "inventory.json", files)
    selected = restore_inventory(tmp_path)
    assert {r["name"] for r in selected} == {
        "resume-0.pt",
        "resume.json",
        "best-epoch-00/encoder.safetensors",
    }
    assert json.loads((tmp_path / "inventory.json").read_text()) == files
    (objects / pointer_sha).write_bytes(b"tampered")
    with pytest.raises(ValueError, match="pointer checksum"):
        restore_inventory(tmp_path)


def test_download_checksum_failure_preserves_previous_artifact(tmp_path, monkeypatch):
    monkeypatch.setattr("kol.colab_training.time.sleep", lambda seconds: None)
    target = tmp_path / "weights.bin"
    target.write_bytes(b"old")

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *unused):
            pass

        def iter_content(self, size):
            yield b"bad"

    fake = SimpleNamespace(transfer=lambda *args, **kwargs: Response())
    with pytest.raises(ValueError, match="checksum"):
        Colab.download(fake, "content/kol-auto-test/weights", target, "0" * 64, 3)
    assert target.read_bytes() == b"old"


def test_interrupted_download_resumes_at_verified_range(tmp_path, monkeypatch):
    from requests.exceptions import ConnectionError

    monkeypatch.setattr("kol.colab_training.time.sleep", lambda seconds: None)
    calls = []

    class Response:
        def __init__(self, resumed):
            self.status_code = 206 if resumed else 200
            self.headers = {"Content-Range": "bytes 3-5/6"} if resumed else {}
            self.resumed = resumed

        def __enter__(self):
            return self

        def __exit__(self, *unused):
            pass

        def iter_content(self, chunk):
            if self.resumed:
                yield b"def"
            else:
                yield b"abc"
                raise ConnectionError("synthetic disconnect")

    def transfer(method, remote, **kwargs):
        calls.append(kwargs["headers"])
        return Response(len(calls) == 2)

    fake = SimpleNamespace(transfer=transfer)
    target = tmp_path / "result"
    Colab.download(
        fake, "content/kol-auto-test/result", target, hashlib.sha256(b"abcdef").hexdigest(), 6
    )
    assert target.read_bytes() == b"abcdef"
    assert calls == [{}, {"Range": "bytes=3-"}]


def test_upload_resumes_only_checksum_matching_independent_chunks(tmp_path, monkeypatch):
    monkeypatch.setattr("kol.colab_training.CHUNK", 3)
    source = tmp_path / "source"
    source.write_bytes(b"abcdef")
    remote = "content/kol-auto-test/bundle.zip"
    execution_calls = []
    transfers = []

    def execute(code):
        execution_calls.append(code)
        return {"parts": {"/" + remote + ".part-00000": hashlib.sha256(b"abc").hexdigest()}}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *unused):
            pass

    def transfer(method, path, **kwargs):
        transfers.append(path)
        return Response()

    fake = SimpleNamespace(execute=execute, transfer=transfer)
    Colab.upload(fake, source, remote)
    assert transfers == [remote + ".part-00001"]
    assert len(execution_calls) == 2


def test_sync_failure_does_not_commit_new_resume_pointer(tmp_path):
    old = [{"name": "resume-0.pt", "sha256": "a" * 64, "size": 3}]
    (tmp_path / "inventory.json").write_text(json.dumps(old))
    objects = tmp_path / "objects"
    objects.mkdir()
    (objects / ("a" * 64)).write_bytes(b"old")
    files = [{"name": "resume-0.pt", "sha256": "b" * 64, "size": 3}]

    def fail(*unused):
        raise ValueError("checksum mismatch")

    fake = SimpleNamespace(execute=lambda code: {"job": {}, "files": files}, download=fail)
    with pytest.raises(ValueError):
        sync(fake, "/content/kol-auto-test", tmp_path)
    assert json.loads((tmp_path / "inventory.json").read_text()) == old
    assert (objects / ("a" * 64)).read_bytes() == b"old"


def test_only_one_controller_can_hold_a_run_and_lock_is_released(tmp_path):
    with run_lock(tmp_path):
        with pytest.raises(OSError):
            with run_lock(tmp_path):
                pytest.fail("second controller acquired active run")
    with run_lock(tmp_path):
        pass
