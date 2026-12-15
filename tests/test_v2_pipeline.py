import copy
import hashlib
import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from kol.content_inference import chunks, infer_content, split_text
from kol.drive_import import adapt, import_run
from kol.media_io import local_path, read_media
from kol.media_pipeline import Pipeline
from kol.multimodal import PreparationRequest, prepare
from kol.ollama_service import OllamaBackend, OllamaSettings, create_app
from kol.v2_events import ContentEnvelope, ProcessingPolicy
from kol.v2_store import summarize


@pytest.fixture
def request_data():
    return {
        "content": {
            "source": "synthetic",
            "source_id": "pipeline-test",
            "creator_id": "creator-a",
            "source_revision": "r1",
            "data_origin": "synthetic",
            "published_at": "2026-12-11T00:00:00Z",
            "content_type": "post",
            "text": "Hướng dẫn tẩy trang và chăm sóc da.",
        }
    }


def backend_handler(request):
    if request.url.path == "/api/version":
        return httpx.Response(200, json={"version": "0.40.21"})
    if request.url.path == "/api/tags":
        return httpx.Response(
            200,
            json={
                "models": [
                    {"name": "llama3.2:3b", "digest": "a" * 64},
                    {"name": "vision:test", "digest": "b" * 64},
                ]
            },
        )
    body = json.loads(request.content)
    schema = body["format"]["properties"]
    if "text" in schema:
        decision = {"text": "Chăm sóc da"}
    else:
        images = body["messages"][1].get("images")
        payload = json.loads(body["messages"][1]["content"])
        terminal = "beauty" if payload["stage"] == "route" else "beauty.skincare"
        source = next(
            s for s in payload["sources"] if s["modality"] == ("image" if images else "text")
        )
        decision = {
            "status": "classified",
            "terminal_nodes": [terminal],
            "used_modalities": ["image"] if images else ["text"],
            "evidence": [
                {
                    "node": terminal,
                    "source_id": source["source_id"],
                    "quote": source.get("text", "A visible skincare product"),
                }
            ],
        }
    return httpx.Response(
        200,
        json={
            "done": True,
            "done_reason": "stop",
            "model": body["model"],
            "message": {"content": json.dumps(decision)},
        },
    )


def test_duration_metadata_and_drive_adaptation_preserve_input(request_data):
    raw = copy.deepcopy(request_data["content"])
    raw["collection_warnings"] = ["example"]
    raw["media"] = [
        {
            "media_id": "v",
            "kind": "video",
            "status": "ready",
            "sha256": "a" * 64,
            "storage_uri": "drive://FILE",
            "duration_seconds": 42.5,
            "drive_file_id": "FILE",
        },
        {"media_id": "audio", "kind": "audio", "role": "audio_track"},
    ]
    original = copy.deepcopy(raw)
    converted = adapt(raw)
    assert raw == original
    assert converted.content.media[0].duration_seconds == 42.5
    assert converted.content.media[0].status == "pending"
    assert converted.content.media[0].source_uri == "drive://FILE"
    assert "image" not in prepare(converted).available_modalities
    assert len(converted.content.media) == 1


def test_media_root_and_checksum_cannot_be_bypassed(tmp_path):
    inside = tmp_path / "inside"
    inside.mkdir()
    photo = inside / "photo.jpg"
    photo.write_bytes(b"image bytes")
    expected = hashlib.sha256(photo.read_bytes()).hexdigest()
    assert read_media(photo.as_uri(), expected, inside, 20) == b"image bytes"
    with pytest.raises(ValueError):
        read_media(photo.as_uri(), "a" * 64, inside, 20)
    with pytest.raises(ValueError):
        read_media(photo.as_uri(), expected, inside, 2)
    with pytest.raises(ValueError):
        local_path((tmp_path / "outside.jpg").as_uri(), inside)


def test_utf8_chunking_preserves_every_character_and_original_identity(request_data):
    text = "Tiếng Việt có dấu. " * 80
    request_data["content"]["text"] = text
    request = PreparationRequest.model_validate(request_data)
    views = chunks(request, 100)
    assert "".join(v.content.text for v in views) == text
    assert all(sum(len(b.text.encode()) for b in prepare(v).text_blocks) <= 100 for v in views)
    assert all(
        v.content.source_revision == "r1" and v.content.content_key == request.content.content_key
        for v in views
    )
    assert "".join(split_text(text, 100)) == text


