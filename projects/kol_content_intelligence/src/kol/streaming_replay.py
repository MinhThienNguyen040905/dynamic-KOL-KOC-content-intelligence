"""Paced V2 replay through the raw topic; never sends V2 into legacy kol.replay."""

import argparse
import json
import time
from pathlib import Path

from kol.models import utcnow
from kol.multimodal import PreparationRequest, digest
from kol.v2_events import ContentEnvelope, ProcessingPolicy


def replay(
    path,
    run_id,
    limit=10,
    interval=2,
    dry_run=False,
    stt=False,
    ocr=False,
    publisher=None,
    sleep=time.sleep,
):
    if not 1 <= limit <= 10000 or not 0 <= interval <= 60:
        raise ValueError("Use limit 1..10000 and interval 0..60 seconds")
    # Validate the bounded input before the first external side effect.
    requests = []
    with Path(path).open(encoding="utf-8-sig") as stream:
        for line in stream:
            if line.strip():
                requests.append(PreparationRequest.model_validate_json(line))
            if len(requests) >= limit:
                break
    ContentEnvelope(run_id=run_id, request=requests[0]) if requests else None
    if not dry_run and publisher is None:
        from kol.broker import Publisher

        publisher = Publisher()
    started = utcnow()
    jobs = []
    for index, request in enumerate(requests):
        if index and not dry_run:
            sleep(interval)
        envelope = ContentEnvelope(
            run_id=run_id, mode="replay", request=request, policy=ProcessingPolicy(stt=stt, ocr=ocr)
        )
        if not dry_run:
            publisher.send("content.v2.raw", envelope.job_id, envelope.model_dump(mode="json"))
            publisher.flush()
        jobs.append(envelope.job_id)
    return {
        "run_id": run_id,
        "mode": "replay",
        "dry_run": dry_run,
        "planned": len(jobs),
        "published": 0 if dry_run else len(jobs),
        "interval_seconds": interval,
        "stt": stt,
        "ocr": ocr,
        "started_at": started.isoformat(),
        "finished_at": utcnow().isoformat(),
        "job_ids": jobs,
        "input_requests_sha256": digest([r.model_dump(mode="json") for r in requests]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--interval", type=float, default=2)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--stt", action="store_true", help="Enable external STT; may consume quota")
    parser.add_argument("--ocr", action="store_true")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    # Reserve the report name before publishing; never overwrite an existing experiment.
    stream = args.report.open("x", encoding="utf-8") if args.report else None
    try:
        report = replay(
            args.file, args.run_id, args.limit, args.interval, args.dry_run, args.stt, args.ocr
        )
        output = json.dumps(report, ensure_ascii=False, indent=2)
        if stream:
            stream.write(output + "\n")
        print(output)
    finally:
        if stream:
            stream.close()


if __name__ == "__main__":
    main()
