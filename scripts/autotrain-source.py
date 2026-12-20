"""Run with the external crawler's Python; never edit its source or credentials."""

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlparse


def discover(query, output, limit=3):
    import yt_dlp

    class Quiet:
        def debug(self, message):
            pass

        warning = debug
        error = debug

    options = {
        "quiet": True,
        "logger": Quiet(),
        "skip_download": True,
        "extract_flat": True,
        "socket_timeout": 20,
        "retries": 0,
        "extractor_retries": 0,
        "playlistend": limit,
        "ignoreerrors": True,
    }
    with yt_dlp.YoutubeDL(options) as ydl:
        result = ydl.extract_info(f"ytsearch{limit}:" + query, download=False)
    candidates = []
    for item in (result or {}).get("entries", []):
        channel = item.get("channel_id")
        url = item.get("channel_url")
        if not url and channel:
            url = "https://www.youtube.com/channel/" + channel
        if not url or urlparse(url).hostname not in {"www.youtube.com", "youtube.com"}:
            continue
        if not item.get("id"):
            continue
        candidates.append(
            {
                "url": url,
                "creator_id": channel,
                "display_name": item.get("channel"),
                "evidence_url": "https://www.youtube.com/watch?v=" + item["id"],
                "evidence_title": item.get("title"),
                "query": query,
                "evidence_kind": "public_search_result; topic_is_hint_not_label",
            }
        )
    output.write_text(json.dumps(candidates, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["discover", "crawl"])
    parser.add_argument("--query")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--search-limit", type=int, choices=range(1, 9), default=3)
    args, rest = parser.parse_known_args()
    if args.mode == "discover":
        discover(args.query, args.output, args.search_limit)
        return 0
    sys.argv = ["se363_crawler", "crawl", *rest]
    from se363_crawler.cli import main as crawl

    return crawl()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("Source operation failed: " + type(exc).__name__)
        raise SystemExit(2) from None
