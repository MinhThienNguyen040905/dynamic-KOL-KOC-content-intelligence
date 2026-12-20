"""Public social profile pools with source evidence; no credential/config mutations."""

import json
import re
import time
from urllib.parse import parse_qs, urlparse


def source_platform(url):
    try:
        parsed = urlparse(url)
        if (
            parsed.scheme != "https"
            or parsed.username
            or parsed.password
            or parsed.port not in (None, 443)
        ):
            return None
        host = (parsed.hostname or "").removeprefix("www.")
        return {
            "youtube.com": "youtube",
            "tiktok.com": "tiktok",
            "instagram.com": "instagram",
            "facebook.com": "facebook",
        }.get(host)
    except ValueError:
        return None


def valid_social(candidate):
    platform = source_platform(candidate.get("url", ""))
    if platform not in {"tiktok", "instagram", "facebook"}:
        return False
    profile, evidence = urlparse(candidate["url"]), urlparse(candidate.get("evidence_url", ""))
    if profile.query or profile.fragment or not candidate.get("evidence_title"):
        return False
    path = profile.path.rstrip("/")
    crosslink = candidate.get("evidence_kind") in {"public_cross_link", "public_reference_link"}
    valid_youtube = source_platform(evidence.geturl()) == "youtube" and (
        bool(re.fullmatch(r"/channel/UC[\w-]{20,30}", evidence.path))
        or (
            evidence.path == "/watch"
            and bool(re.fullmatch(r"[\w-]{11}", parse_qs(evidence.query).get("v", [""])[0]))
        )
    )
    if platform == "tiktok":
        return bool(
            re.fullmatch(r"/@[A-Za-z0-9_.]{2,64}", path)
            and (
                (crosslink and valid_youtube)
                or (
                    source_platform(evidence.geturl()) == platform
                    and re.fullmatch(re.escape(path) + r"/video/[0-9]+/?", evidence.path)
                )
            )
        )
    if not re.fullmatch(r"/[A-Za-z0-9_.]{2,80}", path):
        return False
    if path.lower() in {
        "/accounts",
        "/explore",
        "/login",
        "/reel",
        "/reels",
        "/watch",
        "/groups",
        "/p",
        "/share",
        "/posts",
        "/videos",
        "/stories",
        "/events",
        "/about",
        "/hashtag",
    }:
        return False
    if crosslink:
        return valid_youtube
    return (
        source_platform(evidence.geturl()) == platform
        and evidence.path.startswith(path + "/")
        and bool(re.search(r"/(posts|reel|p)/[^/]+", evidence.path))
    )


def creator_key(url):
    platform = source_platform(url)
    if not platform:
        return url
    path = urlparse(url).path.rstrip("/")
    return platform + ":" + (path if platform == "youtube" else path.lower())


def social_candidates(
    external_root, config, platforms, probe_root=None, now=None, project_history=None
):
    now = time.time() if now is None else now
    candidates, diagnostics = [], []
    configured = set()
    sources = external_root / "sources.txt"
    if "tiktok" in platforms and sources.exists():
        for line in sources.read_text(encoding="utf-8-sig").splitlines():
            if source_platform(line.strip()) == "tiktok":
                path = urlparse(line.strip()).path.rstrip("/")
                if re.fullmatch(r"/@[A-Za-z0-9_.]{2,64}", path):
                    configured.add(path)
        seen = set()
        paths = sorted((external_root / "data/raw").glob("*/content.jsonl")) + sorted(
            (external_root / ".cache/drive").glob("*/content.jsonl")
        )
        for file in paths[:200]:
            with file.open(encoding="utf-8-sig") as stream:
                for index, line in enumerate(stream):
                    if index >= 10000:
                        break
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    evidence = row.get("url") or ""
                    match = re.fullmatch(
                        r"(/@[A-Za-z0-9_.]{2,64})/video/[0-9]+/?", urlparse(evidence).path
                    )
                    if (
                        row.get("source") != "tiktok"
                        or source_platform(evidence) != "tiktok"
                        or not match
                    ):
                        continue
                    path = match[1]
                    if path not in configured or path in seen:
                        continue
                    title = next(
                        (
                            row.get(k)
                            for k in ("title", "description", "caption", "text")
                            if row.get(k)
                        ),
                        None,
                    )
                    if not title:
                        continue
                    candidates.append(
                        {
                            "url": "https://www.tiktok.com" + path,
                            "platform": "tiktok",
                            "profile_handle": path[2:],
                            "display_name": path[2:],
                            "topic": "unranked",
                            "evidence_url": evidence,
                            "evidence_title": title[:250],
                            "evidence_kind": "user_configured_and_observed_post",
                        }
                    )
                    seen.add(path)
    if project_history:
        linked = set()
        for file in sorted(project_history.glob("*/round-*/raw/*/content.jsonl"))[:200]:
            with file.open(encoding="utf-8-sig") as stream:
                for index, line in enumerate(stream):
                    if index >= 1000 or len(linked) >= 100:
                        break
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if row.get("source") != "youtube" or not row.get("url"):
                        continue
                    text = "\n".join(
                        str(row.get(k) or "") for k in ("description", "caption", "text")
                    )
                    for url in re.findall(r'https://[^\s<>"\']+', text)[:30]:
                        url = url.rstrip(".,);]")
                        platform = source_platform(url)
                        if platform not in platforms or platform == "youtube":
                            continue
                        parsed = urlparse(url)
                        canonical = "https://www." + platform + ".com" + parsed.path.rstrip("/")
                        candidate = {
                            "url": canonical,
                            "platform": platform,
                            "display_name": parsed.path.strip("/@"),
                            "topic": "unranked",
                            "evidence_url": row["url"],
                            "evidence_title": (row.get("title") or "Public source description")[
                                :250
                            ],
                            "evidence_kind": "public_reference_link",
                        }
                        if canonical not in linked and valid_social(candidate):
                            candidates.append(candidate)
                            linked.add(canonical)
    if config.exists():
        for candidate in json.loads(config.read_text(encoding="utf-8"))["creators"]:
            if candidate.get("platform") not in platforms:
                continue
            if candidate.get("platform") == "instagram" and probe_root:
                probes = sorted(
                    probe_root.glob("*/instagram/manifest.json"),
                    key=lambda p: p.stat().st_mtime,
                    reverse=True,
                )
                if probes:
                    report = json.loads(probes[0].read_text(encoding="utf-8"))
                    if not report.get("content_count") and now - probes[0].stat().st_mtime < 86400:
                        diagnostics.append(
                            {
                                "platform": "instagram",
                                "state": "cooldown",
                                "reason": "metadata_probe_failed",
                                "retry_after": probes[0].stat().st_mtime + 86400,
                            }
                        )
                        continue
            candidates.append(candidate)
    blocked = {d["platform"] for d in diagnostics if d["state"] == "cooldown"}
    unique = {}
    for candidate in candidates:
        if candidate.get("platform") not in blocked and valid_social(candidate):
            unique.setdefault(candidate["url"].rstrip("/").lower(), candidate)
    return list(unique.values()), diagnostics
