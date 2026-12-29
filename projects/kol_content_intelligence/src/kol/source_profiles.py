"""Bounded public-profile evidence. No name-only links, login or arbitrary web crawling."""

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import httpx

AVATAR_DOMAINS = {
    "tiktok": ("tiktokcdn.com", "tiktokcdn-us.com", "tiktokcdn-eu.com", "muscdn.com"),
    "youtube": ("yt3.ggpht.com", "yt3.googleusercontent.com"),
    "instagram": ("cdninstagram.com", "fbcdn.net"),
}


def public_avatar_url(source, value):
    if not isinstance(value, str) or not 0 < len(value) <= 4096:
        return None
    if any(character.isspace() or ord(character) < 32 for character in value) or "\\" in value:
        return None
    try:
        url = urlsplit(value)
        host = url.hostname or ""
        if url.scheme != "https" or url.username or url.password or url.port or not url.path:
            return None
    except ValueError:
        return None
    if any(
        host == domain or host.endswith("." + domain) for domain in AVATAR_DOMAINS.get(source, ())
    ):
        return value
    return None


def profile_url(value):
    p = urlsplit(value.strip())
    if p.scheme not in ("http", "https") or p.username or p.password or p.port:
        raise ValueError("Use a public social profile URL without credentials or port")
    host = (p.hostname or "").lower()
    domains = {
        "youtube.com": "youtube",
        "www.youtube.com": "youtube",
        "m.youtube.com": "youtube",
        "tiktok.com": "tiktok",
        "www.tiktok.com": "tiktok",
        "m.tiktok.com": "tiktok",
        "instagram.com": "instagram",
        "www.instagram.com": "instagram",
        "facebook.com": "facebook",
        "www.facebook.com": "facebook",
        "m.facebook.com": "facebook",
    }
    source = domains.get(host)
    path = unquote(p.path).rstrip("/")
    if not source or len(value) > 500 or any(c in path for c in ("\\", "\x00", "\r", "\n")):
        raise ValueError("Unsupported profile URL")
    if source == "youtube":
        valid = re.fullmatch(r"/(?:@[\w.%-]+|(?:channel|c|user)/[\w.-]+)", path)
    elif source == "tiktok":
        valid = re.fullmatch(r"/@[\w.-]+", path)
    elif source == "instagram":
        valid = re.fullmatch(r"/[\w.]+", path) and path not in (
            "/p",
            "/reel",
            "/reels",
            "/accounts",
            "/explore",
            "/direct",
            "/stories",
        )
    else:
        valid = re.fullmatch(r"/[\w.-]+", path) and path not in (
            "/watch",
            "/reel",
            "/reels",
            "/login",
            "/groups",
            "/share",
            "/photo.php",
        )
        if path == "/profile.php":
            ids = parse_qs(p.query).get("id", [])
            if len(ids) != 1 or not ids[0].isdigit():
                raise ValueError("Facebook profile requires its numeric id")
            path += "?id=" + ids[0]
    if not valid:
        raise ValueError("Enter an account/channel URL, not a post or video")
    return source, "https://www." + source + ".com" + path


def social_links(text):
    result = set()
    for url in re.findall(r"https?://[^\s<>\"']+", text or ""):
        try:
            result.add(profile_url(url.rstrip(".,);]"))[1])
        except ValueError:
            pass
    return sorted(result)[:20]


def public_html(url):
    """Social hosts only; revalidate every redirect and bound the response."""
    with httpx.Client(timeout=20, trust_env=False, follow_redirects=False) as client:
        for _ in range(4):
            with client.stream("GET", url, headers={"User-Agent": "Mozilla/5.0"}) as r:
                if r.is_redirect:
                    from urllib.parse import urljoin

                    url = profile_url(urljoin(url, r.headers["location"]))[1]
                    continue
                r.raise_for_status()
                data = bytearray()
                for chunk in r.iter_bytes():
                    data.extend(chunk)
                    if len(data) > 4_000_000:
                        raise ValueError("Profile response exceeds budget")
                return data.decode("utf-8", errors="replace")
    raise ValueError("Too many profile redirects")


