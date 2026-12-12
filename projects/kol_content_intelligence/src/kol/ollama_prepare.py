"""Download the configured local Ollama models before the V2 service starts."""

import os

import httpx


def main():
    models = [
        os.getenv("OLLAMA_MODEL", "llama3.2:3b"),
        os.getenv("OLLAMA_VISION_MODEL", "qwen3-vl:2b-instruct"),
    ]
    with httpx.Client(
        base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        timeout=3600,
        trust_env=False,
    ) as client:
        response = client.get("/api/tags")
        response.raise_for_status()
        installed = {item["name"] for item in response.json().get("models", [])}
        for model in dict.fromkeys(models):
            if not model or model in installed:
                print("Already available " + model, flush=True)
                continue
            response = client.post("/api/pull", json={"model": model, "stream": False})
            response.raise_for_status()
            if response.json().get("status") != "success":
                raise RuntimeError("Ollama model pull did not complete")
            print("Installed " + model, flush=True)


if __name__ == "__main__":
    main()
