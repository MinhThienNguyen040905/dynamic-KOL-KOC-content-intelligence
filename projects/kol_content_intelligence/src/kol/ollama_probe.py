"""Read-only Ollama connectivity/model check; never pull models or run inference."""

import argparse
import json
import os
import re
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener


def check(url, models, timeout=10):
    parsed = urlsplit(url)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Use an HTTP(S) Ollama URL without credentials, query or fragment")
    # Do not route private network traffic through HTTP_PROXY on the host/container.
    opener = build_opener(ProxyHandler({}))

    def get(path):
        with opener.open(Request(url.rstrip("/") + path), timeout=timeout) as response:
            data = response.read(1_000_001)
        if len(data) > 1_000_000:
            raise ValueError("Ollama metadata exceeds the probe limit")
        return json.loads(data)

    version = get("/api/version")["version"]
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)", version)
    if not match or tuple(map(int, match.groups())) < (0, 40, 21):
        raise ValueError("This project requires Ollama 0.40.21 or newer")
    installed = {
        item.get("name") or item.get("model"): item.get("digest")
        for item in get("/api/tags")["models"]
    }
    required = list(dict.fromkeys(model for model in models if model))
    missing = [model for model in required if not installed.get(model)]
    if missing:
        raise ValueError("Models missing on remote Ollama: " + ", ".join(missing))
    return {"status": "ready", "version": version, "models": required}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=os.getenv("OLLAMA_BASE_URL"))
    parser.add_argument("--model", action="append")
    parser.add_argument("--timeout", type=float, default=10)
    args = parser.parse_args()
    if not args.url:
        parser.error("Supply --url or OLLAMA_BASE_URL")
    if args.timeout <= 0:
        parser.error("Timeout must be positive")
    models = args.model or [
        os.getenv("OLLAMA_MODEL", "llama3.2:3b"),
        os.getenv("OLLAMA_VISION_MODEL", "qwen3-vl:2b-instruct"),
    ]
    try:
        result = check(args.url, models, args.timeout)
    except ValueError as exc:
        parser.exit(1, f"Ollama check failed: {exc}\n")
    except (OSError, KeyError, TypeError):
        parser.exit(
            1, "Cannot read remote Ollama metadata; check Tailscale, firewall and server.\n"
        )
    print(json.dumps(result))


if __name__ == "__main__":
    main()