def tiktok_facts(html):
    match = re.search(
        r'<script[^>]*id=["\']__UNIVERSAL_DATA_FOR_REHYDRATION__["\'][^>]*>(.*?)</script>',
        html,
        re.S,
    )
    if match:
        info = json.loads(match[1])["__DEFAULT_SCOPE__"]["webapp.user-detail"]["userInfo"]["user"]
    else:
        legacy = re.search(r'<script[^>]*id=["\']SIGI_STATE["\'][^>]*>(.*?)</script>', html, re.S)
        users = json.loads(legacy[1]).get("UserModule", {}).get("users", {}) if legacy else {}
        if len(users) != 1:
            raise ValueError("TikTok public profile metadata unavailable")
        info = next(iter(users.values()))
    external = info.get("bioLink") or {}
    external_link = external.get("link", "") if isinstance(external, dict) else str(external)
    return {
        "creator_id": info["secUid"],
        "display_name": info.get("nickname") or info["uniqueId"],
        "avatar_url": next(
            (
                avatar
                for field in ("avatarMedium", "avatarLarger", "avatarThumb")
                if (avatar := public_avatar_url("tiktok", info.get(field)))
            ),
            None,
        ),
        "aliases": ["https://www.tiktok.com/@" + info["uniqueId"]],
        "bio": (info.get("signature") or "") + " " + (external_link or ""),
    }


def browser_html(url):
    """Ordinary public-page rendering only; never solve a challenge or log in."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.route(
                "**/*",
                lambda route: route.abort()
                if route.request.resource_type in ("image", "media", "font")
                else route.continue_(),
            )
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            profile_url(page.url)
            page.wait_for_selector(
                "script#__UNIVERSAL_DATA_FOR_REHYDRATION__,script#SIGI_STATE",
                state="attached",
                timeout=15000,
            )
            return page.content()
        finally:
            browser.close()


def collect_profile(url):
    source, url = profile_url(url)
    if source == "tiktok":
        try:
            facts = tiktok_facts(public_html(url))
        except (ValueError, KeyError, httpx.HTTPError):
            facts = tiktok_facts(browser_html(url))
    elif source == "youtube":
        import yt_dlp
        from se363_crawler.collectors import QuietLogger

        with yt_dlp.YoutubeDL(
            {
                "quiet": True,
                "logger": QuietLogger(),
                "extract_flat": True,
                "lazy_playlist": True,
                "playlistend": 1,
                "socket_timeout": 20,
                "retries": 0,
                "extractor_retries": 0,
                "cachedir": False,
            }
        ) as ydl:
            info = ydl.extract_info(url, download=False)
        if not info or not info.get("channel_id"):
            raise ValueError("YouTube channel identity unavailable")
        facts = {
            "creator_id": info["channel_id"],
            "display_name": info.get("channel") or info.get("uploader") or "",
            "avatar_url": next(
                (
                    avatar
                    for image in reversed(info.get("thumbnails") or [])
                    if (avatar := public_avatar_url("youtube", image.get("url")))
                ),
                None,
            ),
            "aliases": [u for u in [info.get("channel_url"), info.get("uploader_url")] if u],
            "bio": info.get("description") or "",
        }
    elif source == "instagram":
        import instaloader

        loader = instaloader.Instaloader(quiet=True, max_connection_attempts=1, request_timeout=20)
        try:
            profile = instaloader.Profile.from_username(loader.context, urlsplit(url).path[1:])
            facts = {
                "creator_id": str(profile.userid),
                "display_name": profile.full_name or profile.username,
                "avatar_url": str(profile.profile_pic_url),
                "aliases": ["https://www.instagram.com/" + profile.username],
                "bio": profile.biography + " " + (profile.external_url or ""),
            }
        finally:
            loader.close()
    else:
        # The current Facebook collector has no dependable author ID. Never substitute
        # the feed owner for the author of a shared/group post.
        raise ValueError("Facebook profile identity is not supported by the current adapter")
    aliases = {url}
    for alias in facts["aliases"]:
        try:
            alias_source, normalized = profile_url(alias)
            if alias_source == source:
                aliases.add(normalized)
        except ValueError:
            pass
    snapshot = {
        "source": source,
        "creator_id": str(facts["creator_id"]),
        "display_name": facts["display_name"][:300],
        "url": url,
        "aliases": sorted(aliases),
        "links": social_links(facts["bio"][:32000]),
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "provider": "public-profile-v1",
        "bio": facts["bio"][:32000],
    }
    avatar = public_avatar_url(source, facts.get("avatar_url"))
    if avatar:
        snapshot["avatar_url"] = avatar
    snapshot["sha256"] = hashlib.sha256(
        json.dumps(snapshot, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    return snapshot


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    try:
        snapshot = collect_profile(args.url)
        args.output.write_text(json.dumps(snapshot, ensure_ascii=False), encoding="utf-8")
    except Exception as exc:
        # Do not persist provider body, tokens or a traceback from third-party tools.
        args.output.write_text(json.dumps({"error_type": type(exc).__name__}), encoding="utf-8")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
