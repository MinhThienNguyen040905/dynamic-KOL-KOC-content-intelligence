import hashlib
import json
from pathlib import Path

import httpx

from kol.multimodal import PreparationRequest
from kol.stt import STTBackend, STTSettings, TranscriptionRequest


def test_segment_cache_and_transcript_preserve_video_identity(tmp_path, monkeypatch):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"original video bytes")
    expected = hashlib.sha256(source.read_bytes()).hexdigest()
    request = PreparationRequest.model_validate(
        {
            "content": {
                "source": "synthetic",
                "source_id": "video",
                "source_revision": "source-revision",
                "creator_id": "creator",
                "published_at": "2026-12-11T00:00:00Z",
                "content_type": "video",
                "media": [
                    {
                        "media_id": "video",
                        "kind": "video",
                        "status": "ready",
                        "storage_uri": source.as_uri(),
                        "sha256": expected,
                    }
                ],
            }
        }
    )

    def segments(path, directory, max_duration=7200):
        paths = []
        for i in range(2):
            chunk = Path(directory) / f"{i}.wav"
            chunk.write_bytes(b"chunk audio bytes" + bytes([i]))
            paths.append(chunk)
        return paths

    monkeypatch.setattr("kol.audio.audio_segments", segments)
    calls = []

    def provider(request):
        calls.append(request)
        assert b"audio/wav" in request.content
        return httpx.Response(200, json={"text": "Lời nói tiếng Việt"})

    settings = STTSettings(api_key="mock-key", media_root=tmp_path, cache_dir=tmp_path / "cache")
    backend = STTBackend(settings, httpx.MockTransport(provider))
    body = TranscriptionRequest(request=request, media_id="video", extract_audio=True)
    first = backend.transcribe(body)
    second = backend.transcribe(body)
    assert len(calls) == 2
    assert first.extraction.input_sha256 == expected
    assert first.provenance.source_sha256 == expected
    assert first.provenance.upload_sha256 != expected
    assert first.request.content.source_revision == "source-revision"
    assert first.request.content.media[0].sha256 == expected
    assert second.cached and first.extraction == second.extraction
    provenance = next((tmp_path / "cache").rglob("provenance.json")).read_text(encoding="utf-8")
    assert "mock-key" not in provenance
    assert len(json.loads(provenance)["uploads"]) == 2


def test_audio_dry_run_does_not_create_provider_cache(tmp_path, monkeypatch):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"video")
    request = PreparationRequest.model_validate(
        {
            "content": {
                "source": "synthetic",
                "source_id": "v",
                "creator_id": "creator",
                "source_revision": "r1",
                "published_at": "2026-12-11T00:00:00Z",
                "content_type": "video",
                "media": [
                    {
                        "media_id": "v",
                        "kind": "video",
                        "status": "ready",
                        "storage_uri": source.as_uri(),
                        "sha256": hashlib.sha256(b"video").hexdigest(),
                    }
                ],
            }
        }
    )

    def segments(path, directory, max_duration=7200):
        chunk = Path(directory) / "chunk.wav"
        chunk.write_bytes(b"audio")
        return [chunk]

    monkeypatch.setattr("kol.audio.audio_segments", segments)
    backend = STTBackend(STTSettings(media_root=tmp_path, cache_dir=tmp_path / "cache"))
    result = backend.transcribe(
        TranscriptionRequest(request=request, media_id="v", extract_audio=True, dry_run=True)
    )
    assert result.dry_run and result.extraction is None
    assert not (tmp_path / "cache").exists()
