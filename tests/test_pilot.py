import hashlib
import json
from pathlib import Path

import httpx
import pytest

from kol.pilot import CollectionError, api_get, collect_channel, write_pilot
from kol.replay import read_events


def mock_client(handler):
    return httpx.Client(
        base_url="https://www.googleapis.com/youtube/v3/",
        params={"key": "private-test-key"},
        transport=httpx.MockTransport(handler),
    )


def test_pagination_missing_video_and_replay_roundtrip(tmp_path):
    pages = []

    def respond(request):
        params = request.url.params
        assert params["key"] == "private-test-key"
        resource = request.url.path.rsplit("/", 1)[-1]
        if resource == "channels":
            assert params["forHandle"] == "@example"
            body = {
                "items": [
                    {
                        "id": "UCexample",
                        "snippet": {"title": "Example"},
                        "contentDetails": {"relatedPlaylists": {"uploads": "UUexample"}},
                    }
                ]
            }
        elif resource == "playlistItems":
            token = params.get("pageToken")
            pages.append(token)
            ids = ["one", "missing"] if token is None else ["two", "three"]
            body = {"items": [{"contentDetails": {"videoId": i}} for i in ids]}
            if token is None:
                body["nextPageToken"] = "page2"
        else:
            body = {
                "items": [
                    {
                        "id": i,
                        "snippet": {
                            "channelId": "UCexample",
                            "title": "Tiêu đề",
                            "description": "",
                            "publishedAt": "2026-11-25T00:00:00Z",
                        },
                    }
                    for i in params["id"].split(",")
                    if i != "missing"
                ]
            }
        return httpx.Response(200, json=body)

    media_requests = []
    with mock_client(respond) as client:
        events, channel = collect_channel(client, "@example", 3, "pilot-test", media_requests)
    assert pages == [None, "page2"]
    assert [event.source_id for event in events] == ["one", "two"]
    assert channel["unavailable_video_ids"] == ["missing"]
    output = tmp_path / "pilot"
    manifest = write_pilot(output, events + events, [channel], 3, media_requests)
    assert manifest["events"] == 2
    assert manifest["missing_descriptions"] == 2
    assert manifest["multimodal"]["records"] == 2
    sidecar = output / "multimodal.jsonl"
    assert manifest["multimodal"]["sha256"] == hashlib.sha256(sidecar.read_bytes()).hexdigest()
    assert media_requests[0].content.source_revision == events[0].event_id
    content = output / "content.jsonl"
    assert manifest["sha256"] == hashlib.sha256(content.read_bytes()).hexdigest()
    replayed = list(read_events(content, "replayed"))
    assert [e.event_id for e in replayed] == [e.event_id for e in events]
    assert all(e.mode == "replay" for e in replayed)
    rows = [
        json.loads(line)
        for line in (output / "annotations.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert all(row["status"] == "unlabeled" and row["taxonomy_version"] is None for row in rows)
    with pytest.raises(FileExistsError):
        write_pilot(output, events, [channel], 3)


def test_quota_error_does_not_retry_or_leak_key():
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(403, json={"error": {"message": "private-test-key"}})

    with mock_client(respond) as client, pytest.raises(CollectionError) as error:
        api_get(client, "channels", id="UCexample")
    assert "private-test-key" not in str(error.value)
    assert len(calls) == 1


def test_transient_errors_have_bounded_retry(monkeypatch):
    calls, delays = [], []
    monkeypatch.setattr("kol.pilot.time.sleep", delays.append)

    def respond(request):
        calls.append(request)
        return httpx.Response(503)

    with mock_client(respond) as client, pytest.raises(CollectionError):
        api_get(client, "channels", id="UCexample")
    assert len(calls) == 3
    assert delays == [1, 2]


def test_empty_pilot_writes_nothing(tmp_path):
    output = tmp_path / "empty"
    with pytest.raises(CollectionError):
        write_pilot(output, [], [], 50)
    assert not output.exists()


def test_misaligned_v2_sidecar_is_rejected_before_writing(tmp_path):
    from kol.collector_adapters import youtube_preparation
    from kol.models import Event

    event = next(read_events(Path(__file__).parents[1] / "data/samples/demo.jsonl", "sidecar"))
    values = event.model_dump(exclude={"event_id"})
    values["source"] = "youtube"
    event = Event.create(**values)
    request = youtube_preparation(event, {})
    request.content.source_revision = "wrong-revision"
    output = tmp_path / "invalid-sidecar"
    with pytest.raises(ValueError, match="revisions"):
        write_pilot(output, [event], [], 1, [request])
    assert not output.exists()
