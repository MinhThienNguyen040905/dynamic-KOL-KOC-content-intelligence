import copy
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from email.parser import BytesParser
from email.policy import default
from threading import Event

import httpx
import pytest
from fastapi.testclient import TestClient

from kol.multimodal import PreparationRequest, prepare
from kol.ollama_service import OllamaSettings, create_app
from kol.stt import STTSettings


@pytest.fixture
def setup(tmp_path):
    root = tmp_path / "media"
    root.mkdir()
    video = root / "video %20.mp4"
    # Synthetic payload tests upload integrity, not video decoding or STT accuracy.
    video.write_bytes(b"synthetic-video-bytes")
    request = {
        "content": {
            "source": "synthetic",
            "source_id": "post-stt",
            "creator_id": "fixture",
            "source_revision": "r1",
            "content_type": "post",
            "data_origin": "synthetic",
            "published_at": "2026-12-10T00:00:00Z",
            "observed_at": "2026-12-10T01:00:00Z",
            "text": "Hướng dẫn chăm sóc da",
            "media": [
                {
                    "media_id": "clip-1",
                    "kind": "video",
                    "status": "ready",
                    "storage_uri": video.as_uri(),
                    "sha256": hashlib.sha256(video.read_bytes()).hexdigest(),
                }
            ],
        },
        "extractions": [],
    }
    settings = STTSettings(
        api_key="test-key-never-store", media_root=root, cache_dir=tmp_path / "cache"
    )
    return settings, request, video


def client_for(settings, handler):
    def no_ollama(request):
        pytest.fail("Transcription must not invoke the classifier")

    return TestClient(
        create_app(
            OllamaSettings(),
            httpx.MockTransport(no_ollama),
            stt_settings=settings,
            stt_transport=httpx.MockTransport(handler),
        )
    )


def test_transcribe_uploads_verified_video_and_merges_transcript_with_cache(setup):
    settings, request, video = setup
    calls = []

    def provider(req):
        calls.append(req)
        assert str(req.url) == "https://api.groq.com/openai/v1/audio/transcriptions"
        assert req.headers["authorization"] == "Bearer test-key-never-store"
        mime = BytesParser(policy=default).parsebytes(
            f"Content-Type: {req.headers['content-type']}\r\n\r\n".encode() + req.content
        )
        parts = {p.get_param("name", header="content-disposition"): p for p in mime.iter_parts()}
        assert parts["file"].get_payload(decode=True) == video.read_bytes()
        assert parts["file"].get_filename() == "media.mp4"
        assert parts["model"].get_payload(decode=True) == b"whisper-large-v3-turbo"
        assert parts["language"].get_payload(decode=True) == b"vi"
        return httpx.Response(200, json={"text": "Rửa mặt và dưỡng ẩm.", "unused": "ignored"})

    client = client_for(settings, provider)
    original = copy.deepcopy(request)
    before = prepare(PreparationRequest.model_validate(request))
    response = client.post("/v2/transcribe", json={"request": request, "media_id": "clip-1"})
    assert response.status_code == 200, response.text
    result = response.json()
    updated = PreparationRequest.model_validate(result["request"])
    after = prepare(updated)
    assert request == original  # No raw or source metadata mutation.
    assert updated.content == PreparationRequest.model_validate(request).content
    assert result["extraction"]["input_sha256"] == request["content"]["media"][0]["sha256"]
    assert result["provenance"]["upload_sha256"] == result["provenance"]["source_sha256"]
    assert result["provenance"]["source_revision"] == "r1"
    assert result["extraction"]["model_version"] == "whisper-large-v3-turbo/stt-direct-video-v1"
    assert after.input_version != before.input_version
    assert "transcript" in after.available_modalities
    assert after.content_key == before.content_key
    assert result["database_persisted"] is False
    retry = client.post("/v2/transcribe", json={"request": request, "media_id": "clip-1"}).json()
    assert retry["cached"] is True and len(calls) == 1
    assert retry["input_version"] == result["input_version"]
    assert "test-key-never-store" not in json.dumps(retry)
    assert "test-key-never-store" not in repr(settings)
    for file in settings.cache_dir.glob("*.json"):
        assert "test-key-never-store" not in file.read_text(encoding="utf-8")
    assert not list(settings.cache_dir.glob("*.lock"))
    capabilities = client.get("/v2/capabilities").json()
    assert capabilities["stt"]["configured"] is True
    assert "speech_to_text_api" in capabilities["implemented"]


