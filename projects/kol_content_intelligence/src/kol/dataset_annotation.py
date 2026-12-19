"""Prepare Drive content and create resumable, pending-review topic proposals."""

import argparse
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import httpx

from kol.annotation_provider import ClaudeAnnotator, ClaudeSettings, ProviderError
from kol.beeknoee_annotation import BeeknoeeAnnotator, BeeknoeeError, BeeknoeeSettings
from kol.drive_import import adapt, import_run
from kol.groq_annotation import GroqAnnotator, GroqError, GroqSettings
from kol.media_guard import uses_media
from kol.media_io import DriveReader, checksum
from kol.media_pipeline import Pipeline
from kol.models import utcnow
from kol.multimodal import AnalysisValidationRequest, PreparationRequest, digest, prepare
from kol.taxonomy import load_taxonomy
from kol.v2_events import ProcessingPolicy

VERSION = "dataset-annotation-v1"


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


@contextmanager
def output_lock(output):
    lock = output / "annotation.lock"
    with lock.open("x", encoding="utf-8") as stream:
        stream.write(str(os.getpid()))
    try:
        yield
    finally:
        lock.unlink()


class Journal:
    """Commit HTTP reservations before network I/O; never automatically repeat them."""

    def __init__(self, output, fingerprint):
        self.output = output
        self.conn = sqlite3.connect(output / "state.sqlite3")
        self.conn.execute("PRAGMA synchronous=FULL")
        self.conn.executescript(
            "CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);"
            "CREATE TABLE IF NOT EXISTS items (key TEXT PRIMARY KEY, prepared TEXT, "
            "attempted INTEGER NOT NULL DEFAULT 0, proposal TEXT, error TEXT);"
            "CREATE TABLE IF NOT EXISTS secondary_attempts (key TEXT, provider TEXT, stage TEXT, "
            "reserved_at TEXT, PRIMARY KEY(key,provider,stage));"
        )
        old = self.get("fingerprint")
        if old is not None and old != fingerprint:
            self.conn.close()
            raise ValueError("Inputs or labeling configuration changed; use a new output")
        self.set("fingerprint", fingerprint)

    def get(self, key, default=None):
        row = self.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set(self, key, value):
        with self.conn:
            self.conn.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, json.dumps(value)))

    def item(self, key):
        with self.conn:
            self.conn.execute("INSERT OR IGNORE INTO items(key) VALUES (?)", (key,))
        row = self.conn.execute(
            "SELECT prepared,attempted,proposal,error FROM items WHERE key=?", (key,)
        ).fetchone()
        return dict(zip(("prepared", "attempted", "proposal", "error"), row))

    def save(self, key, column, value):
        if column not in ("prepared", "proposal", "error"):
            raise ValueError("Invalid journal field")
        with self.conn:
            self.conn.execute(f"UPDATE items SET {column}=? WHERE key=?", (json.dumps(value), key))

    def reserve(self, key):
        with self.conn:
            self.conn.execute("UPDATE items SET attempted=1 WHERE key=?", (key,))

    def bind_groq(self, config, cap):
        self.bind_extension("groq", config, cap)

    def bind_extension(self, provider, config, cap):
        extension = self.get(provider + "_extension")
        expected = {"fingerprint": digest(config.public), "max_requests": cap}
        if extension is not None and any(extension[k] != v for k, v in expected.items()):
            raise ValueError(
                f"{provider.title()} extension changed; preserve this run and use a new output"
            )
        if extension is None:
            self.set(
                provider + "_extension",
                {**expected, "model": config.model, "activated_at": utcnow().isoformat()},
            )

    def groq_attempts(self, key=None):
        return self.secondary_attempts("groq", key)

    def secondary_attempts(self, provider, key=None):
        sql = "SELECT COUNT(*) FROM secondary_attempts WHERE provider=?"
        return self.conn.execute(
            sql + (" AND key=?" if key else ""), (provider, key) if key else (provider,)
        ).fetchone()[0]

    def reserve_groq(self, key, stage, cap):
        self.reserve_secondary(key, "groq", stage, cap)

    def reserve_secondary(self, key, provider, stage, cap):
        with self.conn:
            if self.secondary_attempts(provider) >= cap:
                error = GroqError if provider == "groq" else BeeknoeeError
                raise error(provider + "_request_budget_exhausted", quota=True)
            self.conn.execute(
                "INSERT INTO secondary_attempts VALUES (?,?,?,?)",
                (key, provider, stage, utcnow().isoformat()),
            )

    def export(self):
        counts = {}
        for filename, column in (("proposals.jsonl", "proposal"), ("errors.jsonl", "error")):
            rows = self.conn.execute(
                f"SELECT {column} FROM items WHERE {column} IS NOT NULL ORDER BY rowid"
            ).fetchall()
            if column == "error":
                rows = self.conn.execute(
                    "SELECT error FROM items WHERE error IS NOT NULL AND proposal IS NULL "
                    "ORDER BY rowid"
                ).fetchall()
            temporary = self.output / (filename + ".tmp")
            with temporary.open("w", encoding="utf-8") as stream:
                for row in rows:
                    stream.write(row[0] + "\n")
            temporary.replace(self.output / filename)
            counts[column] = len(rows)
        counts["api_attempts_reserved"] = self.conn.execute(
            "SELECT COALESCE(SUM(attempted),0) FROM items"
        ).fetchone()[0]
        counts["claude_disabled_reason"] = self.get("claude_disabled_reason")
        if self.get("groq_extension") is not None:
            counts.update(
                groq_api_attempts_reserved=self.groq_attempts(),
                groq_disabled_reason=self.get("groq_disabled_reason"),
                groq_not_before=self.get("groq_not_before"),
                groq_extension=self.get("groq_extension"),
            )
        if self.get("beeknoee_extension") is not None:
            counts.update(
                beeknoee_api_attempts_reserved=self.secondary_attempts("beeknoee"),
                beeknoee_disabled_reason=self.get("beeknoee_disabled_reason"),
                beeknoee_not_before=self.get("beeknoee_not_before"),
                beeknoee_extension=self.get("beeknoee_extension"),
            )
        if self.get("beeknoee_execution") is not None:
            counts["beeknoee_execution"] = self.get("beeknoee_execution")
            quality = self.conn.execute(
                "SELECT COUNT(*),COALESCE(SUM(accepted),0) FROM proposal_revisions"
            ).fetchone()
            counts.update(quality_attempts_completed=quality[0], quality_upgraded=quality[1])
        statuses = {}
        for (raw,) in self.conn.execute("SELECT proposal FROM items WHERE proposal IS NOT NULL"):
            status = json.loads(raw)["result"]["analysis"]["status"]
            statuses[status] = statuses.get(status, 0) + 1
        counts["classification_statuses"] = statuses
        return counts


