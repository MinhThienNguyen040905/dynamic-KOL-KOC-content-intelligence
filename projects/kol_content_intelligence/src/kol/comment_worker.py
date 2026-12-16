"""External API-only worker. A crash never silently replays a possibly billed request."""

import json
import time

from kol import comment_store
from kol.comment_model import CommentAPIError, ProviderConfig, analyze


def step(config, infer=analyze):
    if not config.key:
        return False
    comment_store.prepare_jobs(config)
    task = comment_store.reserve_request(config)
    if task is None:
        return False
    try:
        result = infer(config, task["request"])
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
            comment_store.heartbeat(
                "external_api",
                {
                    "enabled": comment_store.enabled(),
                    "configured": bool(config.key),
                    "model": config.model,
                    "provider_fingerprint": config.fingerprint,
                },
            )
            if comment_store.enabled():
                step(config)
        except Exception:
            print(
                json.dumps({"comment_worker_error": "configuration_or_database_error"}), flush=True
            )
        time.sleep(10)


if __name__ == "__main__":
    main()
