"""Explicit second opinion for unresolved labels, with an isolated budget and history."""

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

from kol.annotation_parallel import export_progress, item_key, run_beeknoee_pool
from kol.beeknoee_annotation import BeeknoeeAnnotator, BeeknoeeSettings
from kol.dataset_annotation import Journal, output_lock, write_json
from kol.models import utcnow
from kol.multimodal import PreparationRequest, digest
from kol.taxonomy import load_taxonomy
from kol.v2_events import ProcessingPolicy

REVIEW = """Independent second assessment of a previously unresolved post.
Read the actual supplied sources again. Ignore prior predictions; none are supplied.
Classify its main substantive topic when supported, including a broad parent when
the subtype is unclear. A broad parent is a final topic, not an error. Prefer one
well supported topic over several speculative topics. For every label use the
exact supplied source_id and an exact source substring for text evidence; for
images describe only a clearly visible subject. Never invent audio or activity
from an unrelated thumbnail. If evidence remains inadequate or ambiguous, abstain
using the original schema. The request for reassessment is not evidence itself.
"""


@dataclass(frozen=True, repr=False)
class ReviewSettings(BeeknoeeSettings):
    @property
    def public(self):
        return {**super().public, "review_prompt": REVIEW, "review_version": "unresolved-v1"}


class ReviewAnnotator(BeeknoeeAnnotator):
    def payload(self, request, tree):
        body = super().payload(request, tree)
        body["messages"][0]["content"] += "\n" + REVIEW
        return body


def merge_candidates(source, review, originals, reason):
    """Archive every candidate; only supported classification replaces an unresolved label."""
    accepted = 0
    with source.conn:
        for previous in originals:
            request = PreparationRequest.model_validate(previous["request"])
            key = item_key(request)
            if source.conn.execute(
                "SELECT 1 FROM proposal_revisions WHERE key=? AND reason=?", (key, reason)
            ).fetchone():
                continue
            row = review.conn.execute("SELECT proposal FROM items WHERE key=?", (key,)).fetchone()
            if not row or not row[0]:
                continue
            candidate = json.loads(row[0])
            candidate["original_input_version"] = previous["original_input_version"]
            current = source.conn.execute(
                "SELECT proposal FROM items WHERE key=?", (key,)
            ).fetchone()
            if not current or json.loads(current[0]) != previous:
                raise ValueError("Source proposal changed during reassessment")
            accept = (
                previous["result"]["analysis"]["status"] == "needs_review"
                and candidate["result"]["analysis"]["status"] == "classified"
            )
            source.conn.execute(
                "INSERT INTO proposal_revisions "
                "(key,previous_proposal,candidate_proposal,accepted,reason,created_at) "
                "VALUES (?,?,?,?,?,?)",
                (key, current[0], json.dumps(candidate), int(accept), reason, utcnow().isoformat()),
            )
            if accept:
                source.conn.execute(
                    "UPDATE items SET proposal=? WHERE key=?", (json.dumps(candidate), key)
                )
                accepted += 1
    return accepted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--env-file", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with output_lock(args.source), output_lock(args.output):
        manifest = json.loads((args.source / "manifest.json").read_text())
        if manifest["state"] != "finished":
            raise ValueError("Source annotation must be finished before reassessment")
        snapshot = args.output / "targets.jsonl"
        if not snapshot.exists():
            rows = [
                json.loads(line) for line in (args.source / "labels.jsonl").read_text().splitlines()
            ]
            rows = [row for row in rows if row["result"]["analysis"]["status"] == "needs_review"]
            snapshot.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf8")
        originals = [json.loads(line) for line in snapshot.read_text().splitlines()]
        if not originals or len(originals) > 200:
            raise ValueError("Reassessment budget must contain 1-200 unresolved posts")
        requests = [PreparationRequest.model_validate(row["request"]) for row in originals]
        settings = ReviewSettings.load(args.env_file)
        fingerprint = digest({"targets": originals, "provider": settings.public})
        source = Journal(args.source, manifest["fingerprint"])
        review = Journal(args.output, fingerprint)
        try:
            backup = args.output / "source-before-review.sqlite3"
            if not backup.exists():
                import sqlite3

                with sqlite3.connect(backup) as conn:
                    source.conn.backup(conn)
            review.bind_extension("beeknoee", settings, len(originals))
            for row, request in zip(originals, requests):
                key = item_key(request)
                review.item(key)
                review.save(
                    key,
                    "prepared",
                    {
                        "request": row["request"],
                        "stages": row["preparation_stages"],
                        "service_release": row["preparation_release"],
                    },
                )
            result = run_beeknoee_pool(
                review,
                requests,
                pipeline=None,
                policy=ProcessingPolicy(stt=False, ocr=False, taxonomy_version="draft-0.2"),
                beeknoee=ReviewAnnotator(settings, "/app/data/raw"),
                tree=load_taxonomy("draft-0.2"),
                cap=len(originals),
                workers=8,
                rpm=45,
                limit=len(originals),
                groq_enabled=False,
            )
            upgraded = merge_candidates(source, review, originals, "explicit-unresolved-review-v1")
            export_progress(review, len(originals), "finished")
            manifest.update(source.export())
            manifest.update(
                unresolved_reassessment={
                    "output": str(args.output),
                    "upgraded": upgraded,
                    "targets": len(originals),
                    "attempted": result["attempted"],
                },
                updated_at=utcnow().isoformat(),
            )
            (args.source / "labels.jsonl").write_bytes(
                (args.source / "proposals.jsonl").read_bytes()
            )
            write_json(args.source / "manifest.json", manifest)
            print(json.dumps(manifest["unresolved_reassessment"]), flush=True)
        finally:
            source.conn.close()
            review.conn.close()


if __name__ == "__main__":
    main()