@uses_media
def annotate(
    requests,
    output,
    *,
    policy,
    provider,
    api_cap,
    pipeline,
    claude,
    local,
    fingerprint,
    limit=10,
    automatic=False,
    groq=None,
    groq_api_cap=0,
    beeknoee=None,
    beeknoee_api_cap=0,
    beeknoee_workers=1,
    beeknoee_rpm=45,
    beeknoee_quality=False,
):
    tree = load_taxonomy(policy.taxonomy_version)
    journal = Journal(output, fingerprint)
    tried = 0
    parallel = None
    quality_pass = None
    try:
        if beeknoee is not None:
            journal.bind_extension("beeknoee", beeknoee.settings, beeknoee_api_cap)
        elif journal.get("beeknoee_extension") is not None:
            raise ValueError("Resume requires the configured Beeknoee extension")
        if groq is not None:
            # Explicit, separately versioned extension: preserve the base fingerprint,
            # every existing result and Claude reservation during an authorized rollout.
            journal.bind_groq(groq.settings, groq_api_cap)
        elif journal.get("groq_extension") is not None:
            raise ValueError("Resume requires the configured Groq extension")
        if automatic:
            failed = {
                row[0]
                for row in journal.conn.execute(
                    "SELECT key FROM items WHERE error IS NOT NULL AND proposal IS NULL"
                )
            }
            requests = sorted(
                requests,
                key=lambda request: digest(
                    {
                        "content_key": request.content.content_key,
                        "source_revision": request.content.source_revision,
                    }
                )
                in failed,
            )
        if beeknoee is not None and beeknoee_workers > 1 and automatic and provider != "local":
            from kol.annotation_parallel import run_beeknoee_pool

            parallel = run_beeknoee_pool(
                journal,
                requests,
                pipeline=pipeline,
                policy=policy,
                beeknoee=beeknoee,
                tree=tree,
                cap=beeknoee_api_cap,
                workers=beeknoee_workers,
                rpm=beeknoee_rpm,
                limit=limit,
                groq_enabled=groq is not None,
            )
            if beeknoee_quality:
                quality_pass = run_beeknoee_pool(
                    journal,
                    requests,
                    pipeline=pipeline,
                    policy=policy,
                    beeknoee=beeknoee,
                    tree=tree,
                    cap=beeknoee_api_cap,
                    workers=beeknoee_workers,
                    rpm=beeknoee_rpm,
                    limit=limit,
                    groq_enabled=groq is not None,
                    quality=True,
                )
        for request in requests:
            key = digest(
                {
                    "content_key": request.content.content_key,
                    "source_revision": request.content.source_revision,
                }
            )
            if parallel is not None and key not in parallel["selected"]:
                continue
            row = journal.item(key)
            if row["proposal"]:
                continue
            if tried >= limit:
                break
            tried += 1
            try:
                if row["prepared"]:
                    bundle = json.loads(row["prepared"])
                else:
                    bundle = pipeline.run(request, policy, prepare_only=True)
                    journal.save(key, "prepared", bundle)
                prepared_request = PreparationRequest.model_validate(bundle["request"])
                reason = journal.get("claude_disabled_reason")
                groq_reason = None
                bee_reason = None
                result = None
                if beeknoee is not None and provider != "local":
                    bee_reason = journal.get("beeknoee_disabled_reason")
                    if not beeknoee.settings.credential:
                        bee_reason = "beeknoee_not_configured"
                    elif journal.secondary_attempts("beeknoee", key):
                        bee_reason = "previous_beeknoee_attempt_without_saved_proposal"
                    elif journal.secondary_attempts("beeknoee") >= beeknoee_api_cap:
                        bee_reason = "beeknoee_request_budget_exhausted"
                    elif journal.get("beeknoee_not_before", 0) > utcnow().timestamp():
                        bee_reason = "beeknoee_rate_limit_cooldown"
                    if not bee_reason:
                        try:
                            body = beeknoee.payload(prepared_request, tree)
                            journal.reserve_secondary(key, "beeknoee", "label", beeknoee_api_cap)
                            result = beeknoee.infer(prepared_request, tree, body)
                        except (BeeknoeeError, ProviderError) as exc:
                            bee_reason = exc.code
                            retry = getattr(exc, "retry_after", None)
                            if exc.quota and retry is not None and retry <= 120:
                                journal.set("beeknoee_not_before", utcnow().timestamp() + retry)
                            elif exc.code not in (
                                "beeknoee_invalid_result",
                                "beeknoee_incomplete_output",
                                "beeknoee_stream_limit",
                                "beeknoee_response_too_large",
                                "annotation_input_limit_no_truncation",
                            ):
                                journal.set("beeknoee_disabled_reason", exc.code)
                if result is None and provider == "claude-local":
                    if row["attempted"]:
                        reason = reason or "previous_api_attempt_without_saved_proposal"
                    elif not claude.settings.credential:
                        reason = "claude_not_configured"
                    elif (
                        journal.conn.execute(
                            "SELECT COALESCE(SUM(attempted),0) FROM items"
                        ).fetchone()[0]
                        >= api_cap
                    ):
                        reason = "api_request_budget_exhausted"
                    if not reason:
                        try:
                            # Payload/bytes are checked BEFORE reserving an HTTP attempt.
                            body = claude.payload(prepared_request, tree)
                            journal.reserve(key)
                            result = claude.infer(prepared_request, tree, body)
                        except ProviderError as exc:
                            if not exc.quota and not automatic:
                                raise
                            reason = exc.code
                            if reason not in (
                                "api_invalid_result",
                                "api_incomplete_output",
                                "annotation_input_limit_no_truncation",
                            ):
                                journal.set("claude_disabled_reason", reason)
                if result is None and groq is not None and provider != "local":
                    groq_reason = journal.get("groq_disabled_reason")
                    if not groq.settings.credential:
                        groq_reason = "groq_not_configured"
                    elif journal.groq_attempts(key):
                        groq_reason = "previous_groq_attempt_without_saved_proposal"
                    elif journal.groq_attempts() >= groq_api_cap:
                        groq_reason = "groq_request_budget_exhausted"
                    elif journal.get("groq_not_before", 0) > utcnow().timestamp():
                        groq_reason = "groq_rate_limit_cooldown"
                    if not groq_reason:
                        try:
                            result = groq.infer(
                                prepared_request,
                                tree,
                                lambda stage: journal.reserve_groq(key, stage, groq_api_cap),
                            )
                        except GroqError as exc:
                            groq_reason = exc.code
                            journal.set(
                                "groq_last_error",
                                {
                                    "code": exc.code,
                                    "limit_info": exc.limit_info,
                                    "retry_after": exc.retry_after,
                                    "observed_at": utcnow().isoformat(),
                                },
                            )
                            if exc.limit_info.get("request_too_large"):
                                # Only this input exceeds a request limit; others may fit.
                                pass
                            elif (
                                exc.quota and exc.retry_after is not None and exc.retry_after <= 120
                            ):
                                journal.set(
                                    "groq_not_before", utcnow().timestamp() + exc.retry_after
                                )
                            elif exc.code not in (
                                "groq_invalid_result",
                                "groq_incomplete_output",
                                "groq_input_limit_no_truncation",
                            ):
                                journal.set("groq_disabled_reason", exc.code)
                if result is None:
                    result = local(prepared_request, tree)
                analysis = AnalysisValidationRequest.model_validate(
                    {
                        "request": prepared_request.model_dump(mode="json"),
                        "analysis": result["analysis"],
                    }
                ).analysis
                if (analysis.taxonomy_version, analysis.taxonomy_id) != (
                    tree.version,
                    tree.taxonomy_id,
                ):
                    raise ValueError("Classifier returned a different taxonomy")
                journal.save(
                    key,
                    "proposal",
                    {
                        "label_origin": "llm_proposal",
                        "review_status": "not_requested" if automatic else "pending",
                        "label_acceptance": "automatic" if automatic else "pending",
                        "data_origin": request.content.data_origin,
                        "source_revision": request.content.source_revision,
                        "original_input_version": prepare(request).input_version,
                        "request": prepared_request.model_dump(mode="json"),
                        "result": result,
                        "preparation_stages": bundle["stages"],
                        "preparation_release": bundle["service_release"],
                        "selection": {
                            "requested": provider,
                            "used": result["backend"],
                            "fallback_reason": reason
                            if provider == "claude-local" and result["backend"] != "beeknoee"
                            else None,
                            **(
                                {
                                    "groq_fallback_reason": groq_reason,
                                    "provider_chain": (["beeknoee"] if beeknoee is not None else [])
                                    + ["claude", "groq", "local"],
                                }
                                if groq is not None
                                else {}
                            ),
                            **(
                                {
                                    "beeknoee_fallback_reason": bee_reason,
                                    "provider_chain": ["beeknoee", "claude"]
                                    + (["groq"] if groq is not None else [])
                                    + ["local"],
                                }
                                if beeknoee is not None
                                else {}
                            ),
                        },
                        "taxonomy_checksum": digest(tree.document),
                    },
                )
            except Exception as exc:
                journal.save(
                    key,
                    "error",
                    {
                        "content_key": request.content.content_key,
                        "source_revision": request.content.source_revision,
                        "error_type": type(exc).__name__,
                        "code": exc.code if isinstance(exc, ProviderError) else "processing_failed",
                    },
                )
                # Authentication/configuration/transport errors do not masquerade as quota.
                if isinstance(exc, ProviderError) and not exc.quota:
                    break
            progress = journal.export()
            if automatic:
                temporary = output / "labels.jsonl.tmp"
                temporary.write_bytes((output / "proposals.jsonl").read_bytes())
                temporary.replace(output / "labels.jsonl")
            progress.update(
                input_contents=len(requests),
                state="running",
                updated_at=utcnow().isoformat(),
                automatic=automatic,
            )
            write_json(output / "manifest.json", progress)
        summary = journal.export()
        summary.update(
            version=VERSION,
            fingerprint=fingerprint,
            attempted_this_invocation=len(parallel["selected"]) if parallel else tried,
            input_contents=len(requests),
            taxonomy_version=tree.version,
            taxonomy_checksum=digest(tree.document),
            review_status="not_requested" if automatic else "pending",
            automatic=automatic,
            parallel_attempts=parallel["attempted"] if parallel else 0,
            quality_attempts_this_invocation=quality_pass["attempted"] if quality_pass else 0,
            quality_upgraded_this_invocation=quality_pass["updated"] if quality_pass else 0,
            state="finished"
            if summary["proposal"] + summary["error"] >= len(requests)
            else "limited",
            updated_at=utcnow().isoformat(),
        )
        if automatic:
            labels = output / "labels.jsonl"
            labels.write_bytes((output / "proposals.jsonl").read_bytes())
        write_json(output / "manifest.json", summary)
        return summary
    finally:
        journal.conn.close()


