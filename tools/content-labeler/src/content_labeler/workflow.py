"""Bounded local runs; each original post/video has one review-queue entry."""

import hashlib
import json
import uuid
from pathlib import Path

from kol.models import utcnow
from kol.multimodal import PreparationRequest, prepare
from kol.taxonomy import load_taxonomy

from content_labeler.collectors import COLLECTORS, require_supported
from content_labeler.config import REPO_ROOT
from content_labeler.prompts import PROMPT_VERSION, build_prompt


def read_requests(path):
    requests = []
    with Path(path).open(encoding="utf-8") as source:
        for number, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                requests.append(PreparationRequest.model_validate_json(line))
            except ValueError:
                raise ValueError(f"Invalid V2 PreparationRequest at line {number}") from None
    if not requests:
        raise ValueError("Input must contain at least one content record")
    return requests


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def create_run(settings):
    run_id = utcnow().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8]
    run = settings.tool_root / "data" / "runs" / run_id
    run.mkdir(parents=True, exist_ok=False)
    return run


def prepare_run(settings, requests, *, run=None, origin="import", sources=None, errors=None):
    if not requests:
        raise ValueError("No collected content to prepare")
    # Same platform/native ID is one content. Conflicting revisions need an explicit decision.
    unique = {}
    for request in requests:
        key = request.content.content_key
        if key in unique:
            first = prepare(unique[key])
            if first.input_version != prepare(request).input_version:
                raise ValueError(
                    "Multiple input revisions for one content; select a current revision"
                )
        unique[key] = request
    requests = list(unique.values())
    prepared = [prepare(request) for request in requests]
    run = run or create_run(settings)
    prompt_dir = run / "prompts"
    prompt_dir.mkdir(exist_ok=False)
    (run / "content.jsonl").write_text(
        "".join(request.model_dump_json() + "\n" for request in requests), encoding="utf-8"
    )
    (run / "prepared.jsonl").write_text(
        "".join(item.model_dump_json() + "\n" for item in prepared), encoding="utf-8"
    )
    review = []
    for request, item in zip(requests, prepared):
        bundle = build_prompt(request)
        write_json(prompt_dir / f"{item.content_key}.json", bundle)
        review.append(
            {
                "content_key": item.content_key,
                "input_version": item.input_version,
                "source": request.content.source,
                "source_id": request.content.source_id,
                "source_url": request.content.url,
                "review_status": "unreviewed",
                "labeling_status": "waiting_for_provider",
                "proposed_analysis": None,
                "reviewed_analysis": None,
                "reviewer": None,
                "prompt_version": PROMPT_VERSION,
            }
        )
    (run / "review_queue.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in review), encoding="utf-8"
    )
    manifest = {
        "tool_version": "0.1.0",
        "run_id": run.name,
        "created_at": utcnow().isoformat(),
        "origin": origin,
        "status": "prepared_with_source_errors" if errors else "prepared",
        "content_count": len(requests),
        "taxonomy_id": load_taxonomy().taxonomy_id,
        "taxonomy_version": load_taxonomy().version,
        "taxonomy_status": load_taxonomy().document["status"],
        "prompt_version": PROMPT_VERSION,
        "source_results": sources or [],
        "source_errors": errors or [],
        "model_calls": 0,
        "labels_proposed": 0,
        "note": "Inputs and prompts prepared; no model selected or called; labels remain unreviewed",
        "checksums": {
            path.relative_to(run).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in [
                run / "content.jsonl",
                run / "prepared.jsonl",
                run / "review_queue.jsonl",
                *sorted(prompt_dir.glob("*.json")),
            ]
        },
    }
    write_json(run / "manifest.json", manifest)
    return run, manifest


def demo(settings):
    return prepare_run(
        settings,
        read_requests(REPO_ROOT / "data/samples/multimodal-v2.jsonl"),
        origin="synthetic_demo",
    )


def collect(settings, config):
    sources = [source for source in config.sources if source.enabled]
    if not sources:
        raise ValueError("Enable at least one source in config/sources.json")
    require_supported(sources)
    if not settings.youtube_api_key:
        raise ValueError("YOUTUBE_API_KEY is missing; no collection was started")
    run = create_run(settings)
    requests, source_results, errors = [], [], []
    for source in sources:
        try:
            records, result = COLLECTORS[source.platform](source, settings, run.name)
        except (RuntimeError, ValueError):
            # Do not persist provider responses, URLs with keys, or raw exception strings.
            errors.append(
                {
                    "platform": source.platform,
                    "target": source.target,
                    "error": "collection_failed",
                    "retry": "rerun_source_in_new_run",
                }
            )
            continue
        requests.extend(records)
        source_results.append(result)
    if not requests:
        manifest = {
            "run_id": run.name,
            "status": "collection_failed",
            "content_count": 0,
            "source_results": source_results,
            "source_errors": errors,
            "model_calls": 0,
            "labels_proposed": 0,
        }
        write_json(run / "manifest.json", manifest)
        return run, manifest
    return prepare_run(
        settings, requests, run=run, origin="collected", sources=source_results, errors=errors
    )
