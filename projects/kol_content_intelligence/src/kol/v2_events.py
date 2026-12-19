"""V2 Kafka envelopes, deliberately separate from legacy replay and checkpoints."""

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator

from kol.models import utcnow
from kol.multimodal import Contract, PreparationRequest, digest, prepare

V2_TOPICS = ["content.v2.raw", "ai.v2.requests", "ai.v2.results", "pipeline.v2.dlq"]


class ProcessingPolicy(Contract):
    stt: bool = True
    ocr: bool = True
    strict_media: bool = False
    taxonomy_version: str | None = None
    model_release: str = "active"
    reprocess_key: str = ""
    classifier_backend: Literal["ollama", "trained"] = "ollama"
    trained_fallback: bool = True

    def identity(self):
        """Keep historical default job IDs stable when adding optional routing fields."""
        values = self.model_dump()
        if self.classifier_backend == "ollama" and self.trained_fallback:
            values.pop("classifier_backend")
            values.pop("trained_fallback")
        return values


class ContentEnvelope(Contract):
    schema_version: Literal["2"] = "2"
    event_type: Literal["content"] = "content"
    run_id: str = Field(min_length=1, max_length=100)
    mode: Literal["live", "replay"] = "live"
    ingested_at: datetime = Field(default_factory=utcnow)
    request: PreparationRequest
    policy: ProcessingPolicy = Field(default_factory=ProcessingPolicy)

    @field_validator("ingested_at")
    @classmethod
    def aware(cls, value):
        if value.tzinfo is None:
            raise ValueError("ingested_at must include timezone")
        return value

    @property
    def job_id(self):
        return digest(
            {
                "run_id": self.run_id,
                "content_key": self.request.content.content_key,
                "input_version": prepare(self.request).input_version,
                "policy": self.policy.identity(),
            }
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--transport", choices=["database", "kafka"], default="database")
    parser.add_argument("--no-stt", action="store_true")
    parser.add_argument("--no-ocr", action="store_true")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("limit must be positive")
    rows = []
    for line in args.file.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(
                ContentEnvelope(
                    run_id=args.run_id,
                    mode="replay",
                    request=PreparationRequest.model_validate_json(line),
                    policy=ProcessingPolicy(stt=not args.no_stt, ocr=not args.no_ocr),
                )
            )
        if len(rows) == args.limit:
            break
    if args.transport == "kafka":
        from kol.broker import Publisher

        publisher = Publisher()
        for row in rows:
            publisher.send(
                V2_TOPICS[0], row.request.content.content_key, row.model_dump(mode="json")
            )
        publisher.flush()
    else:
        from kol.v2_store import submit

        for row in rows:
            submit(row)
    print(json.dumps({"submitted": len(rows), "run_id": args.run_id, "transport": args.transport}))


if __name__ == "__main__":
    main()
