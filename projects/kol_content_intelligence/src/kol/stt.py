"""Bounded Groq/OpenAI-compatible STT for downloaded V2 videos, outside Spark V1."""

import argparse
import hashlib
import json
import os
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import Field, StrictStr, ValidationError

from kol.media_guard import uses_media
from kol.models import utcnow
from kol.multimodal import Contract, ExtractedText, PreparationRequest, digest, prepare

ADAPTER_VERSION = "stt-direct-video-v1"
ENV_NAMES = {
    "STT_API_KEY",
    "STT_BASE_URL",
    "STT_PROVIDER",
    "STT_MODEL",
    "STT_LANGUAGE",
    "STT_MEDIA_ROOT",
    "STT_CACHE_DIR",
    "STT_TIMEOUT_SECONDS",
    "STT_MAX_UPLOAD_BYTES",
}
VIDEO_TYPES = {".mp4": "video/mp4", ".webm": "video/webm", ".mpeg": "video/mpeg"}


@dataclass(frozen=True)
class STTSettings:
    api_key: str = field(default="", repr=False)
    base_url: str = "https://api.groq.com/openai/v1"
    provider: str = "groq"
    model: str = "whisper-large-v3-turbo"
    language: str = "vi"
    media_root: Path = Path("data/raw")
    cache_dir: Path = Path("data/extractions/stt")
    timeout: float = 120
    max_upload_bytes: int = 24_000_000

    @classmethod
    def from_env(cls, env_file=None):
        values = {}
        path = Path(env_file or os.getenv("STT_ENV_FILE", ".env.stt"))
        if path.is_file():
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                key, sep, value = line.strip().partition("=")
                if sep and key in ENV_NAMES:
                    values[key] = value.strip().strip("\"'")
        values.update({key: os.environ[key] for key in ENV_NAMES if key in os.environ})
        return cls(
            api_key=values.get("STT_API_KEY", ""),
            base_url=values.get("STT_BASE_URL", cls.base_url),
            provider=values.get("STT_PROVIDER", cls.provider),
            model=values.get("STT_MODEL", cls.model),
            language=values.get("STT_LANGUAGE", cls.language),
            media_root=Path(values.get("STT_MEDIA_ROOT", cls.media_root)),
            cache_dir=Path(values.get("STT_CACHE_DIR", cls.cache_dir)),
            timeout=float(values.get("STT_TIMEOUT_SECONDS", cls.timeout)),
            max_upload_bytes=int(values.get("STT_MAX_UPLOAD_BYTES", cls.max_upload_bytes)),
        )

    def __post_init__(self):
        url = urlsplit(self.base_url)
        if (
            url.scheme not in ("http", "https")
            or not url.hostname
            or url.username
            or url.password
            or url.query
            or url.fragment
        ):
            raise ValueError("STT_BASE_URL must be an HTTP(S) URL without credentials/query")
        if url.scheme == "http" and url.hostname not in ("localhost", "127.0.0.1", "::1"):
            raise ValueError("Remote STT endpoints must use HTTPS")
        if not self.provider.strip() or not self.model.strip() or self.timeout <= 0:
            raise ValueError("Invalid STT provider/model/timeout")
        if not 1 <= self.max_upload_bytes <= 24_000_000:
            raise ValueError("STT_MAX_UPLOAD_BYTES must be between 1 and 24000000")


class TranscriptionRequest(Contract):
    request: PreparationRequest
    media_id: str = Field(min_length=1)
    replace_existing: bool = False
    dry_run: bool = False
    extract_audio: bool = False


class STTProvenance(Contract):
    content_key: str
    source_revision: str
    media_id: str
    source_sha256: str
    upload_sha256: str
    upload_bytes: int
    provider: str
    endpoint: str
    model: str
    language: str | None
    adapter_version: str = ADAPTER_VERSION
    processed_at: str


class STTRecord(Contract):
    cache_key: str
    extraction: ExtractedText
    provenance: STTProvenance


class TranscriptionResponse(Contract):
    request: PreparationRequest
    extraction: ExtractedText | None
    provenance: STTProvenance
    input_version: str
    cached: bool
    dry_run: bool
    database_persisted: Literal[False] = False


class ProviderTranscript(Contract):
    # Only text is consumed. Provider metadata is not copied into datasets blindly.
    text: StrictStr


@contextmanager
def cache_lock(path):
    try:
        handle = path.open("x", encoding="utf-8")
    except FileExistsError as exc:
        raise HTTPException(409, "STT job is locked; inspect the lock before retrying") from exc
    try:
        with handle:
            json.dump({"pid": os.getpid(), "started_at": utcnow().isoformat()}, handle)
        yield
    finally:
        path.unlink(missing_ok=True)


