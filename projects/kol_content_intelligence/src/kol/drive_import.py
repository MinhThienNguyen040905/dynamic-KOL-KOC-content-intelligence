"""Import crawler Drive runs to V2 without modifying raw or inventing metadata."""

import argparse
import copy
import json
import os
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import ValidationError

from kol.media_io import DriveReader, checksum
from kol.multimodal import PreparationRequest, prepare
from kol.v2_events import ContentEnvelope, ProcessingPolicy


def adapt(original):
    record = copy.deepcopy(original)
    record.pop("collection_warnings", None)
    audio_ids = {
        m["media_id"]
        for m in record.get("media", [])
        if m.get("kind") == "audio" or m.get("role") == "audio_track"
    }
    record["media"] = [m for m in record.get("media", []) if m["media_id"] not in audio_ids]
    for media in record["media"]:
        media.pop("drive_file_id", None)
        media.pop("drive_url", None)
        if str(media.get("storage_uri", "")).startswith("drive://"):
            # Keep reference + hash for the media worker; preparation must not call it ready.
            media["source_uri"] = media["storage_uri"]
            media["status"] = "pending"
            media["reason"] = "awaiting_drive_download"
    return PreparationRequest(content=record, extractions=[])


def download_content(reader, source_run, target):
    folders = [
        f
        for f in reader.children(reader.root_id)
        if f["name"] == source_run and f["mimeType"] == "application/vnd.google-apps.folder"
    ]
    if len(folders) != 1:
        raise ValueError("Drive run folder missing or ambiguous")
    files = [f for f in reader.children(folders[0]["id"]) if f["name"] == "content.jsonl"]
    if len(files) != 1:
        raise ValueError("Drive content.jsonl missing or ambiguous")
    reader.download(files[0]["id"], target, 50_000_000)


def list_creators(reader, source_run):
    creators = {}
    seen = set()
    with TemporaryDirectory(prefix="kol-drive-creators-") as folder:
        raw = Path(folder) / "source-content.jsonl"
        download_content(reader, source_run, raw)
        with raw.open(encoding="utf-8") as stream:
            for line in stream:
                try:
                    content = adapt(json.loads(line)).content
                except (ValueError, TypeError, KeyError, AttributeError):
                    continue
                key = (content.source, content.source_id)
                if key in seen:
                    continue
                seen.add(key)
                creator_key = (content.source, content.creator_id)
                creator = creators.setdefault(
                    creator_key,
                    {
                        "source": content.source,
                        "creator_id": content.creator_id,
                        "sample_url": content.url,
                        "posts": 0,
                    },
                )
                creator["posts"] += 1
    return sorted(
        creators.values(), key=lambda row: (-row["posts"], row["source"], row["creator_id"])
    )


def import_run(
    reader,
    source_run,
    run_id,
    output,
    limit=10,
    download=False,
    max_download_bytes=100_000_000,
    media_root=None,
    submit_jobs=False,
    policy=None,
    transport="database",
    exclude_records=None,
    creator_filter=None,
):
    if not 1 <= limit <= 10000:
        raise ValueError("Import limit must be between 1 and 10000")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    raw = output / "source-content.jsonl"
    download_content(reader, source_run, raw)
    raw_checksum = checksum(raw)
    accepted = []
    quarantine = []
    provenance = []
    seen = set()
    used_bytes = 0
    existing = set()
    skipped_existing = 0
    if submit_jobs:
        from kol.db import connect

        with connect() as conn:
            for row in conn.execute(
                "SELECT source,source_revision,request FROM v2_contents WHERE run_id=%s", (run_id,)
            ):
                existing.add(
                    (row["source"], row["request"]["content"]["source_id"], row["source_revision"])
                )
    for line_no, line in enumerate(raw.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            original = json.loads(line)
            if not isinstance(original, dict):
                raise TypeError("Expected a content object")
        except (ValueError, TypeError) as exc:
            quarantine.append({"line": line_no, "raw_line": line, "error_type": type(exc).__name__})
            continue
        if (
            creator_filter is not None
            and (original.get("source"), original.get("creator_id")) != creator_filter
        ):
            continue
        key = (original.get("source"), original.get("source_id"))
        if (*key, original.get("source_revision")) in (exclude_records or set()):
            skipped_existing += 1
            continue
        if (*key, original.get("source_revision")) in existing:
            skipped_existing += 1
            continue
        if key in seen:
            continue
        seen.add(key)
        try:
            request = adapt(original)
            if download:
                assets = []
                for asset in request.content.media:
                    uri = asset.source_uri or ""
                    if uri.startswith("drive://") and asset.sha256:
                        meta = reader.metadata(uri[8:])
                        size = int(meta.get("size", 0))
                        if used_bytes + size <= max_download_bytes:
                            asset = reader.materialize(
                                asset,
                                media_root or output / "media",
                                max_download_bytes - used_bytes,
                            )
                            used_bytes += size
                    assets.append(asset)
                request = PreparationRequest(
                    content=request.content.model_copy(update={"media": assets}),
                    extractions=request.extractions,
                )
            prepared = prepare(request)
            item = {
                "original_record": original,
                "line": line_no,
                "content_key": prepared.content_key,
                "input_version": prepared.input_version,
                "source_sha256": raw_checksum,
            }
            provenance.append(item)
            accepted.append(request)
        except (ValueError, TypeError, KeyError, ValidationError) as exc:
            quarantine.append(
                {"line": line_no, "original_record": original, "error_type": type(exc).__name__}
            )
        if len(accepted) >= limit:
            break
    jobs = []
    if submit_jobs:
        from kol.v2_store import submit

        publisher = None
        if transport == "kafka":
            from kol.broker import Publisher

            publisher = Publisher()
        for request in accepted:
            envelope = ContentEnvelope(
                run_id=run_id, request=request, policy=policy or ProcessingPolicy()
            )
            if publisher:
                publisher.send(
                    "content.v2.raw", request.content.content_key, envelope.model_dump(mode="json")
                )
                jobs.append({"job_id": envelope.job_id, "state": "published"})
            else:
                jobs.append(submit(envelope))
        if publisher:
            publisher.flush()
    for name, rows in [
        ("multimodal.jsonl", [r.model_dump(mode="json") for r in accepted]),
        ("provenance.jsonl", provenance),
        ("quarantine.jsonl", quarantine),
    ]:
        with (output / name).open("x", encoding="utf-8") as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    report = {
        "source_run": source_run,
        "run_id": run_id,
        "accepted": len(accepted),
        "quarantined": len(quarantine),
        "downloaded_media_bytes": used_bytes,
        "skipped_existing": skipped_existing,
        "jobs": jobs,
        "output": str(output),
        "source_sha256": raw_checksum,
        "raw_modified": False,
    }
    (output / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drive-config", type=Path)
    parser.add_argument("--source-run", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--download-media", action="store_true")
    parser.add_argument("--max-download-mb", type=int, default=100)
    parser.add_argument("--submit", action="store_true")
    parser.add_argument("--transport", choices=["database", "kafka"], default="database")
    args = parser.parse_args()
    output = args.output or Path("data/raw") / ("drive-import-" + uuid.uuid4().hex[:12])
    report = import_run(
        DriveReader(args.drive_config),
        args.source_run,
        args.run_id,
        output,
        limit=args.limit,
        download=args.download_media,
        max_download_bytes=args.max_download_mb * 1_000_000,
        media_root=Path(os.getenv("V2_MEDIA_ROOT", "data/raw")),
        submit_jobs=args.submit,
        transport=args.transport,
    )
    print(json.dumps(report))


if __name__ == "__main__":
    main()
