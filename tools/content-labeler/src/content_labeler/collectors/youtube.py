import httpx
from kol.pilot import CollectionError, collect_channel


def collect_youtube(source, settings, run_id):
    if not settings.youtube_api_key:
        raise CollectionError("Configure YOUTUBE_API_KEY in the tool or repository .env")
    requests = []
    with httpx.Client(
        base_url="https://www.googleapis.com/youtube/v3/",
        params={"key": settings.youtube_api_key},
        timeout=30,
    ) as client:
        events, channel = collect_channel(
            client, source.target, source.limit, run_id, media_requests=requests
        )
    return requests, {"platform": "youtube", **channel, "raw_event_count": len(events)}
