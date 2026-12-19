import json

import pytest

from kol.phobert_colab import atomic_copy, sha256, verify_bundle, write_json


def test_bundle_verifies_file_checksums_and_rejects_tampering(tmp_path):
    data = tmp_path / "dataset.jsonl"
    data.write_text("synthetic fixture")
    write_json(tmp_path / "bundle-manifest.json", {"files": {data.name: sha256(data)}})
    verify_bundle(tmp_path)
    data.write_text("changed")
    with pytest.raises(ValueError, match="checksum"):
        verify_bundle(tmp_path)


def test_bundle_rejects_paths_outside_package(tmp_path):
    write_json(tmp_path / "bundle-manifest.json", {"files": {"../outside.txt": "abc"}})
    with pytest.raises(ValueError, match="path"):
        verify_bundle(tmp_path)


def test_persistent_copy_and_atomic_metadata_replace(tmp_path):
    source = tmp_path / "source.bin"
    source.write_bytes(b"synthetic state")
    target = tmp_path / "drive/resume.bin"
    atomic_copy(source, target)
    assert target.read_bytes() == source.read_bytes()
    assert not target.with_name(target.name + ".uploading").exists()
    pointer = target.parent / "resume.json"
    write_json(pointer, {"epoch": 1})
    write_json(pointer, {"epoch": 2})
    assert json.loads(pointer.read_text())["epoch"] == 2
    assert not pointer.with_name(pointer.name + ".writing").exists()
