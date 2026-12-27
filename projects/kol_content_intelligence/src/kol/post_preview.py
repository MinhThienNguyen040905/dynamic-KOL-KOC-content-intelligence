"""Representative post images from verified local media; never fetch a source URL."""

import os
import re
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import Response

from kol.media_io import image_bytes


def _cached_drive_image(asset):
    uri = asset.get("storage_uri") or asset.get("source_uri") or ""
    if asset.get("status") != "pending" or not re.fullmatch(r"drive://[A-Za-z0-9_-]+", uri):
        return None
    # DriveReader.materialize stores verified assets under this checksum-based path.
    cache = Path(os.getenv("V2_MEDIA_ROOT", "data/raw")).absolute() / "drive"
    for suffix in (".jpg", ".png", ".webp"):
        path = cache / f"{asset['sha256']}{suffix}"
        if path.is_file():
            return {**asset, "storage_uri": path.as_uri()}
    return None


def representative_image(content):
    assets = sorted(
        (
            asset
            for asset in content.get("media", [])
            if asset.get("kind") == "image"
            and asset.get("role", "attachment") in ("thumbnail", "attachment")
            and re.fullmatch(r"[a-f0-9]{64}", asset.get("sha256") or "")
        ),
        key=lambda asset: (asset.get("role") != "thumbnail", asset.get("position", 0)),
    )
    for asset in assets:
        if asset.get("status") == "ready" and (asset.get("storage_uri") or "").startswith("file:"):
            return asset
        cached = _cached_drive_image(asset)
        if cached is not None:
            return cached
    return None


def thumbnail_url(content, job_id):
    asset = representative_image(content)
    if asset is None or not re.fullmatch(r"[a-f0-9]{64}", job_id or ""):
        return None
    return f"/v2/pipeline/jobs/{job_id}/thumbnail?sha256={asset['sha256']}"


def thumbnail_response(job_id, expected=None):
    from kol.v2_store import job_status

    job = job_status(job_id)
    if job is None:
        raise HTTPException(404, "Post image unavailable")
    request = (job.get("result") or {}).get("request") or job["request"]
    asset = representative_image(request.get("content", {}))
    # An already-rendered dashboard row can outlive the transition to an analyzed request.
    if expected is not None and request is not job["request"] and (
        asset is None or asset["sha256"] != expected
    ):
        asset = representative_image(job["request"].get("content", {}))
    if asset is None or (expected is not None and expected != asset["sha256"]):
        raise HTTPException(404, "Post image unavailable")
    try:
        from PIL import Image

        try:
            data = image_bytes(
                asset["storage_uri"], asset["sha256"], os.getenv("V2_MEDIA_ROOT", "data/raw")
            )
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            raise HTTPException(404, "Post image unavailable") from exc
    except ImportError as exc:
        raise HTTPException(503, "Image preview backend unavailable") from exc
    return Response(
        data,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"},
    )
