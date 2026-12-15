"""FFmpeg audio segmentation; source video hashes never become audio hashes."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from fastapi import HTTPException

from kol.media_guard import uses_media
from kol.media_io import checksum, local_path
from kol.multimodal import ExtractedText, PreparationRequest, digest, prepare
from kol.stt import STTProvenance, TranscriptionResponse, cache_lock

AUDIO_POLICY = "ffmpeg-pcm16-16k-mono-600s-v1"


def ffmpeg_path():
    configured = os.getenv("FFMPEG_PATH") or shutil.which("ffmpeg")
    if configured:
        return str(configured)
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as exc:
        raise HTTPException(503, "Install media extra or configure FFMPEG_PATH") from exc


def audio_segments(path, directory, max_duration=7200):
    executable = ffmpeg_path()
    info = subprocess.run(
        [executable, "-hide_banner", "-i", str(path)], capture_output=True, timeout=30
    )
    if b"Video:" not in info.stderr:
        raise HTTPException(422, "Source asset does not contain a video stream")
    match = re.search(rb"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", info.stderr)
    if not match:
        raise HTTPException(422, "Cannot determine video duration; refusing silent truncation")
    duration = int(match[1]) * 3600 + int(match[2]) * 60 + float(match[3])
    if duration > max_duration:
        raise HTTPException(413, "Video duration exceeds configured processing limit")
    result = subprocess.run(
        [
            executable,
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            "-f",
            "segment",
            "-segment_time",
            "600",
            "-reset_timestamps",
            "1",
            str(Path(directory) / "chunk-%04d.wav"),
        ],
        capture_output=True,
        timeout=max(120, int(duration) * 2),
    )
    if result.returncode:
        raise HTTPException(422, "Cannot extract an audio track from this video")
    paths = sorted(Path(directory).glob("chunk-*.wav"))
    if not paths or len(paths) > 13:
        raise HTTPException(413, "Audio chunk count exceeds policy")
    return paths


@uses_media
def transcribe_video(backend, body):
    settings = backend.settings
    asset = next(
        (
            m
            for m in body.request.content.media
            if m.media_id == body.media_id and m.kind == "video" and m.role == "attachment"
        ),
        None,
    )
    if asset is None or asset.status != "ready":
        raise HTTPException(409, "Audio extraction requires a ready source video")
    path = local_path(asset.storage_uri, settings.media_root)
    if path.stat().st_size > int(os.getenv("V2_MAX_VIDEO_BYTES", "2000000000")):
        raise HTTPException(413, "Source video exceeds configured byte limit")
    if checksum(path) != asset.sha256:
        raise HTTPException(409, "Source video checksum mismatch")
    old = next(
        (
            e
            for e in body.request.extractions
            if e.media_id == asset.media_id and e.kind == "transcript" and e.status == "ready"
        ),
        None,
    )
    if old and not body.replace_existing:
        raise HTTPException(409, "A ready transcript already exists")
    endpoint = settings.base_url.rstrip("/") + "/audio/transcriptions"
    identity = {
        "content_key": body.request.content.content_key,
        "source_revision": body.request.content.source_revision,
        "media_id": asset.media_id,
        "source_sha256": asset.sha256,
        "provider": settings.provider,
        "model": settings.model,
        "language": settings.language,
        "endpoint": endpoint,
        "policy": AUDIO_POLICY,
    }
    ffmpeg_version = (
        subprocess.run([ffmpeg_path(), "-version"], capture_output=True, timeout=10)
        .stdout.splitlines()[0]
        .decode("utf-8", errors="replace")
    )
    identity["ffmpeg_version"] = ffmpeg_version
    key = digest(identity)
    cache = settings.cache_dir / "audio" / key
    if not body.dry_run:
        cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kol-audio-") as temporary:
        paths = audio_segments(path, temporary)
        uploads = []
        texts = []
        cached = True
        for index, chunk in enumerate(paths):
            data = chunk.read_bytes()
            upload_hash = hashlib.sha256(data).hexdigest()
            if len(data) > settings.max_upload_bytes:
                raise HTTPException(413, "Audio chunk exceeds upload budget")
            uploads.append(
                {
                    "index": index,
                    "start_seconds": index * 600,
                    "upload_sha256": upload_hash,
                    "bytes": len(data),
                }
            )
            if body.dry_run:
                continue
            target = cache / f"{index}-{upload_hash}.json"
            with cache_lock(target.with_suffix(".lock")):
                if target.exists():
                    record = json.loads(target.read_text(encoding="utf-8"))
                    if record["upload_sha256"] != upload_hash or not isinstance(
                        record["text"], str
                    ):
                        raise HTTPException(409, "Audio chunk cache mismatch")
                    text = record["text"]
                else:
                    if not settings.api_key:
                        raise HTTPException(503, "Configure STT_API_KEY before transcription")
                    cached = False
                    text = backend.call_provider(data, ".wav", endpoint)
                    target.write_text(
                        json.dumps(
                            {"upload_sha256": upload_hash, "text": text}, ensure_ascii=False
                        ),
                        encoding="utf-8",
                    )
                texts.append(text)
    provenance = STTProvenance(
        **{
            k: identity[k]
            for k in [
                "content_key",
                "source_revision",
                "media_id",
                "source_sha256",
                "provider",
                "model",
                "language",
                "endpoint",
            ]
        },
        upload_sha256=digest(uploads),
        upload_bytes=sum(u["bytes"] for u in uploads),
        adapter_version=AUDIO_POLICY,
        processed_at=__import__("datetime")
        .datetime.now(__import__("datetime").timezone.utc)
        .isoformat(),
    )
    if body.dry_run:
        return TranscriptionResponse(
            request=body.request,
            extraction=None,
            provenance=provenance,
            input_version=prepare(body.request).input_version,
            cached=False,
            dry_run=True,
        )
    extraction = ExtractedText(
        media_id=asset.media_id,
        kind="transcript",
        status="ready",
        text="\n".join(texts),
        input_sha256=asset.sha256,
        provider=settings.provider,
        model_version=settings.model + "/" + AUDIO_POLICY + "/" + digest(ffmpeg_version)[:12],
        language=settings.language or None,
    )
    request = PreparationRequest(
        content=body.request.content,
        extractions=[
            e
            for e in body.request.extractions
            if (e.media_id, e.kind) != (asset.media_id, "transcript")
        ]
        + [extraction],
    )
    (cache / "provenance.json").write_text(
        json.dumps({**identity, "uploads": uploads}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return TranscriptionResponse(
        request=request,
        extraction=extraction,
        provenance=provenance,
        input_version=prepare(request).input_version,
        cached=cached,
        dry_run=False,
    )