def test_dry_run_and_missing_key_never_call_provider(setup):
    settings, request, _ = setup

    def unexpected(req):
        pytest.fail("No provider call expected")

    client = client_for(replace(settings, api_key=""), unexpected)
    body = {"request": request, "media_id": "clip-1", "dry_run": True}
    response = client.post("/v2/transcribe", json=body)
    assert response.status_code == 200 and response.json()["extraction"] is None
    assert response.json()["request"] == PreparationRequest.model_validate(request).model_dump(
        mode="json"
    )
    assert not settings.cache_dir.exists()
    body["dry_run"] = False
    assert client.post("/v2/transcribe", json=body).status_code == 503
    assert not list(settings.cache_dir.glob("*.lock"))


@pytest.mark.parametrize(
    "problem,expected",
    [
        ("pending", 409),
        ("hash", 409),
        ("missing", 404),
        ("outside", 403),
        ("remote", 422),
        ("image", 422),
        ("unknown", 422),
        ("format", 422),
        ("large", 413),
        ("empty", 422),
    ],
)
def test_preflight_rejects_invalid_media_before_network(setup, problem, expected):
    settings, request, video = setup
    media = request["content"]["media"][0]
    media_id = "clip-1"
    if problem == "pending":
        media["status"] = "pending"
    elif problem == "hash":
        media["sha256"] = "0" * 64
    elif problem == "missing":
        video.unlink()
    elif problem == "outside":
        settings = replace(settings, media_root=settings.media_root / "other")
    elif problem == "remote":
        media["storage_uri"] = "https://example.invalid/private-video.mp4"
    elif problem == "image":
        media["kind"] = "image"
    elif problem == "unknown":
        media_id = "other"
    elif problem == "format":
        media["storage_uri"] = (settings.media_root / "video.exe").as_uri()
    elif problem == "large":
        settings = replace(settings, max_upload_bytes=1)
    elif problem == "empty":
        video.write_bytes(b"")

    def unexpected(req):
        pytest.fail("Rejected input must not consume API quota")

    response = client_for(settings, unexpected).post(
        "/v2/transcribe", json={"request": request, "media_id": media_id}
    )
    assert response.status_code == expected, response.text


@pytest.mark.parametrize(
    "problem,expected",
    [
        ("offline", 503),
        ("timeout", 504),
        ("quota", 429),
        ("auth", 502),
        ("server", 502),
        ("invalid_json", 502),
        ("missing_text", 502),
        ("non_text", 502),
    ],
)
def test_provider_failures_are_sanitized_and_never_cached_or_retried(setup, problem, expected):
    settings, request, _ = setup
    calls = []

    def provider(req):
        calls.append(req)
        if problem == "offline":
            raise httpx.ConnectError("sensitive internal detail", request=req)
        if problem == "timeout":
            raise httpx.ReadTimeout("sensitive internal detail", request=req)
        if problem in ("quota", "auth", "server"):
            return httpx.Response(
                {"quota": 429, "auth": 401, "server": 500}[problem], text="test-key-never-store"
            )
        if problem == "invalid_json":
            return httpx.Response(200, text="not-json")
        return httpx.Response(200, json={} if problem == "missing_text" else {"text": 42})

    response = client_for(settings, provider).post(
        "/v2/transcribe", json={"request": request, "media_id": "clip-1"}
    )
    assert response.status_code == expected
    assert "test-key-never-store" not in response.text
    assert len(calls) == 1
    assert not list(settings.cache_dir.iterdir())


def test_no_speech_empty_text_is_ready_but_not_an_available_modality(setup):
    settings, request, _ = setup
    response = client_for(settings, lambda r: httpx.Response(200, json={"text": ""})).post(
        "/v2/transcribe", json={"request": request, "media_id": "clip-1"}
    )
    assert response.status_code == 200
    result = response.json()
    assert result["extraction"]["status"] == "ready"
    assert (
        "transcript"
        not in prepare(PreparationRequest.model_validate(result["request"])).available_modalities
    )