def test_content_fusion_returns_one_original_input_and_counts_ancestors_once(request_data):
    request_data["content"]["text"] += " Chi tiết. " * 100
    request = PreparationRequest.model_validate(request_data)
    backend = OllamaBackend(
        OllamaSettings(max_text_bytes=100), httpx.MockTransport(backend_handler)
    )
    result = infer_content(backend, request)
    assert result.analysis.input_version == prepare(request).input_version
    assert result.analysis.topic_paths == [["beauty", "beauty.skincare"]]
    assert result.analysis.model_version.startswith("content-chunks-v1/")
    row = {
        "state": "completed",
        "result": {
            "result": result.model_dump(mode="json"),
            "request": request.model_dump(mode="json"),
        },
        "content_key": request.content.content_key,
        "creator_id": "creator-a",
        "published_at": "2026-12-11T00:00:00Z",
    }
    profile = summarize([row, row])
    assert profile["partitions"][0]["nodes"]["beauty"] == 1
    assert profile["partitions"][0]["timeline_contents"]["2026-12-11"] == 1


def test_vision_reads_verified_images_and_ocr_returns_source_checksum(
    tmp_path, request_data, monkeypatch
):
    photo = tmp_path / "cover.jpg"
    from PIL import Image

    Image.new("RGB", (8, 8), "white").save(photo)
    expected = hashlib.sha256(photo.read_bytes()).hexdigest()
    request_data["content"].update(
        text="",
        media=[
            {
                "media_id": "photo",
                "kind": "image",
                "status": "ready",
                "storage_uri": photo.as_uri(),
                "sha256": expected,
            }
        ],
    )
    monkeypatch.setenv("V2_OCR_CACHE", str(tmp_path / "ocr"))
    client = TestClient(
        create_app(
            OllamaSettings(vision_model="vision:test", media_root=tmp_path),
            httpx.MockTransport(backend_handler),
        )
    )
    response = client.post("/v2/analyze-content", json=request_data)
    assert response.status_code == 200, response.text
    assert response.json()["analysis"]["used_modalities"] == ["image"]
    assert response.json()["input_policy"] == "text-image-v1"
    assert response.json()["model"] == "vision:test"
    result = client.post("/v2/ocr", json={"request": request_data, "media_id": "photo"})
    assert result.status_code == 200, result.text
    assert result.json()["extraction"]["input_sha256"] == expected
    assert result.json()["extraction"]["text"] == "Chăm sóc da"
    assert len(list((tmp_path / "ocr").glob("*.json"))) == 1


def test_import_quarantines_missing_metadata_and_preserves_duration(tmp_path, request_data):
    valid = request_data["content"]
    invalid = {**valid, "source_id": "bad", "creator_id": None}
    content = "\n".join(json.dumps(row) for row in [valid, invalid]).encode()

    class Reader:
        root_id = "root"

        def children(self, parent):
            if parent == "root":
                return [
                    {
                        "id": "run",
                        "name": "source-run",
                        "mimeType": "application/vnd.google-apps.folder",
                    }
                ]
            return [{"id": "content", "name": "content.jsonl"}]

        def download(self, file_id, target, max_bytes):
            target.write_bytes(content)

    report = import_run(Reader(), "source-run", "test-run", tmp_path / "import", limit=10)
    assert report["accepted"] == 1 and report["quarantined"] == 1
    assert (tmp_path / "import/source-content.jsonl").read_bytes() == content
    provenance = json.loads((tmp_path / "import/provenance.jsonl").read_text(encoding="utf-8"))
    assert provenance["original_record"] == valid


def test_v2_envelope_idempotency_and_revision_identity(request_data):
    first = ContentEnvelope(run_id="r", request=request_data)
    second = ContentEnvelope(run_id="r", request=request_data)
    assert first.job_id == second.job_id
    assert first.job_id != ContentEnvelope(run_id="other", request=request_data).job_id
    assert (
        first.job_id
        != ContentEnvelope(
            run_id="r", request=request_data, policy=ProcessingPolicy(reprocess_key="new")
        ).job_id
    )