def read_inputs(paths):
    requests, quarantine, seen = [], [], {}
    conflicts = set()
    for path, raw in paths:
        with path.open(encoding="utf-8-sig") as stream:
            for line_no, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    value = json.loads(line)
                    request = adapt(value) if raw else PreparationRequest.model_validate(value)
                    key = request.content.content_key
                    # One revision per source content in a dataset, across all imported runs.
                    if key in seen:
                        if seen[key] != request.content.source_revision:
                            conflicts.add(key)
                            raise ValueError("Conflicting revisions; select one source revision")
                        continue
                    seen[key] = request.content.source_revision
                    requests.append(request)
                except (ValueError, TypeError, KeyError) as exc:
                    quarantine.append(
                        {"input": str(path), "line": line_no, "error_type": type(exc).__name__}
                    )
    # Never choose an arbitrary revision because of the order of Drive runs.
    return [r for r in requests if r.content.content_key not in conflicts], quarantine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, action="append", default=[], help="V2 request JSONL")
    parser.add_argument("--raw-input", type=Path, action="append", default=[], help="Crawler JSONL")
    parser.add_argument("--source-run", action="append", default=[], help="Drive run; repeatable")
    parser.add_argument("--all-drive-runs", action="store_true")
    parser.add_argument("--drive-config", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--execute", action="store_true", help="Enable media/STT/model calls")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--provider", choices=("claude-local", "local"), default="claude-local")
    parser.add_argument("--claude-env-file", type=Path)
    parser.add_argument("--beeknoee-env-file", type=Path)
    parser.add_argument("--max-beeknoee-requests", type=int)
    parser.add_argument("--beeknoee-workers", type=int, default=1)
    parser.add_argument("--beeknoee-rpm", type=int, default=45)
    parser.add_argument("--beeknoee-quality-pass", action="store_true")
    parser.add_argument("--groq-env-file", type=Path)
    parser.add_argument("--max-groq-requests", type=int, default=10)
    parser.add_argument("--max-api-requests", type=int, default=10)
    parser.add_argument("--limit", type=int, default=10, help="New items per invocation")
    parser.add_argument("--no-stt", action="store_true")
    parser.add_argument("--no-ocr", action="store_true")
    parser.add_argument(
        "--automatic", action="store_true", help="No human review step; keep AI provenance"
    )
    parser.add_argument(
        "--service-url", default=os.getenv("V2_AI_SERVICE_URL", "http://127.0.0.1:8002")
    )
    args = parser.parse_args()
    if not 1 <= args.beeknoee_workers <= 8 or not 1 <= args.beeknoee_rpm <= 50:
        parser.error("Beeknoee workers must be 1-8 and RPM 1-50")
    if (args.beeknoee_workers > 1 or args.beeknoee_quality_pass) and not (
        args.automatic and args.beeknoee_env_file
    ):
        parser.error("Promotional concurrency/quality requires --automatic and --beeknoee-env-file")
    if not (args.input or args.raw_input or args.source_run or args.all_drive_runs):
        parser.error("Provide --input, --raw-input or --source-run")
    if (
        args.limit < 1
        or min(
            args.max_api_requests,
            args.max_groq_requests,
            args.max_beeknoee_requests if args.max_beeknoee_requests is not None else 0,
        )
        < 0
        or (args.resume and not args.execute)
    ):
        parser.error("Invalid limit, request cap or resume without execute")
    if args.resume:
        if not (args.output / "state.sqlite3").is_file():
            parser.error("No journal to resume")
    else:
        args.output.mkdir(parents=True, exist_ok=False)
    with output_lock(args.output):
        if args.all_drive_runs:
            selection_path = args.output / "drive-selection.json"
            if args.resume:
                args.source_run = json.loads(selection_path.read_text(encoding="utf-8"))
            else:
                selection_reader = DriveReader(args.drive_config)
                args.source_run = sorted(
                    {
                        f["name"]
                        for f in selection_reader.children(selection_reader.root_id)
                        if f["mimeType"] == "application/vnd.google-apps.folder"
                    }
                )
                write_json(selection_path, args.source_run)
        paths = [(path.resolve(), False) for path in args.input]
        paths += [(path.resolve(), True) for path in args.raw_input]
        if args.source_run:
            reader = None
            for index, source_run in enumerate(args.source_run):
                folder = args.output / "imports" / str(index)
                if not args.resume:
                    reader = reader or DriveReader(args.drive_config)
                    import_run(reader, source_run, "annotation", folder, limit=10000)
                report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
                if report["source_run"] != source_run:
                    raise ValueError("Drive run selection changed")
                paths.append(((folder / "source-content.jsonl").resolve(), True))
        requests, quarantine = read_inputs(paths)
        write_json(args.output / "quarantine.json", quarantine)
        tree = load_taxonomy("draft-0.2")
        policy = ProcessingPolicy(
            stt=not args.no_stt, ocr=not args.no_ocr, taxonomy_version=tree.version
        )
        config = ClaudeSettings.load(args.claude_env_file)
        bee_config = (
            BeeknoeeSettings.load(args.beeknoee_env_file) if args.beeknoee_env_file else None
        )
        bee_cap = (
            args.max_beeknoee_requests
            if args.max_beeknoee_requests is not None
            else (bee_config.max_requests if bee_config else 0)
        )
        groq_config = GroqSettings.load(args.groq_env_file) if args.groq_env_file else None
        fingerprint = digest(
            {
                "version": VERSION,
                "inputs": [(str(path), checksum(path), raw) for path, raw in paths],
                "taxonomy": digest(tree.document),
                "policy": policy.model_dump(mode="json"),
                "provider": args.provider,
                "api_cap": args.max_api_requests,
                "claude": config.public if args.provider == "claude-local" else None,
                "service_url": args.service_url,
                "automatic": args.automatic,
            }
        )
        if not args.execute:
            plan = {
                "version": VERSION,
                "fingerprint": fingerprint,
                "mode": "dry_run",
                "input_contents": len(requests),
                "quarantined": len(quarantine),
                "next_batch": min(args.limit, len(requests)),
                "provider": args.provider,
                "api_attempts": 0,
                "max_api_requests_whole_run": args.max_api_requests,
                "stt_requested": policy.stt,
                "ocr_requested": policy.ocr,
                "claude_configured": bool(config.credential),
                "beeknoee_configured": bool(bee_config and bee_config.credential),
                "groq_configured": bool(groq_config and groq_config.credential),
                "taxonomy_version": tree.version,
                "note": "No media download, OCR, STT or inference; Drive metadata read if requested",
            }
            write_json(args.output / "plan.json", plan)
            print(json.dumps(plan, ensure_ascii=False))
            return
        pipeline = Pipeline(service_url=args.service_url)
        claude = ClaudeAnnotator(config, pipeline.root)
        beeknoee = BeeknoeeAnnotator(bee_config, pipeline.root) if bee_config else None
        groq = GroqAnnotator(groq_config, pipeline.root) if groq_config else None
        with httpx.Client(
            base_url=args.service_url.rstrip("/") + "/", timeout=3600, trust_env=False
        ) as client:
            capabilities = client.get("v2/capabilities")
            capabilities.raise_for_status()
            if "dataset_annotation_without_taxonomy_observation" not in capabilities.json().get(
                "implemented", []
            ):
                raise ValueError("Update ai-v2 before labeling; taxonomy isolation unavailable")
            snapshot = client.get("v2/taxonomy", params={"version": tree.version})
            snapshot.raise_for_status()
            if digest(snapshot.json()) != digest(tree.document):
                raise ValueError("AI service taxonomy does not match the dataset snapshot")
            write_json(args.output / "taxonomy.json", tree.document)

            def local(request, tree):
                ready = client.get("ready")
                ready.raise_for_status()
                if prepare(request).images and not ready.json().get("vision_model"):
                    raise ValueError("Vision model required for prepared image inputs")
                response = client.post(
                    "v2/analyze-content",
                    params={
                        "taxonomy_version": tree.version,
                        "observe_taxonomy": "false",
                    },
                    json=request.model_dump(mode="json"),
                )
                response.raise_for_status()
                return response.json()

            summary = annotate(
                requests,
                args.output,
                policy=policy,
                provider=args.provider,
                api_cap=args.max_api_requests,
                pipeline=pipeline,
                claude=claude,
                local=local,
                fingerprint=fingerprint,
                limit=args.limit,
                automatic=args.automatic,
                groq=groq,
                groq_api_cap=args.max_groq_requests,
                beeknoee=beeknoee,
                beeknoee_api_cap=bee_cap,
                beeknoee_workers=args.beeknoee_workers,
                beeknoee_rpm=args.beeknoee_rpm,
                beeknoee_quality=args.beeknoee_quality_pass,
            )
        print(json.dumps(summary, ensure_ascii=False))
        if summary["error"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
