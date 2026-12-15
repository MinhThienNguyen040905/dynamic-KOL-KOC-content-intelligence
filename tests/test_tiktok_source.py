import json

import httpx
import pytest

from kol.drive_import import adapt
from kol.tiktok_source import SourceError, embedded_items, item_job, media_uri, read_embed

URL = "https://www.tiktok.com/@example"


@pytest.mark.parametrize(
    "uri",
    [
        "http://v16.tiktokcdn.com/x",
        "https://127.0.0.1/x",
        "https://tiktokcdn.com.evil.test/x",
        "https://user:password@v16.tiktokcdn.com/x",
    ],
)
def test_media_urls_cannot_target_other_hosts_or_forward_credentials(uri):
    assert media_uri(uri) == ""


def embed(items=None, private=False, handle="example"):
    data = {
        "source": {
            "data": {
                "/embed/@example": {
                    "userInfo": {"uniqueId": handle, "privateAccount": private},
                    "videoList": items
                    if items is not None
                    else [{"id": "123", "authorUniqueId": "example"}],
                }
            }
        }
    }
    return (
        '<script id="__FRONTITY_CONNECT_STATE__" type="application/json">'
        + json.dumps(data)
        + "</script>"
    )


def item():
    return {
        "id": "123",
        "desc": "A real source caption",
        "createTime": 1797283348,
        "author": {"secUid": "source-secuid", "uniqueId": "example", "id": "source-native-id"},
        "video": {
            "duration": 10,
            "playAddr": "https://v16.tiktokcdn.com/video.mp4?token=one",
            "originCover": "https://p16.tiktokcdn.com/cover.jpg?token=one",
        },
    }


def test_embed_is_bounded_deduplicated_and_author_bound():
    data = [{"id": str(i), "authorUniqueId": "example"} for i in range(20)]
    assert len(embedded_items(embed(data), URL)[1]) == 10
    assert embedded_items(embed([data[0], data[0]]), URL)[1] == ["0"]
    with pytest.raises(SourceError, match="source_private"):
        embedded_items(embed(private=True), URL)
    with pytest.raises(SourceError, match="source_identity_mismatch"):
        embedded_items(embed(handle="other"), URL)
    with pytest.raises(SourceError, match="source_identity_mismatch"):
        embedded_items(embed([{"id": "123", "authorUniqueId": "other"}]), URL)


def test_browser_metadata_maps_to_v2_without_expiring_url_revision_churn():
    first = item_job(item(), URL, "123")
    request = adapt(first["record"])
    assert request.content.published_at.isoformat() == "2026-12-14T21:22:28+00:00"
    assert request.content.creator_id == "source-secuid"
    assert (
        len(request.content.media) == 2
        and request.content.media[1].parent_media_id == request.content.media[0].media_id
    )
    updated = item()
    updated["video"]["playAddr"] = "https://v16.tiktokcdn.com/video.mp4?token=two"
    assert (
        item_job(updated, URL, "123")["record"]["source_revision"]
        == first["record"]["source_revision"]
    )
    updated["desc"] = "Edited source caption"
    assert (
        item_job(updated, URL, "123")["record"]["source_revision"]
        != first["record"]["source_revision"]
    )


@pytest.mark.parametrize("stamp", [None, "unknown", False])
def test_missing_source_timestamp_is_not_inferred_from_video_id(stamp):
    data = item()
    data["createTime"] = stamp
    record = item_job(data, URL, "123")["record"]
    assert record["published_at"] is None
    with pytest.raises(ValueError):
        adapt(record)


def test_wrong_author_or_video_is_rejected():
    data = item()
    data["author"]["uniqueId"] = "other"
    with pytest.raises(SourceError, match="source_identity_mismatch"):
        item_job(data, URL, "123")
    with pytest.raises(SourceError, match="source_identity_mismatch"):
        item_job(item(), URL, "999")


def test_rate_limit_is_not_retried_or_sent_to_browser(monkeypatch):
    from contextlib import contextmanager

    calls = []

    @contextmanager
    def response(*args, **kwargs):
        calls.append(args)
        yield httpx.Response(
            429, request=httpx.Request("GET", "https://www.tiktok.com/embed/@example")
        )

    monkeypatch.setattr(httpx, "stream", response)
    with pytest.raises(SourceError, match="source_rate_limited"):
        read_embed(URL)
    assert len(calls) == 1


