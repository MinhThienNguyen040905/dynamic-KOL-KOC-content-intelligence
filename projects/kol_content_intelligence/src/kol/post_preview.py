"""Representative post images from verified local media; never fetch a source URL."""

import os
import re

from fastapi import HTTPException
from fastapi.responses import Response

from kol.media_io import image_bytes


def representative_image(content):
    assets = [
        asset
        for asset in content.get("media", [])
        if asset.get("kind") == "image"
        and asset.get("status") == "ready"
        and asset.get("role", "attachment") in ("thumbnail", "attachment")
        and (asset.get("storage_uri") or "").startswith("file:")
        and re.fullmatch(r"[a-f0-9]{64}", asset.get("sha256") or "")
    ]
    return min(
        assets,
        key=lambda asset: (asset.get("role") != "thumbnail", asset.get("position", 0)),
        default=None,
    )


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