class STTBackend:
    def __init__(self, settings, transport=None):
        self.settings = settings
        self.transport = transport

    @uses_media
    def video_bytes(self, body):
        media = next((a for a in body.request.content.media if a.media_id == body.media_id), None)
        if media is None or media.kind != "video" or media.role != "attachment":
            raise HTTPException(422, "STT requires a video attachment in this content")
        if media.status != "ready":
            raise HTTPException(409, "Download and verify the video before STT; media is not ready")
        uri = urlsplit(media.storage_uri)
        if uri.scheme != "file" or uri.netloc not in ("", "localhost") or uri.query or uri.fragment:
            raise HTTPException(422, "STT currently requires a local file URI")
        from kol.media_io import local_path

        try:
            path = local_path(media.storage_uri, self.settings.media_root)
        except ValueError as exc:
            raise HTTPException(403, "Media is outside STT_MEDIA_ROOT") from exc
        if path.suffix.lower() not in VIDEO_TYPES:
            raise HTTPException(422, "Supported video containers: mp4, webm, mpeg")
        try:
            with path.open("rb") as source:
                data = source.read(self.settings.max_upload_bytes + 1)
        except OSError as exc:
            raise HTTPException(404, "Video file is not readable") from exc
        if not data:
            raise HTTPException(422, "Video file is empty")
        if len(data) > self.settings.max_upload_bytes:
            raise HTTPException(413, "Video exceeds STT upload limit; no audio was truncated")
        if hashlib.sha256(data).hexdigest() != media.sha256:
            raise HTTPException(409, "Video bytes do not match the source checksum")
        return media, path.suffix.lower(), data

    def transcribe(self, body):
        if body.extract_audio:
            from kol.audio import transcribe_video

            return transcribe_video(self, body)
        media, suffix, data = self.video_bytes(body)
        old = next(
            (
                e
                for e in body.request.extractions
                if e.media_id == media.media_id and e.kind == "transcript"
            ),
            None,
        )
        if old and old.status == "ready" and not body.replace_existing:
            raise HTTPException(
                409, "A ready transcript exists; set replace_existing to replace it"
            )
        s = self.settings
        source = body.request.content
        endpoint = s.base_url.rstrip("/") + "/audio/transcriptions"
        identity = {
            "content_key": source.content_key,
            "source_revision": source.source_revision,
            "media_id": media.media_id,
            "source_sha256": media.sha256,
            "upload_sha256": hashlib.sha256(data).hexdigest(),
            "upload_bytes": len(data),
            "provider": s.provider,
            "endpoint": endpoint,
            "model": s.model,
            "language": s.language or None,
            "adapter_version": ADAPTER_VERSION,
        }
        key = digest(identity)
        provenance = STTProvenance(**identity, processed_at=utcnow().isoformat())
        if body.dry_run:
            return TranscriptionResponse(
                request=body.request,
                extraction=None,
                provenance=provenance,
                input_version=prepare(body.request).input_version,
                cached=False,
                dry_run=True,
            )
        s.cache_dir.mkdir(parents=True, exist_ok=True)
        target = s.cache_dir / f"{key}.json"
        with cache_lock(s.cache_dir / f"{key}.lock"):
            cached = target.exists()
            if cached:
                try:
                    record = STTRecord.model_validate_json(target.read_text(encoding="utf-8"))
                    if (
                        record.cache_key != key
                        or record.provenance.model_dump(exclude={"processed_at"}) != identity
                        or record.extraction.input_sha256 != media.sha256
                        or record.extraction.media_id != media.media_id
                        or record.extraction.provider != s.provider
                        or record.extraction.model_version != f"{s.model}/{ADAPTER_VERSION}"
                        or record.extraction.kind != "transcript"
                        or record.extraction.status != "ready"
                    ):
                        raise ValueError("Cache provenance mismatch")
                except (ValueError, OSError) as exc:
                    raise HTTPException(
                        409, "STT cache is invalid; inspect it before retrying"
                    ) from exc
            else:
                if not s.api_key:
                    raise HTTPException(503, "Configure STT_API_KEY in .env.stt or environment")
                text = self.call_provider(data, suffix, endpoint)
                extraction = ExtractedText(
                    media_id=media.media_id,
                    kind="transcript",
                    status="ready",
                    text=text,
                    provider=s.provider,
                    model_version=f"{s.model}/{ADAPTER_VERSION}",
                    input_sha256=media.sha256,
                    language=s.language or None,
                )
                record = STTRecord(cache_key=key, extraction=extraction, provenance=provenance)
                # Atomic artifact write; never mutate raw content or store credentials.
                with tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8", dir=s.cache_dir, suffix=".tmp", delete=False
                ) as temp:
                    temp.write(record.model_dump_json())
                    temporary_path = Path(temp.name)
                try:
                    temporary_path.replace(target)
                finally:
                    temporary_path.unlink(missing_ok=True)
        extractions = [
            e
            for e in body.request.extractions
            if (e.media_id, e.kind) != (media.media_id, "transcript")
        ]
        extractions.append(record.extraction)
        updated = PreparationRequest(content=source, extractions=extractions)
        return TranscriptionResponse(
            request=updated,
            extraction=record.extraction,
            provenance=record.provenance,
            input_version=prepare(updated).input_version,
            cached=cached,
            dry_run=False,
        )

    def call_provider(self, data, suffix, endpoint):
        s = self.settings
        fields = {"model": s.model, "response_format": "json", "temperature": "0"}
        if s.language:
            fields["language"] = s.language
        try:
            with httpx.Client(
                timeout=httpx.Timeout(s.timeout, connect=5),
                transport=self.transport,
                trust_env=False,
                follow_redirects=False,
            ) as client:
                response = client.post(
                    endpoint,
                    headers={"Authorization": f"Bearer {s.api_key}"},
                    data=fields,
                    files={
                        "file": (
                            f"media{suffix}",
                            data,
                            {**VIDEO_TYPES, ".wav": "audio/wav"}[suffix],
                        )
                    },
                )
                response.raise_for_status()
                # Compatibility endpoints may return additional fields; consume text only.
                text = ProviderTranscript.model_validate({"text": response.json()["text"]}).text
                return text
        except httpx.TimeoutException as exc:
            raise HTTPException(
                504, "STT timed out; request was not automatically retried"
            ) from exc
        except httpx.RequestError as exc:
            raise HTTPException(503, "Cannot connect to STT provider") from exc
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 429:
                raise HTTPException(429, "STT provider quota/rate limit reached") from exc
            raise HTTPException(502, "STT provider rejected the request") from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(502, "STT provider returned invalid transcript data") from exc


