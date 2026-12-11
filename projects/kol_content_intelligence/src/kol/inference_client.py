"""Call Served AI V2 over HTTP without publishing to legacy Kafka or storing labels."""

import argparse
import json
from pathlib import Path

import httpx

from kol.multimodal import AnalysisValidationRequest, PreparationRequest
from kol.ollama_service import InferenceResponse
from kol.taxonomy import Taxonomy, load_taxonomy, taxonomy_scope


def analyze(client, request):
    response = client.post("v2/analyze", json=request.model_dump(mode="json"))
    response.raise_for_status()
    body = response.json()
    version = body["analysis"]["taxonomy_version"]
    try:
        tree = load_taxonomy(version)
    except ValueError:
        snapshot = client.get("v2/taxonomy", params={"version": version})
        snapshot.raise_for_status()
        tree = Taxonomy(snapshot.json())
        if tree.version != version:
            raise ValueError("Service returned a different taxonomy version")

    def resolve(requested=None):
        if requested is not None and requested != tree.version:
            raise ValueError("Unknown taxonomy version")
        return tree

    with taxonomy_scope(resolve):
        result = InferenceResponse.model_validate(body)
        AnalysisValidationRequest(request=request, analysis=result.analysis)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, required=True, help="PreparationRequest JSONL")
    parser.add_argument("--output", type=Path, required=True, help="New file for inference results")
    parser.add_argument("--service-url", default="http://127.0.0.1:8002")
    parser.add_argument("--limit", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=1000)
    args = parser.parse_args()
    if args.limit < 1 or args.timeout <= 0:
        parser.error("limit and timeout must be positive")
    if args.file.resolve() == args.output.resolve() or args.output.exists():
        parser.error("output must be a new file")
    requests = []
    with args.file.open(encoding="utf-8") as source:
        for line in source:
            if line.strip():
                requests.append(PreparationRequest.model_validate_json(line))
            if len(requests) == args.limit:
                break
    if not requests:
        parser.error("input has no records")
    results = []
    with httpx.Client(
        base_url=args.service_url.rstrip("/") + "/", timeout=args.timeout, trust_env=False
    ) as client:
        for request in requests:
            result = analyze(client, request)
            results.append(
                {
                    "result": result.model_dump(mode="json"),
                    "data_origin": request.content.data_origin,
                    "label_origin": "model_inference",
                    "review_status": "pending",
                }
            )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        for result in results:
            output.write(json.dumps(result, ensure_ascii=False) + "\n")
    print(f"Received {len(results)} V2 results; pending review; no Kafka/DB writes")


if __name__ == "__main__":
    main()