@pytest.mark.parametrize("scenario", ["ok", "oversize", "forbidden"])
def test_cdn_download_uses_live_session_and_never_marks_failed_bytes_ready(
    tmp_path, monkeypatch, scenario
):
    import hashlib
    import sys
    from types import ModuleType, SimpleNamespace

    from kol.tiktok_source import BrowserDetails

    modules = {
        name: ModuleType(name)
        for name in [
            "se363_crawler",
            "se363_crawler.media",
            "se363_crawler.media_policy",
            "se363_crawler.runtime",
        ]
    }
    modules["se363_crawler"].__path__ = []
    modules["se363_crawler.media"].check_local_video = lambda *args: None

    def mark(asset, path):
        asset.update(status="ready", sha256=hashlib.sha256(path.read_bytes()).hexdigest())

    modules["se363_crawler.media"].mark_ready = mark

    def enforce(size, options):
        if size is not None and int(size) > options["max_bytes"]:
            raise ValueError("size budget")

    modules["se363_crawler.media_policy"].enforce_size = enforce
    modules["se363_crawler.runtime"].check = lambda options: None
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    real_client = httpx.Client
    seen = []

    def handler(request):
        seen.append(request)
        assert request.headers["User-Agent"] == "Browser-UA"
        assert request.headers["Referer"] == "https://www.tiktok.com/"
        assert request.headers["Cookie"] == "public=ephemeral"
        return httpx.Response(
            403 if scenario == "forbidden" else 200,
            headers={"content-type": "video/mp4"},
            content=b"video-bytes",
        )

    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    browser = BrowserDetails({})
    browser.page = SimpleNamespace(evaluate=lambda script: "Browser-UA")
    browser.context = SimpleNamespace(
        cookies=lambda urls: [
            {"name": "public", "value": "ephemeral", "domain": ".tiktokcdn.com", "path": "/"}
        ]
    )
    asset = {"media_id": "video", "source_uri": "https://v16.tiktokcdn.com/x", "status": "pending"}
    if scenario == "ok":
        browser.download(asset, tmp_path, {"timeout": 1, "max_bytes": 20})
        assert (
            asset["status"] == "ready" and (tmp_path / "video.mp4").read_bytes() == b"video-bytes"
        )
    else:
        with pytest.raises((ValueError, SourceError)):
            browser.download(
                asset, tmp_path, {"timeout": 1, "max_bytes": 2 if scenario == "oversize" else 20}
            )
        assert asset["status"] == "pending" and not (tmp_path / "video.mp4").exists()
    assert not (tmp_path / "video.mp4.part").exists() and len(seen) == 1


@pytest.mark.parametrize("changed", [False, True])
@pytest.mark.parametrize("archived", [False, True])
def test_runtime_resume_refreshes_only_urls_and_always_restores_external_hooks(
    tmp_path, monkeypatch, changed, archived
):
    import sys
    from contextlib import nullcontext
    from types import ModuleType

    from kol import crawler_runtime, media_guard, tiktok_source

    if archived:
        monkeypatch.setattr(media_guard, "media_use", nullcontext)
        raw = tmp_path / "raw"
        raw.mkdir()
        archive = tmp_path / "archive"
        archive.mkdir()
        target = archive / "old.mp4"
        target.write_bytes(b"previous video")
        monkeypatch.setenv("V2_MEDIA_ROOT", str(raw))
        monkeypatch.setenv("MEDIA_ARCHIVE_ROOT", str(archive))
        monkeypatch.delenv("MEDIA_PATH_MAP_FILE", raising=False)
        previous = {"storage_uri": (raw / "old.mp4").as_uri()}

    parent = ModuleType("se363_crawler")
    parent.__path__ = []
    modules = {
        n: ModuleType("se363_crawler." + n)
        for n in ["cli", "bulk", "discovery", "media", "storage", "history"]
    }
    for n, m in modules.items():
        setattr(parent, n, m)
        monkeypatch.setitem(sys.modules, "se363_crawler." + n, m)
    monkeypatch.setitem(sys.modules, "se363_crawler", parent)
    events = []

    def original_ready(*args):
        if archived:
            asset = args[0] if len(args) == 2 else args[2]["media"][0]
            assert asset["storage_uri"] == target.as_uri()
        return True

    modules["bulk"].media_file_ready = original_ready
    modules["history"].History = type("History", (), {"ready": original_ready})
    record = item_job(item(), URL, "123")["record"]
    record["media"][0].update(status="failed", source_uri="https://v16.tiktokcdn.com/expired")

    def download(record, run, plans, options):
        events.append("download")
        assert record["media"][0]["source_uri"] == item()["video"]["playAddr"]

    def original_jobs(*args):
        return iter(())

    def original_direct(*args):
        return None

    modules["discovery"].video_jobs = original_jobs
    modules["media"].download_direct = original_direct
    modules["bulk"].download_media = download
    modules["storage"].redact = lambda x: x
    modules["storage"].write_json = lambda *args: events.append("provenance")

    def cli():
        if archived:
            assert modules["bulk"].media_file_ready(previous)
            assert modules["history"].History().ready(tmp_path, {"media": [previous]})
            assert previous["storage_uri"] == (raw / "old.mp4").as_uri()
        return modules["bulk"].download_media(record, tmp_path, {}, {})

    modules["cli"].main = cli

    class Reader:
        def __init__(self, options):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            events.append("closed")

        def read(self, url):
            data = item()
            if changed:
                data["desc"] = "New revision"
            return data

    monkeypatch.setattr(tiktok_source, "BrowserDetails", Reader)
    if changed:
        with pytest.raises(SourceError, match="source_revision_changed"):
            crawler_runtime.main()
        assert events == ["closed"]
    else:
        crawler_runtime.main()
        assert events == ["provenance", "download", "closed"]
    assert modules["discovery"].video_jobs is original_jobs
    assert modules["media"].download_direct is original_direct
    assert modules["bulk"].download_media is download
    assert modules["bulk"].media_file_ready is original_ready
    assert modules["history"].History.ready is original_ready
