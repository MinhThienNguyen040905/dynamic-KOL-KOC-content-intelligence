"""Collect a bounded YouTube text pilot for human taxonomy exploration."""

import argparse
import hashlib
import json
import os
import time
from collections import Counter
from pathlib import Path

import httpx

from kol.collector_adapters import youtube_preparation
from kol.models import Event, utcnow


class CollectionError(RuntimeError):
    pass


def youtube_api_key(env_file=Path(".env")):
    """Process environment takes precedence; read only the pilot key from local .env."""
    if "YOUTUBE_API_KEY" in os.environ:
        return os.environ["YOUTUBE_API_KEY"].strip()
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            name, separator, value = line.strip().partition("=")
            if separator and name.strip() == "YOUTUBE_API_KEY":
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                    value = value[1:-1]
                return value.strip()
    return ""


def api_get(client, resource, **params):
    """Bound retries and keep URLs/API keys out of user-facing exceptions."""
    for attempt in range(3):
        try:
            response = client.get(resource, params=params)
        except httpx.TransportError:
            if attempt == 2:
                raise CollectionError("YouTube connection failed after 3 attempts") from None
        else:
            if response.is_success:
                return response.json()
            if response.status_code != 429 and response.status_code < 500:
                raise CollectionError(f"YouTube rejected {resource}: HTTP {response.status_code}")
            if attempt == 2:
                raise CollectionError(f"YouTube unavailable: HTTP {response.status_code}")
        time.sleep(2**attempt)


def collect_channel(client, channel, limit, run_id, media_requests=None):
    selector = {"forHandle": channel} if channel.startswith("@") else {"id": channel}
    result = api_get(client, "channels", part="contentDetails,snippet", **selector)
    if not result.get("items"):
        raise CollectionError(f"Channel not found: {channel}")
    info = result["items"][0]
    playlist = info["contentDetails"]["relatedPlaylists"]["uploads"]
    events, seen, unavailable = [], set(), []
    token = None
    while len(seen) < limit:
        params = {"part": "contentDetails", "playlistId": playlist, "maxResults": min(50, limit)}
        if token:
            params["pageToken"] = token
        page = api_get(client, "playlistItems", **params)
        ids = []
        for item in page.get("items", []):
            video_id = item["contentDetails"]["videoId"]
            if video_id not in seen and len(seen) < limit:
                seen.add(video_id)
                ids.append(video_id)
        if ids:
            videos = api_get(client, "videos", part="snippet", id=",".join(ids))
            returned = {video["id"]: video for video in videos.get("items", [])}
            observed = utcnow()
            for video_id in ids:
                video = returned.get(video_id)
                if not video:
                    unavailable.append(video_id)
                    continue
                snippet = video["snippet"]
                events.append(
                    Event.create(
                        event_type="content",
                        source="youtube",
                        source_id=video_id,
                        creator_id=snippet["channelId"],
                        event_time=snippet["publishedAt"],
                        observed_at=observed,
                        run_id=run_id,
                        mode="live",
                        payload={
                            "title": snippet["title"],
                            "description": snippet.get("description", ""),
                            "url": f"https://www.youtube.com/watch?v={video_id}",
                        },
                    )
                )
                if media_requests is not None:
                    media_requests.append(youtube_preparation(events[-1], snippet))
        next_token = page.get("nextPageToken")
        if not next_token:
            break
        if next_token == token or (not ids and page.get("items")):
            raise CollectionError("Uploads pagination made no progress")
        token = next_token
    return events, {
        "channel_id": info["id"],
        "title": info["snippet"]["title"],
        "requested": channel,
        "selected_uploads": len(seen),
        "collected": len(events),
        "unavailable_video_ids": unavailable,
    }


