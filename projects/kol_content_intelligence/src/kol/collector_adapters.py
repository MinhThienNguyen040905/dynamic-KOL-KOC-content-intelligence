"""Map actual collector output to V2; a discovered URL is not a downloaded asset."""

from kol.models import Event
from kol.multimodal import ContentRecord, MediaAsset, PreparationRequest


def youtube_preparation(event: Event, snippet: dict) -> PreparationRequest:
    if event.source != "youtube" or event.event_type != "content":
        raise ValueError("YouTube adapter requires a YouTube content event")
    video_id = f"video:{event.source_id}"
    media = [
        MediaAsset(
            media_id=video_id,
            kind="video",
            source_uri=event.payload["url"],
            status="pending",
            reason="audio_access_not_verified",
        )
    ]
    thumbnails = snippet.get("thumbnails", {})
    for quality in ("maxres", "standard", "high", "medium", "default"):
        image = thumbnails.get(quality, {})
        if image.get("url"):
            media.append(
                MediaAsset(
                    media_id=f"thumbnail:{event.source_id}",
                    kind="image",
                    role="thumbnail",
                    parent_media_id=video_id,
                    source_uri=image["url"],
                    status="pending",
                    reason="not_downloaded",
                )
            )
            break
    return PreparationRequest(
        content=ContentRecord(
            source="youtube",
            source_id=event.source_id,
            creator_id=event.creator_id,
            source_revision=event.event_id,
            content_type="video",
            published_at=event.event_time,
            observed_at=event.observed_at,
            title=event.payload["title"],
            description=event.payload["description"],
            url=event.payload["url"],
            media=media,
        )
    )