def test_ready_transcript_needs_explicit_replacement_and_preserves_other_media(setup):
    settings, request, _ = setup
    request["content"]["media"].append(
        {
            "media_id": "photo",
            "kind": "image",
            "position": 1,
            "status": "pending",
        }
    )
    request["extractions"].append(
        {
            "media_id": "photo",
            "kind": "ocr",
            "status": "ready",
            "text": "Mỹ phẩm",
            "provider": "fixture-ocr",
            "model_version": "v1",
            "input_sha256": "b" * 64,
        }
    )
    client = client_for(settings, lambda r: httpx.Response(200, json={"text": "Transcript"}))
    original = client.post("/v2/transcribe", json={"request": request, "media_id": "clip-1"}).json()
    assert len(original["request"]["content"]["media"]) == 2
    assert original["request"]["extractions"][0]["kind"] == "ocr"
    assert len(original["request"]["extractions"]) == 2
    body = {"request": original["request"], "media_id": "clip-1"}
    assert client.post("/v2/transcribe", json=body).status_code == 409
    body["replace_existing"] = True
    assert client.post("/v2/transcribe", json=body).json()["cached"] is True


def test_revision_or_model_change_does_not_reuse_wrong_cache(setup):
    settings, request, _ = setup
    calls = []

    def provider(req):
        calls.append(req)
        return httpx.Response(200, json={"text": "Transcript"})

    client = client_for(settings, provider)
    body = {"request": request, "media_id": "clip-1"}
    assert client.post("/v2/transcribe", json=body).status_code == 200
    request["content"]["source_revision"] = "r2"
    assert client.post("/v2/transcribe", json=body).json()["cached"] is False
    other = client_for(replace(settings, model="whisper-large-v3"), provider)
    assert other.post("/v2/transcribe", json=body).json()["cached"] is False
    assert len(calls) == 3


def test_corrupted_cache_blocks_automatic_charge(setup):
    settings, request, _ = setup
    client = client_for(settings, lambda r: httpx.Response(200, json={"text": "Transcript"}))
    body = {"request": request, "media_id": "clip-1"}
    assert client.post("/v2/transcribe", json=body).status_code == 200
    cache = next(settings.cache_dir.glob("*.json"))
    cache.write_text("{}", encoding="utf-8")

    def unexpected(req):
        pytest.fail("Corrupt cache must not trigger a new billable request")

    assert client_for(settings, unexpected).post("/v2/transcribe", json=body).status_code == 409


def test_settings_only_read_task_env_with_process_precedence(tmp_path, monkeypatch):
    path = tmp_path / ".env.stt"
    path.write_text("STT_API_KEY=file-test-key\nSTT_MODEL=file-model\nUNRELATED_SECRET=ignored\n")
    monkeypatch.setenv("STT_MODEL", "process-model")
    settings = STTSettings.from_env(path)
    assert settings.api_key == "file-test-key" and settings.model == "process-model"
    with pytest.raises(ValueError):
        STTSettings(base_url="https://user:password@example.invalid/v1")


def test_cli_dry_run_creates_v2_output_without_network_or_credentials(setup, tmp_path):
    settings, request, _ = setup
    source = tmp_path / "input.jsonl"
    source.write_text(json.dumps(request) + "\n", encoding="utf-8")
    env_file = tmp_path / "settings.env"
    env_file.write_text(
        f"STT_MEDIA_ROOT={settings.media_root}\nSTT_CACHE_DIR={settings.cache_dir}\n"
    )
    output = tmp_path / "output"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "kol.stt",
            "--file",
            str(source),
            "--media-id",
            "clip-1",
            "--env-file",
            str(env_file),
            "--output-dir",
            str(output),
            "--dry-run",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    normalized = PreparationRequest.model_validate_json((output / "multimodal.jsonl").read_text())
    assert normalized.extractions == []
    assert json.loads((output / "results.jsonl").read_text())["dry_run"] is True
    assert not settings.cache_dir.exists()


def test_concurrent_same_video_is_locked_and_does_not_charge_twice(setup):
    settings, request, _ = setup
    started, release = Event(), Event()
    calls = []

    def provider(req):
        calls.append(req)
        started.set()
        assert release.wait(timeout=10)
        return httpx.Response(200, json={"text": "Transcript"})

    client = client_for(settings, provider)
    body = {"request": request, "media_id": "clip-1"}
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(client.post, "/v2/transcribe", json=body)
        try:
            assert started.wait(timeout=10)
            assert client.post("/v2/transcribe", json=body).status_code == 409
        finally:
            release.set()
        assert first.result(timeout=10).status_code == 200
    assert client.post("/v2/transcribe", json=body).json()["cached"] is True
    assert len(calls) == 1
