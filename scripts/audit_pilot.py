"""Validate a collected pilot and summarize metadata without assigning topic labels."""

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from kol.models import Event
from kol.multimodal import PreparationRequest


def audit(directory):
    directory = Path(directory)
    content = (directory / "content.jsonl").read_bytes()
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if hashlib.sha256(content).hexdigest() != manifest["sha256"]:
        raise ValueError("Content checksum does not match collection manifest")
    events = [Event.model_validate_json(line) for line in content.splitlines() if line.strip()]
    ids = {event.event_id for event in events}
    if len(events) != manifest["events"] or len(ids) != len(events):
        raise ValueError("Event count or uniqueness does not match manifest")
    annotations = [
        json.loads(line)
        for line in (directory / "annotations.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len(annotations) != len(events) or {row["event_id"] for row in annotations} != ids:
        raise ValueError("Annotation records must correspond one-to-one with events")
    multimodal = None
    if "multimodal" in manifest:
        sidecar = (directory / manifest["multimodal"]["file"]).read_bytes()
        if hashlib.sha256(sidecar).hexdigest() != manifest["multimodal"]["sha256"]:
            raise ValueError("Multimodal checksum does not match manifest")
        requests = [
            PreparationRequest.model_validate_json(line)
            for line in sidecar.splitlines()
            if line.strip()
        ]
        if len(requests) != manifest["multimodal"]["records"] or len(requests) != len(events):
            raise ValueError("Multimodal count does not match manifest")
        if {
            (r.content.source, r.content.source_id, r.content.source_revision) for r in requests
        } != {(event.source, event.source_id, event.event_id) for event in events}:
            raise ValueError("Multimodal sidecar is not aligned with source revisions")
        multimodal = {"records": len(requests), "schema_checksum_and_revisions_valid": True}
    grouped = defaultdict(list)
    source_ids = {event.source_id for event in events}
    descriptions = defaultdict(list)
    links = []
    for event in events:
        grouped[event.creator_id].append(event)
        description = event.payload["description"].strip()
        if description:
            descriptions[description].append(event.source_id)
        targets = set(
            re.findall(r"(?:youtu\.be/|youtube\.com/watch\?v=)([\w-]{11})(?![\w-])", description)
        )
        for target in sorted(targets & source_ids - {event.source_id}):
            links.append({"from": event.source_id, "to": target})
    per_creator = {}
    for creator, items in grouped.items():
        per_creator[creator] = {
            "events": len(items),
            "missing_descriptions": sum(not e.payload["description"].strip() for e in items),
            "title_has_shorts_tag": sum("#shorts" in e.payload["title"].lower() for e in items),
            "published_from": min(e.event_time for e in items).isoformat(),
            "published_until": max(e.event_time for e in items).isoformat(),
        }
    return {
        "input_sha256": manifest["sha256"],
        "events": len(events),
        "schema_checksum_and_annotation_ids_valid": True,
        "multimodal": multimodal,
        "counts_by_creator": per_creator,
        "annotation_status_counts": dict(Counter(row["status"] for row in annotations)),
        "identical_nonempty_description_groups": [v for v in descriptions.values() if len(v) > 1],
        "links_between_collected_videos": links,
        "caveats": [
            "Shorts tags do not reliably identify video format",
            "Repeated descriptions can be boilerplate, not duplicate videos",
            "Links suggest review candidates, not proven duplicate content",
            "Metadata audit does not establish topic coverage or annotation accuracy",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    result = audit(args.directory)
    output = args.directory / "audit.json"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Validated {result['events']} events; audit written to {output}")


if __name__ == "__main__":
    main()
