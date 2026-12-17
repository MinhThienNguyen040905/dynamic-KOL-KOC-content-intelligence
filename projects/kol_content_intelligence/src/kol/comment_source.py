"""Bounded top-level TikTok comment sample from an ordinary browser session."""

import json
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

from kol.comment_model import MAX_COMMENTS
from kol.multimodal import digest
from kol.tiktok_source import BrowserDetails

SAMPLING = "platform_default_top_level"
PROVIDER = "tiktok-browser-comments-v2"


class CommentSourceError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def parse_comments(body, post_id, limit):
    if not isinstance(body, dict) or body.get("status_code") != 0:
        raise CommentSourceError("source_access_required")
    if "comments" not in body or not isinstance(body["comments"], (list, type(None))):
        raise CommentSourceError("source_parse_error")
    comments, seen = [], set()
    observed = datetime.now(timezone.utc).isoformat()
    for item in body["comments"] or []:
        if not isinstance(item, dict):
            raise CommentSourceError("source_parse_error")
        cid, text = item.get("cid"), item.get("text")
        if str(item.get("aweme_id", post_id)) != post_id:
            raise CommentSourceError("source_post_mismatch")
        if item.get("reply_id") not in (None, "", 0, "0"):
            continue  # Replies are outside the initial sampling policy.
        if not cid or not isinstance(text, str) or not text.strip():
            continue
        cid = str(cid)
        if cid in seen:
            continue
        seen.add(cid)
        published = None
        stamp = item.get("create_time")
        if isinstance(stamp, int) and not isinstance(stamp, bool) and stamp > 0:
            try:
                published = datetime.fromtimestamp(stamp, timezone.utc).isoformat()
            except (ValueError, OSError, OverflowError):
                pass
        record = {
            "source_comment_id": cid,
            "post_source_id": post_id,
            "text": text,
            "parent_comment_id": None,
            "published_at": published,
            "observed_at": observed,
            "is_creator": None,
            "like_count": item.get("digg_count")
            if type(item.get("digg_count")) is int and item["digg_count"] >= 0
            else None,
        }
        # Author names, profile IDs, cookies and avatars are deliberately not stored.
        comments.append(record)
        if len(comments) == limit:
            break
    if body.get("comments") and not comments:
        raise CommentSourceError("source_no_valid_comments")
    return {
        "comments": comments,
        "report": {
            "provider": PROVIDER,
            "sampling_policy": SAMPLING,
            "sample_limit": limit,
            "sample_count": len(comments),
            "has_more": bool(body.get("has_more")),
            "includes_replies": False,
            "raw_response_sha256": digest(body),
            "observed_at": observed,
            "coverage": "bounded_platform_default_sample",
        },
    }


def paged_sample(first, fetch, post_id, limit):
    records, hashes, cursors = {}, [], {"0"}
    body = first
    while True:
        page = parse_comments(body, post_id, limit)
        hashes.append(page["report"]["raw_response_sha256"])
        for item in page["comments"]:
            records.setdefault(item["source_comment_id"], item)
            if len(records) >= limit:
                break
        cursor = str(body.get("cursor", ""))
        if len(records) >= limit:
            reason = "sample_limit"
        elif not page["report"]["has_more"]:
            reason = "source_exhausted"
        elif not cursor.isdecimal() or cursor in cursors or len(hashes) >= 10:
            reason = "pagination_stopped"
        else:
            cursors.add(cursor)
            try:
                body = fetch(cursor)
            except CommentSourceError as exc:
                if not records:
                    raise
                reason = exc.code
            else:
                continue
        break
    report = dict(
        page["report"],
        sample_count=len(records),
        pages=len(hashes),
        page_sha256=hashes,
        stop_reason=reason,
    )
    return {"comments": list(records.values()), "report": report}


def collect(post, limit=MAX_COMMENTS, options=None):
    if post["source"] != "tiktok":
        raise CommentSourceError("source_not_supported")
    if not 1 <= limit <= MAX_COMMENTS or not str(post["source_id"]).isdigit():
        raise CommentSourceError("invalid_collection_request")
    parsed = urlsplit(post["url"])
    if (
        parsed.scheme != "https"
        or parsed.hostname != "www.tiktok.com"
        or parsed.port
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or not parsed.path.endswith("/video/" + post["source_id"])
    ):
        raise CommentSourceError("invalid_source_url")
    captured = []
    with BrowserDetails(options or {}) as browser:

        def received(response):
            url = urlsplit(response.url)
            if (
                url.hostname != "www.tiktok.com"
                or url.path != "/api/comment/list/"
                or parse_qs(url.query).get("cursor", ["0"])[0] != "0"
                or parse_qs(url.query).get("aweme_id", [None])[0] != post["source_id"]
            ):
                return
            try:
                raw = response.body()
                if response.status == 200 and len(raw) <= 2_000_000:
                    captured.append(json.loads(raw))
            except Exception:
                pass

        browser.page.on("response", received)
        item = browser.read(post["url"])
        if str(item.get("id")) != post["source_id"]:
            raise CommentSourceError("source_post_mismatch")
        try:
            browser.page.locator('[data-e2e="comment-icon"]').first.click(timeout=2000)
        except Exception:
            pass
        for _ in range(10):
            if captured:
                break
            browser.page.wait_for_timeout(500)

        def fetch_page(cursor):
            response = browser.page.evaluate(
                """async ({id,count,cursor}) => {
                const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),15000);
                try {const r=await fetch('/api/comment/list/?aid=1988&aweme_id='+id+'&count='+count+'&cursor='+cursor,
                    {credentials:'same-origin',signal:controller.signal});
                    const text=await r.text();return {status:r.status,text:text.length<=2000000?text:''};
                } finally {clearTimeout(timer);}
            }""",
                {"id": post["source_id"], "count": min(limit, 20), "cursor": cursor},
            )
            if response["status"] == 429:
                raise CommentSourceError("source_rate_limited")
            if response["status"] != 200 or not response["text"]:
                raise CommentSourceError("source_access_required")
            try:
                return json.loads(response["text"])
            except ValueError:
                raise CommentSourceError("source_access_required") from None

        return paged_sample(
            captured[0] if captured else fetch_page("0"), fetch_page, post["source_id"], limit
        )