def write_pilot(output, events, channels, limit, media_requests=None):
    """Exclusive directory prevents replacing a previous survey or its annotations."""
    unique = {event.event_id: event for event in events}
    events = list(unique.values())
    if not events:
        raise CollectionError("No accessible videos; no pilot files were written")
    multimodal_data = None
    if media_requests is not None:
        requests = {request.content.content_key: request for request in media_requests}
        if {
            (r.content.source, r.content.source_id, r.content.source_revision)
            for r in requests.values()
        } != {(event.source, event.source_id, event.event_id) for event in events}:
            raise ValueError("V2 requests must match collected content revisions")
        multimodal_data = "".join(
            request.model_dump_json() + "\n" for request in requests.values()
        ).encode("utf-8")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    content = "".join(event.model_dump_json() + "\n" for event in events).encode("utf-8")
    (output / "content.jsonl").write_bytes(content)
    annotations = [
        {
            "event_id": event.event_id,
            "source_id": event.source_id,
            "creator_id": event.creator_id,
            "title": event.payload["title"],
            "description": event.payload["description"],
            "url": event.payload["url"],
            "taxonomy_version": None,
            "topic_paths": [],
            "status": "unlabeled",
            "annotator": "",
            "notes": "",
        }
        for event in events
    ]
    (output / "annotations.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in annotations), encoding="utf-8"
    )
    manifest = {
        "schema_version": "pilot-1",
        "collected_at": utcnow().isoformat(),
        "source": "youtube_data_api_v3",
        "selection": "first uploads playlist items; bounded per channel; not a random sample",
        "limit_per_channel": limit,
        "channels": channels,
        "events": len(events),
        "sha256": hashlib.sha256(content).hexdigest(),
        "counts_by_creator": dict(Counter(event.creator_id for event in events)),
        "missing_descriptions": sum(not event.payload["description"].strip() for event in events),
        "published_from": min(event.event_time for event in events).isoformat(),
        "published_until": max(event.event_time for event in events).isoformat(),
        "taxonomy_status": "not_validated",
        "labels": "unlabeled; human survey required",
    }
    if multimodal_data is not None:
        (output / "multimodal.jsonl").write_bytes(multimodal_data)
        manifest["multimodal"] = {
            "file": "multimodal.jsonl",
            "schema_version": "2",
            "records": len(requests),
            "sha256": hashlib.sha256(multimodal_data).hexdigest(),
            "media_status": "references_only; no download/STT/OCR performed",
        }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", action="append", required=True, help="Channel ID or @handle")
    parser.add_argument("--limit-per-channel", type=int, default=50)
    parser.add_argument("--output", type=Path, required=True, help="New directory under data/raw/")
    args = parser.parse_args()
    if not 1 <= args.limit_per_channel <= 200:
        parser.error("--limit-per-channel must be between 1 and 200")
    if any(not c.startswith(("@", "UC")) or "/" in c for c in args.channel):
        parser.error("Use a channel ID (UC...) or @handle, not a URL")
    key = youtube_api_key()
    if not key:
        parser.error("Set YOUTUBE_API_KEY in the process environment or local .env")
    if args.output.exists():
        parser.error("Output directory already exists; choose a new pilot directory")
    events, channels, media_requests = [], [], []
    run_id = "pilot-" + utcnow().strftime("%Y%m%dT%H%M%S%fZ")
    try:
        with httpx.Client(
            base_url="https://www.googleapis.com/youtube/v3/", params={"key": key}, timeout=30
        ) as client:
            for channel in dict.fromkeys(args.channel):
                collected, info = collect_channel(
                    client, channel, args.limit_per_channel, run_id, media_requests
                )
                events.extend(collected)
                channels.append(info)
        manifest = write_pilot(
            args.output, events, channels, args.limit_per_channel, media_requests
        )
    except (CollectionError, OSError) as exc:
        parser.exit(1, f"Pilot collection failed: {exc}\n")
    print(f"Collected {manifest['events']} videos into {args.output}; labels remain unassigned")


if __name__ == "__main__":
    main()
