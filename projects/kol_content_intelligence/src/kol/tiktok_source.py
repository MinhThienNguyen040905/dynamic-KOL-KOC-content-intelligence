"""Bounded public TikTok embed discovery and ordinary browser detail reading.

No challenge solver, stealth browser, browser-cookie extraction or timestamp from IDs.
"""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from kol.multimodal import digest
from kol.source_profiles import profile_url

PROVIDER = "tiktok-public-embed-browser-v1"


def media_uri(value):
    if not isinstance(value, str):
        return ""
    parsed = urlsplit(value)
    host = parsed.hostname or ""
    domains = (
        "tiktok.com",
        "tiktokcdn.com",
        "tiktokcdn-us.com",
        "tiktokcdn-eu.com",
        "tiktokv.com",
        "byteoversea.com",
        "ibytedtos.com",
        "muscdn.com",
    )
    if (
        parsed.scheme != "https"
        or parsed.username
        or parsed.password
        or parsed.port not in (None, 443)
        or not any(host == d or host.endswith("." + d) for d in domains)
    ):
        return ""
    return value


class SourceError(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def embedded_items(html, url):
    source, canonical = profile_url(url)
    if source != "tiktok":
        raise ValueError("Expected a TikTok account")
    handle = canonical.rsplit("@", 1)[1]
    match = re.search(
        r'<script[^>]*id=["\']__FRONTITY_CONNECT_STATE__["\'][^>]*>(.*?)</script>', html, re.S
    )
    if not match:
        raise SourceError(
            "source_access_required" if 'id="cs"' in html else "source_feed_unavailable"
        )
    try:
        data = json.loads(match[1])["source"]["data"]["/embed/@" + handle]
        user = data["userInfo"]
        if user.get("privateAccount"):
            raise SourceError("source_private")
        if user.get("uniqueId", "").casefold() != handle.casefold():
            raise SourceError("source_identity_mismatch")
        if not isinstance(data.get("videoList"), list):
            raise SourceError("source_parse_error")
        items, seen = [], set()
        for item in data["videoList"][:10]:
            sid = str(item.get("id", ""))
            if not sid.isdigit() or item.get("authorUniqueId", "").casefold() != handle.casefold():
                raise SourceError("source_identity_mismatch")
            if sid not in seen and not item.get("privateItem"):
                items.append(sid)
                seen.add(sid)
        return canonical, items
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise SourceError("source_parse_error") from exc


def read_embed(url):
    _, canonical = profile_url(url)
    address = "https://www.tiktok.com/embed/@" + canonical.rsplit("@", 1)[1]
    try:
        with httpx.stream(
            "GET", address, timeout=20, trust_env=False, headers={"User-Agent": "Mozilla/5.0"}
        ) as response:
            if response.status_code == 429:
                raise SourceError("source_rate_limited")
            if response.status_code in (401, 403):
                raise SourceError("source_access_required")
            response.raise_for_status()
            data = bytearray()
            for chunk in response.iter_bytes():
                data.extend(chunk)
                if len(data) > 4_000_000:
                    raise SourceError("source_response_too_large")
        return embedded_items(data.decode("utf-8"), canonical)
    except httpx.HTTPError as exc:
        raise SourceError("source_network_error") from exc


def item_job(item, url, sid):
    """Only source-provided createTime; missing time/author stays null for quarantine."""
    _, canonical = profile_url(url)
    author = item.get("author") or {}
    if not isinstance(author, dict):
        raise SourceError("source_parse_error")
    if (
        str(item.get("id")) != sid
        or author.get("uniqueId", "").casefold() != canonical.rsplit("@", 1)[1].casefold()
    ):
        raise SourceError("source_identity_mismatch")
    if not isinstance(item.get("video"), dict):
        raise SourceError("source_video_unavailable")
    video_data = item["video"]
    video_id = digest([PROVIDER, sid, "video"])[:32]
    media = []
    for role, kind, uri in [
        ("attachment", "video", video_data.get("playAddr")),
        ("thumbnail", "image", video_data.get("originCover") or video_data.get("cover")),
    ]:
        uri = media_uri(uri)
        asset = {
            "media_id": video_id if role == "attachment" else digest([PROVIDER, sid, "cover"])[:32],
            "kind": kind,
            "role": role,
            "source_uri": uri,
            "status": "pending" if uri else "unavailable",
            "reason": "not_downloaded" if uri else "source_uri_missing",
        }
        if role == "attachment":
            asset["position"] = 0
            duration = video_data.get("duration")
            if (
                isinstance(duration, (int, float))
                and not isinstance(duration, bool)
                and duration > 0
            ):
                asset["duration_seconds"] = duration
        else:
            asset["parent_media_id"] = video_id
        media.append(asset)
    stamp = item.get("createTime")
    published = None
    if isinstance(stamp, (int, str)) and not isinstance(stamp, bool) and str(stamp).isdigit():
        try:
            published = (
                datetime.fromtimestamp(int(stamp), timezone.utc).isoformat().replace("+00:00", "Z")
            )
        except (ValueError, OverflowError, OSError):
            pass
    record = {
        "schema_version": "2",
        "source": "tiktok",
        "source_id": sid,
        "creator_id": author.get("secUid") or author.get("id") or None,
        "published_at": published,
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "url": canonical + "/video/" + sid,
        "data_origin": "collected",
        "content_type": "video",
        "title": "",
        "description": "",
        "caption": item.get("desc") or "",
        "text": "",
        "media": media,
    }
    record["source_revision"] = digest(
        {k: v for k, v in record.items() if k not in ("observed_at", "media")}
        | {"media_ids": [m["media_id"] for m in media]}
    )
    return {
        "url": record["url"],
        "record": record,
        "raw": {"provider": PROVIDER, "profile_url": canonical, "item": item},
        "plans": {},
    }


class BrowserDetails:
    def __init__(self, options):
        self.options = options

    def __enter__(self):
        from playwright.sync_api import sync_playwright

        self.runtime = sync_playwright().start()
        try:
            self.browser = self.runtime.chromium.launch(headless=True)
            self.context = self.browser.new_context()
            if self.options.get("cookies"):
                from http.cookiejar import MozillaCookieJar

                path = Path(self.options["cookies"]).resolve()
                if not path.is_relative_to(Path("/data/collector-auth")):
                    raise SourceError("source_cookie_path_invalid")
                jar = MozillaCookieJar(str(path))
                jar.load(ignore_discard=True)
                cookies = [
                    {
                        "name": c.name,
                        "value": c.value,
                        "domain": c.domain,
                        "path": c.path or "/",
                        "secure": c.secure,
                    }
                    for c in jar
                    if c.domain.lstrip(".") in ("tiktok.com", "www.tiktok.com")
                ]
                self.context.add_cookies(cookies)
            self.page = self.context.new_page()
            self.page.route(
                "**/*",
                lambda route: route.abort()
                if route.request.resource_type in ("image", "media", "font")
                else route.continue_(),
            )
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def read(self, url):
        from playwright.sync_api import TimeoutError as BrowserTimeout

        try:
            response = self.page.goto(url, wait_until="domcontentloaded", timeout=30000)
            if response and response.status == 429:
                raise SourceError("source_rate_limited")
            if self.page.url != url and self.page.url.split("?", 1)[0] != url:
                raise SourceError("source_access_required")
            script = self.page.locator("script#__UNIVERSAL_DATA_FOR_REHYDRATION__")
            script.wait_for(state="attached", timeout=12000)
            text = script.inner_text()
            if len(text.encode()) > 4_000_000:
                raise SourceError("source_response_too_large")
            detail = json.loads(text)["__DEFAULT_SCOPE__"]["webapp.video-detail"]
            if detail.get("statusCode") not in (None, 0):
                raise SourceError("source_video_unavailable")
            item = detail["itemInfo"]["itemStruct"]
            self.last_url = url
            return item
        except BrowserTimeout as exc:
            raise SourceError("source_access_required") from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise SourceError("source_parse_error") from exc

    def download(self, item, directory, options):
        """Stream CDN bytes with this public browsing session; never persist cookies."""
        from se363_crawler.media import check_local_video, mark_ready
        from se363_crawler.media_policy import enforce_size
        from se363_crawler.runtime import check

        uri = media_uri(item["source_uri"])
        if not uri:
            raise SourceError("source_media_host_invalid")
        cookies = httpx.Cookies()
        for cookie in self.context.cookies([uri]):
            cookies.set(
                cookie["name"], cookie["value"], domain=cookie["domain"], path=cookie["path"]
            )
        headers = {
            "User-Agent": self.page.evaluate("navigator.userAgent"),
            "Referer": "https://www.tiktok.com/",
        }
        target = Path(directory) / (item["media_id"] + ".mp4")
        partial = target.with_suffix(".mp4.part")
        try:
            with httpx.Client(
                headers=headers, cookies=cookies, timeout=options["timeout"], trust_env=False
            ) as client:
                for _ in range(4):
                    with client.stream("GET", uri) as response:
                        if response.is_redirect:
                            from urllib.parse import urljoin

                            uri = media_uri(urljoin(uri, response.headers.get("location", "")))
                            if not uri:
                                raise SourceError("source_media_host_invalid")
                            continue
                        if response.status_code == 429:
                            raise SourceError("source_rate_limited")
                        if response.status_code in (401, 403):
                            raise SourceError("source_media_access_required")
                        response.raise_for_status()
                        if response.headers.get("content-type", "").split(";")[0] not in (
                            "video/mp4",
                            "application/octet-stream",
                        ):
                            raise SourceError("source_media_content_type")
                        expected = response.headers.get("content-length")
                        enforce_size(expected, options)
                        size = 0
                        with partial.open("wb") as stream:
                            for chunk in response.iter_bytes(1024 * 1024):
                                check(options)
                                size += len(chunk)
                                enforce_size(size, options)
                                stream.write(chunk)
                        if not size or (expected is not None and size != int(expected)):
                            raise SourceError("source_media_incomplete")
                        check_local_video(item, partial, options)
                        partial.replace(target)
                        mark_ready(item, target)
                        return
                raise SourceError("source_media_redirect_limit")
        finally:
            partial.unlink(missing_ok=True)

    def __exit__(self, *args):
        try:
            if hasattr(self, "browser"):
                self.browser.close()
        finally:
            self.runtime.stop()


def jobs(url, options, embed=read_embed, reader=BrowserDetails):
    """Recent public window only; do not claim pagination/full historical coverage."""
    from se363_crawler.collectors import CollectionError
    from se363_crawler.runtime import check
    from se363_crawler.storage import write_json

    report = {
        "provider": PROVIDER,
        "window_limit": 10,
        "discovered": 0,
        "metadata_ready": 0,
        "coverage": "recent_public_embed_window",
        "issue_code": None,
    }
    path = Path(options.get("output_root") or "data/raw") / options["run_id"] / "source-access.json"

    def save():
        write_json(path, report)

    try:
        canonical, ids = embed(url)
        report["discovered"] = len(ids)
        save()
        with reader(options) as details:
            for sid in ids[: options["limit_per_source"]]:
                check(options)
                job = item_job(details.read(canonical + "/video/" + sid), canonical, sid)
                report["metadata_ready"] += 1
                save()
                yield job
    except SourceError as exc:
        report["issue_code"] = exc.code
        save()
        raise CollectionError(exc.code) from None