def test_stage_node_ids_are_restricted_and_decoded_to_versioned_full_paths(request_data):
    captured = []

    def handler(request):
        if request.url.path != "/api/chat":
            return backend_handler(request)
        body = json.loads(request.content)
        payload = json.loads(body["messages"][1]["content"])
        code = (
            "beauty"
            if payload["stage"] == "route"
            else next(row[0] for row in payload["taxonomy"] if row[1] == "Chăm sóc da")
        )
        assert code in body["format"]["properties"]["terminal_nodes"]["items"]["enum"]
        captured.append(code)
        return httpx.Response(
            200,
            json={
                "model": body["model"],
                "done": True,
                "done_reason": "stop",
                "message": {
                    "content": json.dumps(
                        {
                            "status": "classified",
                            "terminal_nodes": [code],
                            "used_modalities": ["text"],
                            "evidence": [
                                {
                                    "node": code,
                                    "source_id": "t0",
                                    "quote": payload["sources"][0]["text"],
                                }
                            ],
                        }
                    )
                },
            },
        )

    client = TestClient(create_app(OllamaSettings(), httpx.MockTransport(handler)))
    result = client.post("/v2/analyze", json=request_data)
    assert result.status_code == 200, result.text
    assert result.json()["analysis"]["topic_paths"] == [["beauty", "beauty.skincare"]]
    assert captured == ["beauty", "beauty.skincare"]


def test_pipeline_stt_ocr_failures_keep_original_request_and_separate_status(
    tmp_path, request_data, monkeypatch
):
    photo = tmp_path / "image.jpg"
    photo.write_bytes(b"photo")
    request_data["content"]["media"] = [
        {
            "media_id": "photo",
            "kind": "image",
            "status": "ready",
            "storage_uri": photo.as_uri(),
            "sha256": hashlib.sha256(b"photo").hexdigest(),
        }
    ]
    monkeypatch.setenv("V2_MEDIA_ROOT", str(tmp_path))
    ai = TestClient(create_app(OllamaSettings(), httpx.MockTransport(backend_handler)))
    result = Pipeline(client=ai).run(request_data, ProcessingPolicy().model_dump())
    assert result["request"]["content"]["source_revision"] == "r1"
    assert result["stages"][0]["stage"] == "ocr"
    assert result["request"]["extractions"][0]["status"] == "failed"
    assert result["result"]["analysis"]["status"] == "classified"
    assert result["taxonomy"]["version"] == "draft-0.2"


@pytest.mark.parametrize(
    "key,status,reason",
    [
        ("", 503, "stt_not_configured"),
        ("test", 429, "provider_rate_limited"),
        ("test", 504, "provider_timeout"),
    ],
)
def test_pipeline_records_safe_stt_failure_reason(
    tmp_path, request_data, monkeypatch, key, status, reason
):
    video = tmp_path / "video.mp4"
    video.write_bytes(b"verified video fixture")
    request_data["content"].update(
        content_type="video",
        media=[
            {
                "media_id": "video",
                "kind": "video",
                "status": "ready",
                "storage_uri": video.as_uri(),
                "sha256": hashlib.sha256(video.read_bytes()).hexdigest(),
            }
        ],
    )
    monkeypatch.setenv("V2_MEDIA_ROOT", str(tmp_path))

    class FailingSTT:
        settings = SimpleNamespace(api_key=key)

        def transcribe(self, body):
            if not key:
                raise HTTPException(status, "Configure STT_API_KEY before transcription")
            raise HTTPException(status, "private provider detail must not be persisted")

    ai = TestClient(create_app(OllamaSettings(), httpx.MockTransport(backend_handler)))
    result = Pipeline(client=ai, stt=FailingSTT()).run(request_data, ProcessingPolicy())
    assert result["request"]["extractions"][0]["reason"] == reason
    assert result["stages"][0]["http_status"] == status
    assert "private provider" not in json.dumps(result)
    assert result["result"]["analysis"]["status"] == "classified"
