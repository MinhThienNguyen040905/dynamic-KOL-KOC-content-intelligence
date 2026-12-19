"""Run Drive materialization, STT, OCR and content inference outside Spark rows."""

import os
from pathlib import Path

import httpx
from fastapi import HTTPException

from kol.media_guard import uses_media
from kol.media_io import DriveReader, checksum, local_path, read_media
from kol.multimodal import ExtractedText, PreparationRequest, digest
from kol.stt import STTBackend, STTSettings, TranscriptionRequest
from kol.v2_events import ProcessingPolicy


class Pipeline:
    def __init__(self, service_url=None, client=None, stt=None, drive_factory=DriveReader):
        self.root = Path(os.getenv("V2_MEDIA_ROOT", "data/raw")).resolve()
        self.cache = Path(os.getenv("V2_EXTRACTION_CACHE", "data/extractions/v2"))
        self.url = service_url or os.getenv("V2_AI_SERVICE_URL", "http://127.0.0.1:8002")
        self.client = client
        self.stt = stt or STTBackend(STTSettings.from_env())
        self.injected_stt = stt
        self.drive_factory = drive_factory

    @uses_media
    def run(self, request, policy, *, prepare_only=False):
        self.stt = self.injected_stt or STTBackend(STTSettings.from_env())
        request = PreparationRequest.model_validate(request)
        policy = ProcessingPolicy.model_validate(policy)
        stages = []
        assets = []
        drive = None
        for asset in request.content.media:
            if prepare_only and asset.kind == "video" and not policy.stt:
                assets.append(asset)
                stages.append(
                    {
                        "stage": "download",
                        "media_id": asset.media_id,
                        "status": "skipped",
                        "reason": "stt_disabled_video_not_required",
                    }
                )
                continue
            uri = asset.storage_uri or asset.source_uri or ""
            try:
                if uri.startswith("drive://") and asset.sha256:
                    drive = drive or self.drive_factory()
                    asset = drive.materialize(
                        asset,
                        self.root,
                        int(os.getenv("V2_MAX_VIDEO_BYTES", "2000000000"))
                        if asset.kind == "video"
                        else 8_000_000,
                    )
                elif asset.status == "ready":
                    if asset.kind == "video":
                        path = local_path(asset.storage_uri, self.root)
                        if (
                            path.stat().st_size > int(os.getenv("V2_MAX_VIDEO_BYTES", "2000000000"))
                            or checksum(path) != asset.sha256
                        ):
                            raise ValueError("Video size or checksum mismatch")
                    else:
                        read_media(asset.storage_uri, asset.sha256, self.root, 8_000_000)
            except Exception as exc:
                if policy.strict_media:
                    raise
                asset = asset.model_copy(
                    update={"status": "failed", "reason": "materialization_failed"}
                )
                stages.append(
                    {
                        "stage": "download",
                        "media_id": asset.media_id,
                        "error_type": type(exc).__name__,
                    }
                )
            assets.append(asset)
        request = PreparationRequest(
            content=request.content.model_copy(update={"media": assets}),
            extractions=request.extractions,
        )
        owned = self.client is None
        client = self.client or httpx.Client(
            base_url=self.url.rstrip("/") + "/", timeout=3600, trust_env=False
        )
        try:
            ready = client.get(
                "v2/classifiers" if policy.classifier_backend == "trained" else "ready"
            )
            ready.raise_for_status()
            capabilities = client.get("v2/capabilities")
            capabilities.raise_for_status()
            release = digest(
                {
                    "ready": ready.json(),
                    "taxonomy_version": policy.taxonomy_version
                    or capabilities.json()["taxonomy_version"],
                }
            )
            for asset in request.content.media:
                kind = "transcript" if asset.kind == "video" else "ocr"
                if (
                    asset.status != "ready"
                    or (kind == "transcript" and not policy.stt)
                    or (kind == "ocr" and not policy.ocr)
                ):
                    continue
                if any(
                    e.media_id == asset.media_id and e.kind == kind and e.status == "ready"
                    for e in request.extractions
                ):
                    continue
                try:
                    if kind == "transcript":
                        result = self.stt.transcribe(
                            TranscriptionRequest(
                                request=request, media_id=asset.media_id, extract_audio=True
                            )
                        )
                        request = result.request
                        stages.append(
                            {
                                "stage": "stt",
                                "media_id": asset.media_id,
                                "provenance": result.provenance.model_dump(mode="json"),
                            }
                        )
                    else:
                        response = client.post(
                            "v2/ocr",
                            json={
                                "request": request.model_dump(mode="json"),
                                "media_id": asset.media_id,
                            },
                        )
                        response.raise_for_status()
                        extraction = ExtractedText.model_validate(response.json()["extraction"])
                        request = PreparationRequest(
                            content=request.content,
                            extractions=[
                                e
                                for e in request.extractions
                                if (e.media_id, e.kind) != (asset.media_id, "ocr")
                            ]
                            + [extraction],
                        )
                        stages.append(
                            {
                                "stage": "ocr",
                                "media_id": asset.media_id,
                                "model_version": extraction.model_version,
                            }
                        )
                except Exception as exc:
                    if policy.strict_media:
                        raise
                    status = (
                        exc.status_code
                        if isinstance(exc, HTTPException)
                        else exc.response.status_code
                        if isinstance(exc, httpx.HTTPStatusError)
                        else None
                    )
                    reason = "provider_failed"
                    if (
                        kind == "transcript"
                        and isinstance(exc, HTTPException)
                        and status == 503
                        and str(exc.detail).startswith("Configure STT_API_KEY")
                    ):
                        reason = "stt_not_configured"
                    elif status == 429:
                        reason = "provider_rate_limited"
                    elif status == 504 or isinstance(exc, httpx.TimeoutException):
                        reason = "provider_timeout"
                    failure = ExtractedText(
                        media_id=asset.media_id,
                        kind=kind,
                        status="failed",
                        text="",
                        reason=reason,
                    )
                    request = PreparationRequest(
                        content=request.content,
                        extractions=[
                            e
                            for e in request.extractions
                            if (e.media_id, e.kind) != (asset.media_id, kind)
                        ]
                        + [failure],
                    )
                    stages.append(
                        {
                            "stage": kind,
                            "media_id": asset.media_id,
                            "error_type": type(exc).__name__,
                            "http_status": status,
                            "reason": reason,
                        }
                    )
            if prepare_only:
                return {
                    "request": request.model_dump(mode="json"),
                    "stages": stages,
                    "service_release": release,
                }
            params = (
                {"taxonomy_version": policy.taxonomy_version} if policy.taxonomy_version else {}
            )
            if policy.classifier_backend == "trained":
                params.update(
                    classifier_backend="trained", trained_fallback=policy.trained_fallback
                )
            response = client.post(
                "v2/analyze-content",
                params=params,
                json=request.model_dump(mode="json"),
            )
            response.raise_for_status()
            result = response.json()
            tree = client.get(
                "v2/taxonomy", params={"version": result["analysis"]["taxonomy_version"]}
            )
            tree.raise_for_status()
            return {
                "request": request.model_dump(mode="json"),
                "result": result,
                "taxonomy": tree.json(),
                "stages": stages,
                "service_release": release,
            }
        finally:
            if owned:
                client.close()
