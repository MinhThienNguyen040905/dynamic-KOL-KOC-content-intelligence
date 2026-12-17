"""Browser worker isolated from the post/media collector and from local Ollama."""

import json
import os
import time

from kol import comment_store
from kol.comment_model import MAX_COMMENTS
from kol.comment_source import collect


def step(fetch=collect):
    task = comment_store.claim_collection()
    if not task:
        return False
    try:
        sample = fetch(
            {**task["post_context"], "source": task["source"], "source_id": task["source_id"]},
            task["sample_limit"],
            {"cookies": os.getenv("COLLECTOR_COOKIES")},
        )
        comment_store.finish_collection(task, sample=sample)
    except Exception as exc:
        code = getattr(exc, "code", "source_browser_error")
        allowed = {
            "source_not_supported",
            "invalid_collection_request",
            "invalid_source_url",
            "source_access_required",
            "source_parse_error",
            "source_post_mismatch",
            "source_no_valid_comments",
            "source_rate_limited",
            "source_browser_error",
            "source_video_unavailable",
            "source_cookie_path_invalid",
            "source_response_too_large",
        }
        comment_store.finish_collection(
            task, error_code=code if code in allowed else "source_browser_error"
        )
    return True


def main():
    while True:
        try:
            comment_store.heartbeat(
                "collector",
                {"enabled": comment_store.enabled(), "source": "tiktok", "sample_limit": MAX_COMMENTS},
            )
            if comment_store.enabled():
                step()
        except Exception:
            print(json.dumps({"comment_collector_error": "database_or_runtime_error"}), flush=True)
        time.sleep(10)


if __name__ == "__main__":
    main()
