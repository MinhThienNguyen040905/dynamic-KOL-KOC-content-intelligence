import hashlib
import io

import pytest
from fastapi.testclient import TestClient

from kol import v2_store
from kol.api import app
from kol.post_preview import representative_image, thumbnail_url

JOB = "a" * 64


@pytest.fixture
def image_job(tmp_path, monkeypatch):
    image = pytest.importorskip("PIL.Image")
    root = tmp_path / "raw"
    root.mkdir()
    file = root / "cover.jpg"
    image.new("RGB", (200, 300), "purple").save(file, format="JPEG")
    asset = {
        "kind": "image",
        "role": "thumbnail",
        "parent_media_id": "video",
        "status": "ready",
        "storage_uri": file.as_uri(),
        "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
        "position": 0,
    }
    body = {"content": {"media": [asset]}}
    job = {"request": body, "result": {"request": body}}
    monkeypatch.setenv("V2_MEDIA_ROOT", str(root))
    monkeypatch.delenv("MEDIA_ARCHIVE_ROOT", raising=False)
    monkeypatch.delenv("MEDIA_PATH_MAP_FILE", raising=False)
    monkeypatch.setattr(v2_store, "job_status", lambda key: job if key == JOB else None)
    return file, asset, body


def test_thumbnail_prefers_video_cover_and_returns_local_endpoint(image_job):
    file, cover, body = image_job
    attachment = {**cover, "role": "attachment", "media_id": "photo"}
    body["content"]["media"].insert(0, attachment)
    assert representative_image(body["content"]) is cover
    url = thumbnail_url(body["content"], JOB)
    assert url == f"/v2/pipeline/jobs/{JOB}/thumbnail?sha256={cover['sha256']}"
    assert str(file) not in url and "file:" not in url
    response = TestClient(app).get(url)
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "max-age=300" in response.headers["cache-control"]
    image = pytest.importorskip("PIL.Image")
    with image.open(io.BytesIO(response.content)) as decoded:
        assert decoded.format == "JPEG" and decoded.size == (200, 300)


def test_image_post_uses_first_attachment_by_position(image_job):
    _, asset, _ = image_job
    later = {**asset, "role": "attachment", "position": 1}
    first = {**asset, "role": "attachment", "position": 0}
    assert representative_image({"media": [later, first]}) is first


@pytest.mark.parametrize(
    "change",
    [
        {"status": "pending"},
        {"kind": "video"},
        {"sha256": None},
        {"storage_uri": "https://cdn.example/image.jpg"},
        {"storage_uri": "drive://private-file"},
    ],
)
def test_no_remote_fetch_or_preview_for_nonready_assets(image_job, change):
    _, asset, body = image_job
    asset.update(change)
    assert thumbnail_url(body["content"], JOB) is None
    assert TestClient(app).get(f"/v2/pipeline/jobs/{JOB}/thumbnail").status_code == 404


def test_pending_drive_preview_uses_local_cache_without_changing_request(image_job):
    file, asset, body = image_job
    drive_uri = "drive://private-file"
    asset.update(status="pending", storage_uri=drive_uri)
    job = v2_store.job_status(JOB)
    job["result"] = None
    cache = file.parent / "drive"
    cache.mkdir()
    cached_file = cache / f"{asset['sha256']}.jpg"
    file.rename(cached_file)

    url = thumbnail_url(body["content"], JOB)
    assert url == f"/v2/pipeline/jobs/{JOB}/thumbnail?sha256={asset['sha256']}"
    client = TestClient(app)
    response = client.get(url)
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert asset["status"] == "pending" and asset["storage_uri"] == drive_uri

    job["result"] = {"request": {"content": {"media": []}}}
    assert client.get(url).status_code == 200
    cached_file.write_bytes(b"changed bytes")
    assert client.get(url).status_code == 404


@pytest.mark.parametrize("failure", ["checksum", "missing", "outside", "svg", "stale_hash"])
def test_endpoint_refuses_missing_changed_outside_or_nonimage_bytes(image_job, failure, tmp_path):
    file, asset, body = image_job
    url = thumbnail_url(body["content"], JOB)
    if failure == "checksum":
        file.write_bytes(b"changed bytes")
    elif failure == "missing":
        file.unlink()
    elif failure == "outside":
        outside = tmp_path / "outside.jpg"
        outside.write_bytes(file.read_bytes())
        asset["storage_uri"] = outside.as_uri()
    elif failure == "svg":
        file.write_bytes(b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>')
        asset["sha256"] = hashlib.sha256(file.read_bytes()).hexdigest()
        url = thumbnail_url(body["content"], JOB)
    else:
        url = f"/v2/pipeline/jobs/{JOB}/thumbnail?sha256={'f' * 64}"
    response = TestClient(app).get(url)
    assert response.status_code == 404
    assert response.json() == {"detail": "Post image unavailable"}


def test_missing_job_returns_404(image_job):
    assert TestClient(app).get(f"/v2/pipeline/jobs/{'b' * 64}/thumbnail").status_code == 404
