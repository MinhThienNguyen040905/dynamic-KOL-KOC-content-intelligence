"""Prioritized comment inference with durable per-provider reservations."""

import json
import time

from kol import comment_store
from kol.comment_model import CommentAPIError, ProviderConfig, analyze
from kol.comment_providers import analyze_chat, fallbacks


def step(config, infer=analyze, alternatives=()):
    if not config.key and not alternatives:
        return False
    comment_store.prepare_jobs(config)
    task = comment_store.reserve_request(config, alternatives)
    if task is None:
        return False
    try:
        adapter = infer if task["provider"] == "claude" else analyze_chat
        result = adapter(task["config"], task["request"])
        result["provider"] = task["provider"]
    except CommentAPIError as exc:
        comment_store.finish_request(task, error=exc)
    except Exception:
        comment_store.finish_request(task, error=CommentAPIError("external_worker_error"))
    else:
        comment_store.finish_request(task, result=result)
    return True


def main():
    while True:
        try:
            config = ProviderConfig.load()
            alternatives = fallbacks()
            groq = next((p for p in alternatives if p.name == "groq"), None)
            comment_store.heartbeat(
                "external_api",
                {
                    "enabled": comment_store.enabled(),
                    "configured": bool(config.key or alternatives),
                    "claude_configured": bool(config.key),
                    "groq_configured": bool(groq),
                    "groq_cap": groq.cap if groq else 0,
                    "local_model": alternatives[-1].model,
                    "model": config.model,
                    "provider_fingerprint": config.fingerprint,
                },
            )
            if comment_store.enabled():
                step(config, alternatives=alternatives)
        except Exception:
            print(
                json.dumps({"comment_worker_error": "configuration_or_database_error"}), flush=True
            )
        time.sleep(10)


if __name__ == "__main__":
    main()