def create_router(settings=None, transport=None):
    backend = STTBackend(settings or STTSettings.from_env(), transport)
    router = APIRouter(prefix="/v2", tags=["speech-to-text"])

    @router.post("/transcribe", response_model=TranscriptionResponse)
    def transcribe(body: TranscriptionRequest):
        return backend.transcribe(body)

    return router


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, required=True, help="PreparationRequest JSONL")
    parser.add_argument("--media-id", required=True)
    parser.add_argument("--output-dir", type=Path, required=True, help="New directory")
    parser.add_argument("--env-file", type=Path, default=None)
    parser.add_argument("--limit", type=int, default=1)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--replace-existing", action="store_true")
    parser.add_argument(
        "--extract-audio", action="store_true", help="Extract and split audio using FFmpeg"
    )
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("limit must be positive")
    if args.output_dir.exists():
        parser.error("output-dir must be new")
    backend = STTBackend(STTSettings.from_env(args.env_file))
    jobs = []
    with args.file.open(encoding="utf-8") as source:
        for line in source:
            if not line.strip():
                continue
            request = PreparationRequest.model_validate_json(line)
            if not any(m.media_id == args.media_id for m in request.content.media):
                continue
            jobs.append(
                TranscriptionRequest(
                    request=request,
                    media_id=args.media_id,
                    dry_run=args.dry_run,
                    replace_existing=args.replace_existing,
                    extract_audio=args.extract_audio,
                )
            )
            if len(jobs) == args.limit:
                break
    if not jobs:
        parser.error("No matching video media ID in input")
    # Validate all selected files before any request can consume quota.
    try:
        for job in jobs:
            backend.transcribe(job.model_copy(update={"dry_run": True}))
        args.output_dir.mkdir(parents=True)
        results = []
        for job in jobs:
            result = backend.transcribe(job)
            results.append(result)
            with (args.output_dir / "results.jsonl").open("a", encoding="utf-8") as out:
                out.write(result.model_dump_json() + "\n")
            with (args.output_dir / "multimodal.jsonl").open("a", encoding="utf-8") as out:
                out.write(result.request.model_dump_json() + "\n")
        print(f"STT: {len(results)} video(s); dry_run={args.dry_run}; no Kafka/DB writes")
    except HTTPException as exc:
        parser.exit(1, f"STT error {exc.status_code}: {exc.detail}\n")
    except (OSError, ValidationError):
        parser.exit(1, "STT input/output error; inspect local files\n")


if __name__ == "__main__":
    main()
