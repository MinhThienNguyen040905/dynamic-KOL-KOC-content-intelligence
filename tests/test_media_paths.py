import hashlib
import json

import pytest

from kol.media_io import local_path, read_media


def test_host_uri_mapping_reads_same_bytes_without_rewriting_uri(tmp_path, monkeypatch):
    root = tmp_path / "raw"
    root.mkdir()
    media = root / "video with spaces.mp4"
    media.write_bytes(b"original source bytes")
    mapping = tmp_path / "paths.json"
    mapping.write_text(json.dumps({"file:///D:/project/data/raw": root.as_uri()}))
    monkeypatch.setenv("MEDIA_PATH_MAP_FILE", str(mapping))
    uri = "file:///D:/project/data/raw/video%20with%20spaces.mp4"
    expected = hashlib.sha256(media.read_bytes()).hexdigest()
    assert read_media(uri, expected, root, 100) == media.read_bytes()
    assert uri == "file:///D:/project/data/raw/video%20with%20spaces.mp4"
    with pytest.raises(ValueError, match="checksum"):
        read_media(uri, "0" * 64, root, 100)


@pytest.mark.parametrize("suffix", ["/../outside.mp4", "/%2e%2e/outside.mp4", "-other/a.mp4"])
def test_mapping_cannot_escape_root_or_match_adjacent_prefix(tmp_path, monkeypatch, suffix):
    root = tmp_path / "raw"
    root.mkdir()
    mapping = tmp_path / "paths.json"
    mapping.write_text(json.dumps({"file:///D:/raw": root.as_uri()}))
    monkeypatch.setenv("MEDIA_PATH_MAP_FILE", str(mapping))
    with pytest.raises(ValueError, match="outside"):
        local_path("file:///D:/raw" + suffix, root)


def test_mapping_cannot_enable_remote_access(tmp_path, monkeypatch):
    mapping = tmp_path / "paths.json"
    mapping.write_text(json.dumps({"file:///D:/raw": "https://example.invalid/raw"}))
    monkeypatch.setenv("MEDIA_PATH_MAP_FILE", str(mapping))
    with pytest.raises(ValueError, match="local file URI"):
        local_path("file:///D:/raw/a.mp4", tmp_path)
