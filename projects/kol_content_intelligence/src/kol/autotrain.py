"""Bounded independent creator discovery -> crawl -> AI labels -> dataset -> Colab loop."""

import argparse
import ctypes
import importlib.util
import json
import os
import re
import shutil
import sqlite3
import subprocess
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx

from kol.annotation_budget import http_reservations
from kol.beeknoee_annotation import BeeknoeeAnnotator, BeeknoeeSettings
from kol.beeknoee_batch import BeeknoeeBatchAnnotator
from kol.colab_training import digest as file_digest
from kol.colab_training import run_lock, write
from kol.dataset_annotation import read_inputs
from kol.multimodal import AnalysisValidationRequest, PreparationRequest, digest, prepare
from kol.source_pool import creator_key, social_candidates, source_platform, valid_social
from kol.taxonomy import load_taxonomy
from kol.training_data import build as build_dataset
from kol.training_data import normalize_text
from kol.training_storage import MIN_CAMPAIGN_FREE_BYTES, reclaim_finished_checkpoints

ROOT = Path(__file__).resolve().parents[4]
PROMO_END = datetime(2026, 12, 25, 17, tzinfo=timezone.utc)
MODEL = "bee-tok/deepseek-v4.1-flash-1214"
CAMPAIGN_SECONDS = 12 * 3600


class CampaignDeadlineExceeded(TimeoutError):
    """The campaign's allotted working time has elapsed."""


class CampaignDiskSpaceError(RuntimeError):
    """The campaign drive still lacks space after lossless maintenance."""


def campaign_deadline(state):
    # Only explicitly audited stopped intervals are credited on recovery.
    return state["created_at"] + CAMPAIGN_SECONDS + state.get("paused_seconds", 0)


def check_annotation_stop(stop_file, deadline):
    if stop_file.exists():
        raise RuntimeError("Campaign stopped")
    if deadline is not None and time.time() >= deadline:
        raise CampaignDeadlineExceeded("Campaign annotation time budget exhausted")


def sqlite_failure_reason(exc):
    # Persist only known diagnostic categories, never raw database error text.
    message = str(exc).lower()
    if message in {"database is locked", "database table is locked", "database is busy"}:
        return "sqlite_busy"
    if message == "database or disk is full":
        return "sqlite_full"
    if message == "disk i/o error":
        return "sqlite_io"
    if message == "attempt to write a readonly database":
        return "sqlite_readonly"
    return "sqlite_operational_error"


def rows(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]


def write_rows(path, values):
    temporary = path.with_name(path.name + ".writing")
    temporary.write_text(
        "".join(json.dumps(v, ensure_ascii=False) + "\n" for v in values), encoding="utf-8"
    )
    temporary.replace(path)


def rank_topics(dataset, topics, target=100):
    support = Counter(
        label
        for row in rows(dataset / "dataset.jsonl")
        if row["split"] == "train"
        for label in row["labels"]
    )
    return [
        {
            "topic": topic,
            "support": support[topic],
            "deficit": max(0, target - support[topic]),
            "query": query,
        }
        for topic, query in sorted(topics.items(), key=lambda pair: (support[pair[0]], pair[0]))
    ]


def target_child_queries(ranking, registry, variant=0):
    """Use train support only to focus discovery; query hints never become labels."""
    if not registry.exists():
        return ranking
    pointer = json.loads(registry.read_text(encoding="utf-8"))
    metrics_path = Path(pointer["metrics"])
    report = json.loads(metrics_path.read_text(encoding="utf-8"))
    metrics = report.get("hierarchy", report)
    checksums = [
        item["taxonomy_checksum"] for item in (report, metrics) if "taxonomy_checksum" in item
    ]
    # Early PhoBERT reports omitted the checksum. Recover it only from the
    # completed controller run whose committed inventory identifies this report.
    if (
        not checksums
        and pointer.get("learner") == "phobert"
        and report.get("training_mode") == "phobert-hierarchical-v1"
        and metrics_path.name == "metrics.json"
        and metrics_path.parent.name == "artifacts"
    ):
        output = metrics_path.parent.parent
        run = json.loads((output / "run.json").read_text(encoding="utf-8"))
        inventory = json.loads((output / "inventory.json").read_text(encoding="utf-8"))
        if (
            run.get("state") == "finished"
            and run.get("hierarchy") == metrics
            and any(
                item["name"] == "metrics.json" and item["sha256"] == file_digest(metrics_path)
                for item in inventory
            )
        ):
            checksums.append(run.get("dataset", {}).get("taxonomy_checksum"))
    tree = load_taxonomy("draft-0.2")
    if set(checksums) != {digest(tree.document)}:
        raise ValueError("Source targeting taxonomy differs from hierarchy model")
    result = []
    for item in ranking:
        candidates = [
            (n, c)
            for n, c in metrics.get("train_counts", {}).items()
            if n in tree.nodes and n.startswith(item["topic"] + ".") and c["positive"] < 10
        ]
        candidates.sort(
            key=lambda pair: (pair[1]["positive"], tree.nodes[pair[0]]["depth"], pair[0])
        )
        if candidates:
            node, counts = candidates[variant % min(3, len(candidates))]
            result.append(
                {
                    **item,
                    "target_child": node,
                    "target_child_train_support": counts["positive"],
                    "query": item["query"] + " " + tree.nodes[node]["name"],
                }
            )
        else:
            result.append(item)
    return result


def valid_creator(candidate):
    platform = source_platform(candidate.get("url", ""))
    if platform in {"tiktok", "instagram", "facebook"}:
        return valid_social(candidate)
    if platform != "youtube":
        return False
    url = urlparse(candidate.get("url", ""))
    video = urlparse(candidate.get("evidence_url", ""))
    name = candidate.get("display_name") or ""
    # Account type is uncertain; avoid obviously institutional sources for this first KOL pool.
    institutional = re.search(
        r"(?i)\b(vtv\d*|vache|bộ y tế|trung tâm|rohto|bệnh viện|báo điện tử)\b", name
    )
    return (
        url.scheme == "https"
        and url.hostname in {"www.youtube.com", "youtube.com"}
        and re.fullmatch(r"/channel/UC[\w-]{20,30}", url.path) is not None
        and not url.query
        and not url.fragment
        and not url.username
        and not url.password
        and url.port in (None, 443)
        and candidate.get("creator_id") == url.path.rsplit("/", 1)[-1]
        and video.hostname in {"www.youtube.com", "youtube.com"}
        and video.path == "/watch"
        and bool(candidate.get("evidence_title"))
        and not institutional
    )


def select_creators(candidates, ranking, used, limit, *, platform_diversity=False):
    priority = {item["topic"]: i for i, item in enumerate(ranking)}
    chosen, seen = [], {creator_key(url) for url in used}
    ordered = sorted(
        enumerate(candidates), key=lambda pair: (priority.get(pair[1].get("topic"), 999), pair[0])
    )
    # First cover different underrepresented topics; then fill remaining slots.
    covered = set()
    if platform_diversity:
        for platform in ("tiktok", "facebook", "instagram", "youtube"):
            for _, candidate in ordered:
                url = candidate.get("url")
                if (
                    source_platform(url or "") != platform
                    or creator_key(url or "") in seen
                    or not valid_creator(candidate)
                ):
                    continue
                chosen.append(candidate)
                seen.add(creator_key(url))
                covered.add(candidate["topic"])
                break
            if len(chosen) >= limit:
                return chosen
    for diverse in (True, False):
        for _, candidate in ordered:
            url = candidate.get("url")
            if creator_key(url or "") in seen or not valid_creator(candidate):
                continue
            if diverse and candidate["topic"] in covered:
                continue
            chosen.append(candidate)
            seen.add(creator_key(url))
            covered.add(candidate["topic"])
            if len(chosen) >= limit:
                return chosen
    return chosen


def text_teacher_request(request):
    original = request.model_dump(mode="json")
    content = request.content.model_copy(
        update={
            "title": normalize_text(request.content.title or ""),
            "description": normalize_text(request.content.description or ""),
            "caption": normalize_text(request.content.caption or ""),
            "text": normalize_text(request.content.text or ""),
            # A standalone video must retain its source video reference to remain valid.
            "media": [asset for asset in request.content.media if asset.kind == "video"],
        }
    )
    clean = PreparationRequest.model_validate(
        request.model_copy(update={"content": content, "extractions": []}).model_dump(mode="json")
    )
    return clean, original


def labeling_keys(clean):
    def key(request):
        return digest(
            {
                "content": request.content.content_key,
                "revision": request.content.source_revision,
                "input": prepare(request).input_version,
            }
        )

    legacy = clean.model_copy(update={"content": clean.content.model_copy(update={"media": []})})
    return key(clean), key(legacy)


def repair_text_views(ledger, settings, directory):
    """Repair only schema metadata when the exact teacher API payload is unchanged."""
    teacher = BeeknoeeAnnotator(settings, directory)
    tree = load_taxonomy("draft-0.2")
    ledger.connection.execute(
        "CREATE TABLE IF NOT EXISTS contract_repairs (key TEXT PRIMARY KEY, old_proposal TEXT, reason TEXT)"
    )
    repaired = 0
    for key, raw in ledger.connection.execute(
        "SELECT key,proposal FROM calls WHERE proposal IS NOT NULL"
    ).fetchall():
        proposal = json.loads(raw)
        try:
            PreparationRequest.model_validate(proposal["request"])
            continue
        except ValueError:
            pass
        original = PreparationRequest.model_validate(proposal["original_request"])
        fixed, _ = text_teacher_request(original)
        legacy = fixed.model_copy(
            update={"content": fixed.content.model_copy(update={"media": []})}
        )
        if legacy.model_dump(mode="json") != proposal["request"]:
            raise ValueError("Cannot establish original teacher view")
        if teacher.payload(legacy, tree) != teacher.payload(fixed, tree):
            raise ValueError("Teacher payload changed; cannot repair without new authorization")
        repaired_proposal = json.loads(raw)
        repaired_proposal["request"] = fixed.model_dump(mode="json")
        analysis = repaired_proposal["result"]["analysis"]
        old_input = analysis["input_version"]
        analysis["input_version"] = prepare(fixed).input_version
        AnalysisValidationRequest(request=fixed, analysis=analysis)
        repaired_proposal["request_contract_repair"] = {
            "policy": "retain-original-video-reference-v2",
            "teacher_payload_unchanged": True,
            "original_input_version": old_input,
            "original_journal_key": key,
        }
        with ledger.connection:
            ledger.connection.execute(
                "INSERT OR IGNORE INTO contract_repairs VALUES (?,?,?)",
                (key, raw, "identical_teacher_payload; source_reference_restored"),
            )
            ledger.connection.execute(
                "UPDATE calls SET proposal=? WHERE key=?",
                (json.dumps(repaired_proposal, ensure_ascii=False), key),
            )
        repaired += 1
    return repaired


def promotion_free(model, now):
    return (
        now < PROMO_END
        and model.get("model_id") == MODEL
        and model.get("discount", {}).get("percent") == 100
    )


class FreeTeacherOfferUnavailable(RuntimeError):
    """The configured teacher no longer qualifies for free requests."""


def check_free_offer(settings):
    headers = {"Authorization": "Bearer " + settings.credential, "User-Agent": "kol-autotrain/1.0"}
    with httpx.Client(timeout=30, follow_redirects=False, trust_env=False) as client:
        response = client.get(settings.base_url + "/management/models/text", headers=headers)
    if response.status_code != 200:
        raise RuntimeError("Cannot verify free teacher model")
    selected = next((m for m in response.json().get("data", []) if m.get("model_id") == MODEL), {})
    if not promotion_free(selected, datetime.now(timezone.utc)):
        raise FreeTeacherOfferUnavailable("Free promotion unavailable; paid fallback disabled")
    return {
        "model": MODEL,
        "discount_percent": 100,
        "rate_limits": selected.get("rate_limits"),
        "checked_at": time.time(),
    }


class LabelLedger:
    """A committed HTTP reservation is never automatically repeated, even after a crash."""

    def __init__(self, path, cap):
        self.connection = sqlite3.connect(path, timeout=30)
        # The dashboard and supervisor read while this single campaign writes.
        # WAL allows those readers to retain snapshots without blocking commits.
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA synchronous=FULL")
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS calls (key TEXT PRIMARY KEY, round INTEGER, "
            "reserved_at REAL, proposal TEXT, error TEXT)"
        )
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS batches (id TEXT PRIMARY KEY, round INTEGER, reserved_at REAL, item_count INTEGER, usage TEXT, error TEXT)"
        )
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS batch_items (key TEXT PRIMARY KEY, batch_id TEXT)"
        )
        self.connection.commit()
        self.cap = cap

    def reserve(self, key, round_number):
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            old = self.connection.execute(
                "SELECT proposal,error FROM calls WHERE key=?", (key,)
            ).fetchone()
            if old:
                return False
            if http_reservations(self.connection) >= self.cap:
                raise RuntimeError("Campaign API cap reached")
            self.connection.execute(
                "INSERT INTO calls VALUES (?,?,?,NULL,NULL)", (key, round_number, time.time())
            )
        return True

    def reserve_batch(self, keys, round_number):
        if not 1 <= len(keys) <= 10 or len(set(keys)) != len(keys):
            raise ValueError("Invalid batch membership")
        identifier = digest({"keys": keys, "round": round_number, "batch_policy": "v1"})
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            if any(
                self.connection.execute("SELECT 1 FROM calls WHERE key=?", (key,)).fetchone()
                for key in keys
            ):
                return None
            if http_reservations(self.connection) >= self.cap:
                raise RuntimeError("Campaign API cap reached")
            now = time.time()
            self.connection.execute(
                "INSERT INTO batches (id,round,reserved_at,item_count) VALUES (?,?,?,?)",
                (identifier, round_number, now, len(keys)),
            )
            for key in keys:
                self.connection.execute(
                    "INSERT INTO calls VALUES (?,?,?,NULL,NULL)", (key, round_number, now)
                )
                self.connection.execute("INSERT INTO batch_items VALUES (?,?)", (key, identifier))
        return identifier

    def save_batch_results(self, identifier, items, usage=None, error=None):
        with self.connection:
            self.connection.execute(
                "UPDATE batches SET usage=?,error=? WHERE id=?",
                (json.dumps(usage or {}), error, identifier),
            )
            self.connection.executemany(
                "UPDATE calls SET proposal=?,error=? WHERE key=?",
                [
                    (
                        json.dumps(proposal, ensure_ascii=False) if proposal else None,
                        item_error,
                        key,
                    )
                    for key, proposal, item_error in items
                ],
            )

    def save(self, key, proposal=None, error=None):
        with self.connection:
            self.connection.execute(
                "UPDATE calls SET proposal=?,error=? WHERE key=?",
                (json.dumps(proposal, ensure_ascii=False) if proposal else None, error, key),
            )

    def proposals(self, round_number=None):
        sql = "SELECT proposal FROM calls WHERE proposal IS NOT NULL"
        params = ()
        if round_number is not None:
            sql += " AND round=?"
            params = (round_number,)
        return [
            json.loads(row[0]) for row in self.connection.execute(sql + " ORDER BY rowid", params)
        ]


def assert_locked(previous, current):
    old = {row["content_key"]: row for row in rows(previous / "dataset.jsonl")}
    new = {row["content_key"]: row for row in rows(current / "dataset.jsonl")}
    for key, row in old.items():
        if key not in new or any(value != new[key].get(field) for field, value in row.items()):
            raise ValueError("Existing replay/evaluation example changed")


def filter_duplicate_proposals(proposals, previous):
    old = rows(previous / "dataset.jsonl")
    old_keys = {r["content_key"] for r in old}
    words = [set(re.findall(r"\w+", r["text"].casefold())) for r in old]
    kept = []
    tree = load_taxonomy("draft-0.2")
    for proposal in proposals:
        if proposal["result"]["analysis"]["status"] != "classified":
            continue
        request = proposal["request"]
        # Same feature construction as training_rows, without treating creator ID as a feature.
        from kol.multimodal import PreparationRequest

        prepared = prepare(PreparationRequest.model_validate(request))
        texts = list(
            dict.fromkeys(normalize_text(b.text) for b in prepared.text_blocks if b.text.strip())
        )
        texts = [
            text for text in texts if not any(text != other and text in other for other in texts)
        ]
        text = "\n".join(texts)
        key = proposal["result"]["analysis"]["content_key"]
        tokens = set(re.findall(r"\w+", text.casefold()))
        duplicate = key in old_keys or any(
            digest(text.casefold()) == row["text_digest"]
            or (
                min(len(tokens), len(wordset)) >= 6
                and len(tokens & wordset) / len(tokens | wordset) >= 0.85
            )
            for row, wordset in zip(old, words)
        )
        if (
            not duplicate
            and text
            and proposal["result"]["analysis"]["taxonomy_version"] == tree.version
        ):
            kept.append(proposal)
    return kept


def child_alive(record):
    """Check our recorded Windows child without os.kill(pid, 0), which is unsafe on Windows."""
    from ctypes import wintypes

    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    handle = kernel.OpenProcess(0x1000, False, record["pid"])
    if not handle:
        return False
    try:
        exit_code = wintypes.DWORD()
        if not kernel.GetExitCodeProcess(handle, ctypes.byref(exit_code)) or exit_code.value != 259:
            return False
        size = wintypes.DWORD(32768)
        name = ctypes.create_unicode_buffer(size.value)
        if not kernel.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size)):
            return True  # Fail closed rather than duplicate a process we cannot inspect.
        executable = Path(record["executable"]).resolve()
        allowed = {executable}
        venv_config = executable.parent.parent / "pyvenv.cfg"
        if venv_config.exists():
            for line in venv_config.read_text(encoding="utf-8").splitlines():
                key, separator, value = line.partition("=")
                if separator and key.strip() == "home":
                    allowed.add((Path(value.strip()) / executable.name).resolve())
        return Path(name.value).resolve() in allowed
    finally:
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel.CloseHandle(handle)


def command(args, log, timeout, stop_file, training_output=None):
    start = time.monotonic()
    process_file = log.with_suffix(".process.json")
    if process_file.exists():
        previous = json.loads(process_file.read_text(encoding="utf-8"))
        rejoined = False
        while child_alive(previous):
            rejoined = True
            if training_output and stop_file.exists():
                (training_output / "stop.request").touch()
            if time.monotonic() - start > timeout or (stop_file.exists() and not training_output):
                raise RuntimeError("Existing stage still active; refusing duplicate")
            time.sleep(2)
        if rejoined:
            return 0  # Callers must validate stage artifacts, not infer success from this code.
    with log.open("ab", buffering=0) as stream:
        child = subprocess.Popen(
            [str(arg) for arg in args],
            cwd=ROOT,
            stdout=stream,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        write(
            process_file, {"pid": child.pid, "started_at": time.time(), "executable": str(args[0])}
        )
        while child.poll() is None:
            stop = stop_file.exists() or time.monotonic() - start > timeout
            if stop:
                if training_output:
                    (training_output / "stop.request").touch()
                else:
                    child.terminate()
                    child.wait(timeout=20)
                    raise RuntimeError("Stage cancelled or time budget exceeded")
            time.sleep(2)
        if stop_file.exists():
            raise RuntimeError("Campaign stopped")
        return child.returncode


def verify_teacher_usage(settings):
    with httpx.Client(timeout=30, trust_env=False, follow_redirects=False) as client:
        usage = client.get(
            settings.base_url + "/management/usage?limit=5",
            headers={
                "Authorization": "Bearer " + settings.credential,
                "User-Agent": "kol-autotrain/1.0",
            },
        )
    if usage.status_code != 200:
        raise RuntimeError("Teacher usage verification failed")
    recent = [
        u
        for u in usage.json().get("data", [])
        if u.get("model", "").rsplit("/", 1)[-1] == MODEL.rsplit("/", 1)[-1]
    ]
    if any(u.get("costVND", 0) > 0 for u in recent):
        raise RuntimeError("Teacher reports a charge; campaign halted")


def annotations(
    requests, directory, ledger, settings, round_number, stop_file, deadline=None, batch_size=1
):
    if batch_size > 1:
        return annotations_batched(
            requests, directory, ledger, settings, round_number, stop_file, deadline, batch_size
        )
    tree = load_taxonomy("draft-0.2")
    teacher = BeeknoeeAnnotator(settings, directory)
    for request in requests:
        check_annotation_stop(stop_file, deadline)
        clean, original = text_teacher_request(request)
        if not prepare(clean).text_blocks:
            continue
        key, legacy_key = labeling_keys(clean)
        if ledger.connection.execute(
            "SELECT 1 FROM calls WHERE key IN (?,?)", (key, legacy_key)
        ).fetchone():
            continue
        offer = check_free_offer(settings)
        write(directory / "teacher-offer.json", offer)
        if not ledger.reserve(key, round_number):
            continue
        try:
            result = teacher.infer(clean, tree, teacher.payload(clean, tree))
            proposal = {
                "label_origin": "llm_proposal",
                "label_acceptance": "automatic",
                "review_status": "not_requested",
                "source_revision": clean.content.source_revision,
                "data_origin": clean.content.data_origin,
                "request": clean.model_dump(mode="json"),
                "original_request": original,
                "teacher_input_policy": "normalized-source-text-only-v1",
                "result": result,
            }
        except Exception as exc:
            # The reservation remains used; no HTTP retry or alternate paid model.
            code = getattr(exc, "code", type(exc).__name__)
            ledger.save(key, error=code)
            if getattr(exc, "quota", False) or code not in {
                "beeknoee_invalid_result",
                "beeknoee_incomplete_output",
                "beeknoee_stream_limit",
            }:
                raise RuntimeError("Teacher stopped; see safe annotation journal") from None
        else:
            ledger.save(key, proposal=proposal)
        write_rows(directory / "labels.jsonl", ledger.proposals(round_number))
        verify_teacher_usage(settings)
        time.sleep(2)
    return ledger.proposals(round_number)


def annotations_batched(
    requests, directory, ledger, settings, round_number, stop_file, deadline, batch_size
):
    if not 1 <= batch_size <= 10:
        raise ValueError("Batch size must be 1..10")
    tree = load_taxonomy("draft-0.2")
    teacher = BeeknoeeBatchAnnotator(settings, directory)
    pending, seen = [], set()
    for request in requests:
        clean, original = text_teacher_request(request)
        key, legacy = labeling_keys(clean)
        if key in seen or not prepare(clean).text_blocks:
            continue
        seen.add(key)
        if ledger.connection.execute(
            "SELECT 1 FROM calls WHERE key IN (?,?)", (key, legacy)
        ).fetchone():
            continue
        pending.append((clean, original, key))
    progress_path = directory / "batch-progress.json"
    size = batch_size
    if progress_path.exists():
        previous_size = json.loads(progress_path.read_text(encoding="utf-8")).get("batch_size")
        if type(previous_size) is int and 1 <= previous_size <= batch_size:
            size = previous_size
    completed, successful_batches, consecutive_connection_failures = 0, 0, 0
    started = time.time()

    def defer_pending(
        *, budget_exhausted=False, free_offer_unavailable=False, stopped_by_user=False
    ):
        retain_pending(directory, [x[1] for x in pending])
        write(
            progress_path,
            {
                "http_requests": http_reservations(ledger.connection),
                "batch_size": size,
                "pending_this_process": len(pending),
                "budget_exhausted": budget_exhausted,
                "free_offer_unavailable": free_offer_unavailable,
                "stopped_by_user": stopped_by_user,
            },
        )

    while pending:
        check_annotation_stop(stop_file, deadline)
        if (directory / "stop-labeling.request").exists():
            defer_pending(stopped_by_user=True)
            break
        if http_reservations(ledger.connection) >= ledger.cap:
            defer_pending(budget_exhausted=True)
            break
        group = pending[:size]
        while True:
            try:
                body = teacher.batch_payload([x[0] for x in group], tree)
                break
            except ValueError:
                if len(group) == 1:
                    # No content truncation or HTTP reservation for an oversized local input.
                    with (directory / "batch-skipped.jsonl").open("a", encoding="utf-8") as stream:
                        stream.write(
                            json.dumps({"key": group[0][2], "reason": "batch_input_limit"}) + "\n"
                        )
                    pending.pop(0)
                    group = []
                    break
                group = group[: max(1, len(group) // 2)]
        if not group:
            continue
        try:
            write(directory / "teacher-offer.json", check_free_offer(settings))
        except FreeTeacherOfferUnavailable:
            defer_pending(free_offer_unavailable=True)
            break
        identifier = ledger.reserve_batch([x[2] for x in group], round_number)
        pending = pending[len(group) :]
        if not identifier:
            continue
        fatal, usage, batch_error = None, None, None
        try:
            results, usage = teacher.infer_batch([x[0] for x in group], tree, body)
        except Exception as exc:
            code = getattr(exc, "code", type(exc).__name__)
            batch_error = code
            results = [(None, code)] * len(group)
            if code == "beeknoee_connection_failed_no_retry":
                consecutive_connection_failures += 1
                if consecutive_connection_failures >= 3:
                    fatal = RuntimeError("Batch teacher connection repeatedly failed")
            elif getattr(exc, "quota", False) or code not in {
                "beeknoee_incomplete_output",
                "beeknoee_invalid_batch",
                "beeknoee_stream_limit",
            }:
                fatal = RuntimeError("Batch teacher stopped; inspect safe journal")
            else:
                size = max(1, len(group) // 2)
        if batch_error != "beeknoee_connection_failed_no_retry":
            consecutive_connection_failures = 0
        if batch_error or any(error for _, error in results) or len(group) != size:
            successful_batches = 0
        else:
            successful_batches += 1
            if successful_batches == 3 and size < batch_size:
                size = min(batch_size, size * 2)
                successful_batches = 0
        items = []
        for index, ((clean, original, key), (result, error)) in enumerate(zip(group, results)):
            proposal = (
                None
                if error
                else {
                    "label_origin": "llm_proposal",
                    "label_acceptance": "automatic",
                    "review_status": "not_requested",
                    "source_revision": clean.content.source_revision,
                    "data_origin": clean.content.data_origin,
                    "request": clean.model_dump(mode="json"),
                    "original_request": original,
                    "teacher_input_policy": "normalized-source-text-only-v1",
                    "annotation_batch": {
                        "id": identifier,
                        "item_id": f"p{index}",
                        "size": len(group),
                    },
                    "result": result,
                }
            )
            items.append((key, proposal, error))
        ledger.save_batch_results(identifier, items, usage=usage, error=batch_error)
        completed += len(group)
        write_rows(directory / "labels.jsonl", ledger.proposals(round_number))
        write(
            progress_path,
            {
                "http_requests": http_reservations(ledger.connection),
                "batch_size": size,
                "last_batch_items": len(group),
                "items_completed_this_process": completed,
                "pending_this_process": len(pending),
                "elapsed_seconds": time.time() - started,
            },
        )
        verify_teacher_usage(settings)
        if fatal:
            raise fatal
        time.sleep(10 * consecutive_connection_failures if consecutive_connection_failures else 2)
    return ledger.proposals(round_number)


def load_builder():
    spec = importlib.util.spec_from_file_location(
        "autotrain_bundle_builder", ROOT / "scripts/build-colab-bundle.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def train_colab(
    directory,
    dataset,
    combined,
    training_root,
    stop_file,
    *,
    epochs=8,
    hierarchy=True,
    broad_frozen=False,
):
    archive = directory / "bundle/training.zip"
    if not archive.exists() or not (archive.parent / "export.json").exists():
        options = {}
        if hierarchy:
            from kol.hierarchy_data import build as project_hierarchy

            detail = directory / "phobert-hierarchy-dataset"
            if not detail.exists():
                project_hierarchy(dataset, combined, detail)
            options = {
                "experiment": {"method": "phobert-hierarchical-v1", "dev_only": True},
                "hierarchy_dataset": detail,
            }
            if broad_frozen:
                options["experiment"]["broad_frozen"] = True
        load_builder().build(
            ROOT, training_root, dataset=dataset, archive=archive, write_notebook=False, **options
        )
    exported = json.loads((archive.parent / "export.json").read_text(encoding="utf-8"))
    training_output = directory / "training"
    for path in (
        list(training_root.glob("automated-runs/*/run.json"))
        + list(training_root.glob("autolearn/*/round-*/training/run.json"))
        + list(training_root.glob("continual/*/phobert-bootstrap*/training/run.json"))
    ):
        prior = json.loads(path.read_text(encoding="utf-8"))
        if path.parent != training_output and not prior.get("cleanup_confirmed"):
            raise RuntimeError("Another Colab runtime requires inspection before allocating GPU")
    training_output.mkdir(exist_ok=True)
    if stop_file.exists():
        raise RuntimeError("Stop requested before Colab allocation")
    code = command(
        [
            Path(os.environ["LOCALAPPDATA"]) / "kol-colab-control/venv/Scripts/python.exe",
            ROOT / "scripts/colab-training.py",
            "run",
            "--bundle",
            archive,
            "--bundle-sha256",
            exported["sha256"],
            "--output",
            training_output,
            "--epochs",
            str(epochs),
            "--max-hours",
            "3",
        ],
        directory / "training.log",
        3 * 3600 + 300,
        stop_file,
        training_output,
    )
    if code:
        raise RuntimeError("Colab training requires attention; artifacts preserved")
    result = json.loads((training_output / "run.json").read_text(encoding="utf-8"))
    if result.get("state") != "finished" or not result.get("cleanup_confirmed"):
        raise RuntimeError("Colab result or runtime cleanup is incomplete")
    return result


def no_gain_streak(rounds):
    count = 0
    for item in reversed(rounds):
        if not item.get("done"):
            continue
        if item.get("improved"):
            break
        count += 1
    return count


def used_creator_urls(root):
    return {
        row["url"]
        for path in root.glob("round-*/selected-creators.json")
        for row in json.loads(path.read_text(encoding="utf-8"))
    }


def retain_pending(directory, requests):
    path = directory / "pending-annotation.jsonl"
    pending = rows(path) if path.exists() else []
    unique = {digest(item): item for item in pending + requests}
    write_rows(path, list(unique.values()))


def creator_history(root):
    """Count unique original posts per profile in our existing raw runs."""
    observations, profiles, attempts = {}, {}, {}
    for selection in sorted(root.glob("*/round-*/selected-creators.json")):
        for index, creator in enumerate(json.loads(selection.read_text(encoding="utf-8"))):
            key = creator_key(creator["url"])
            profiles.setdefault(key, creator)
            records = selection.parent / "raw" / f"creator-{index:02}" / "content.jsonl"
            if not records.exists():
                continue
            collected = rows(records)
            manifest = records.parent / "manifest.json"
            stamp = (manifest if manifest.exists() else records).stat().st_mtime
            if stamp > attempts.get(key, {}).get("at", 0):
                attempts[key] = {
                    "at": stamp,
                    "added": len(collected),
                    "limit": creator.get("crawl_limit", 0),
                    "target": creator.get("history_records", 0) + creator.get("crawl_limit", 0),
                }
            for row in collected:
                if row.get("source") and row.get("source_id"):
                    observations.setdefault(key, set()).add((row["source"], str(row["source_id"])))
    return {
        key: {"creator": profiles[key], "count": len(values), "last_attempt": attempts.get(key, {})}
        for key, values in observations.items()
    }


def backfill_ready(info, target, now=None, *, continuous=False):
    if info.get("count", 0) <= 0 or (not continuous and info["count"] >= target):
        return False
    attempt = info.get("last_attempt", {})
    exhausted = (continuous or attempt.get("target", 0) >= target) and attempt.get(
        "added", 0
    ) < attempt.get("limit", 0)
    return not (exhausted and (time.time() if now is None else now) - attempt.get("at", 0) < 86400)


def annotation_backlog(root, current):
    reserved = set()
    for journal in root.glob("*/teacher.sqlite3"):
        with sqlite3.connect(journal.resolve().as_uri() + "?mode=ro", uri=True) as connection:
            reserved.update(row[0] for row in connection.execute("SELECT key FROM calls"))
    selected, seen = [], set()
    for path in sorted(root.glob("*/round-*/pending-annotation.jsonl")):
        if path.parent == current:
            continue
        for row in rows(path):
            request = PreparationRequest.model_validate(row)
            key, legacy = labeling_keys(text_teacher_request(request)[0])
            if key not in reserved and legacy not in reserved and key not in seen:
                selected.append(request)
                seen.add(key)
    return selected


def crawl_seconds(limit):
    return max(480, min(3600, 120 + 12 * limit))


def resume_no_gain(state, rounds, now):
    """Explicit continuation only into already-budgeted, unfinished rounds."""
    if (
        state.get("state") != "finished"
        or state.get("stop_reason") != "no_dev_improvement"
        or sum(bool(r.get("done")) for r in state["rounds"]) >= rounds
        or now >= campaign_deadline(state)
    ):
        raise ValueError("No budgeted no-gain continuation is available")
    state.setdefault("policy_history", []).append(
        {
            "at": now,
            "previous_patience": state.get("no_gain_patience", 1),
            "previous_stop_reason": state["stop_reason"],
            "new_patience": 2,
        }
    )
    state.update(state="prepared", no_gain_patience=2)
    state.pop("stop_reason", None)


def execute_campaign(args):
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    with run_lock(root):
        return campaign(args, root)


def train_lexical(directory, dataset, baseline_metrics, training_root, stop_file):
    output = directory / "lexical"
    if not (output / "metrics.json").exists():
        code = command(
            [
                training_root / "venv/Scripts/python.exe",
                ROOT / "scripts/lexical-training.py",
                "--dataset",
                dataset,
                "--baseline-metrics",
                baseline_metrics,
                "--output",
                output,
                "--dev-only",
            ],
            directory / "lexical.log",
            1800,
            stop_file,
        )
        if code:
            raise RuntimeError("Lexical training needs attention")
    report = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
    progress = json.loads((output / "status.json").read_text(encoding="utf-8"))
    if progress.get("state") != "finished" or report.get("test") is not None:
        raise ValueError("Incomplete or unexpected lexical evaluation")
    return {
        "dev_micro_f1": (report.get("dev") or report["baseline_dev"])["micro_f1"],
        "best_checkpoint_dir": str(output / "best-model") if report.get("selected") else None,
        "metrics": str(output / "metrics.json"),
    }


def train_hierarchy(directory, router, training_root, stop_file):
    output = directory / "hierarchy"
    if not (output / "metrics.json").exists():
        code = command(
            [
                training_root / "venv/Scripts/python.exe",
                ROOT / "scripts/hierarchical-training.py",
                "--round",
                directory,
                "--router",
                router,
                "--output",
                output,
                "--registry",
                training_root / "hierarchy/best.json",
            ],
            directory / "hierarchy.log",
            1800,
            stop_file,
            directory,
        )
        if code:
            raise RuntimeError("Hierarchical training needs attention")
    state = json.loads((output / "status.json").read_text(encoding="utf-8"))
    report = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
    if state.get("state") != "finished" or report.get("test") is not None:
        raise ValueError("Hierarchy result is incomplete or evaluated test unexpectedly")
    return str(output / "metrics.json")


def campaign(args, root):
    training_root = Path(os.environ["LOCALAPPDATA"]) / "kol-phobert"
    initial_dataset = ROOT / "data/training/phobert-broad-v1-20261219"
    initial_labels = ROOT / "data/annotations/drive-all-fast-auto-20261219/labels.jsonl"
    seed_round = getattr(args, "seed_round", None)
    method = getattr(args, "training_method", "colab")
    if seed_round:
        initial_dataset = seed_round / "dataset"
        initial_labels = seed_round / "combined-labels.jsonl"
    topics = json.loads((ROOT / "config/autotrain-topics.json").read_text(encoding="utf-8"))
    state_path = root / "campaign.json"
    prior_identity = (
        json.loads(state_path.read_text(encoding="utf-8"))["identity"]
        if state_path.exists()
        else None
    )
    hierarchy_enabled = getattr(args, "hierarchy", None)
    if hierarchy_enabled is None:
        hierarchy_enabled = (
            method == "lexical"
            and bool(seed_round)
            and (
                prior_identity is None
                or prior_identity.get("hierarchy_training") == "conditional-v1"
            )
        )
    platforms = getattr(args, "platforms", None) or (
        prior_identity.get("platforms", ["youtube"])
        if prior_identity is not None
        else ["youtube", "tiktok", "facebook", "instagram"]
        if method == "lexical" or bool(seed_round)
        else ["youtube"]
    )
    identity = {
        "rounds": args.rounds,
        "creators": args.creators,
        "posts_per_creator": args.posts,
        "max_posts": args.max_posts,
        "api_cap": args.api_cap,
        "epochs": args.epochs,
        "teacher": MODEL,
        "dataset": file_digest(initial_dataset / "manifest.json"),
        "labels": file_digest(initial_labels),
        "topics": digest(topics),
    }
    if getattr(args, "batch_size", 1) > 1:
        identity["batch_size"] = args.batch_size
    saved_requests = getattr(args, "saved_requests", False)
    if saved_requests:
        identity["saved_requests"] = file_digest(root / "round-01/requests.jsonl")
        recovered = root / "round-01/recovered-proposals.jsonl"
        if recovered.exists():
            identity["recovered_proposals"] = file_digest(recovered)
    if getattr(args, "backfill_known", False):
        identity["creator_depth_target"] = args.posts
    if getattr(args, "continue_known", False):
        identity["creator_crawl_mode"] = "incremental-v1"
        identity.pop("creator_depth_target", None)
    if hierarchy_enabled:
        identity["hierarchy_training"] = (
            "conditional-v1" if method == "lexical" else "phobert-linear-heads-v1"
        )
    if seed_round or method != "colab":
        identity.update(
            training_method=method,
            seed_round=str(seed_round),
            baseline_metrics=file_digest(args.baseline_metrics),
            query_variant=getattr(args, "query_variant", 0),
            exclude_history=bool(getattr(args, "exclude_history", False)),
        )
    if platforms != ["youtube"]:
        identity["platforms"] = platforms
        identity["social_config"] = file_digest(ROOT / "config/autotrain-social-creators.json")
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
        if state["identity"] != identity:
            raise ValueError("Campaign identity changed; use new output")
    else:
        state = {
            "identity": identity,
            "created_at": time.time(),
            "state": "prepared",
            "rounds": [],
            "best_dev_micro_f1": (
                json.loads(args.baseline_metrics.read_text(encoding="utf-8"))["dev"]["micro_f1"]
                if method == "lexical"
                else 0.604982206405694
            ),
            "no_gain_patience": 2,
        }
        write(state_path, state)
    if args.action == "plan":
        write(
            root / "plan.json",
            {
                "identity": identity,
                "ranking": rank_topics(initial_dataset, topics),
                "source_mode": "public-profile-metadata",
                "platforms": platforms,
                "new_media_download": False,
                "calls_made": 0,
                "training_jobs_max": args.rounds,
                "gpu_hours_max": args.rounds * 3,
            },
        )
        print(json.dumps(json.loads((root / "plan.json").read_text(encoding="utf-8")), indent=2))
        return 0
    if getattr(args, "resume_no_gain", False):
        resume_no_gain(state, args.rounds, time.time())
        write(state_path, state)
    if state["state"] == "finished":
        print("Campaign is finished; no new work started.", flush=True)
        return 0
    stop_file = root / "stop.request"
    stop_file.unlink(missing_ok=True)
    ledger = LabelLedger(root / "teacher.sqlite3", args.api_cap)
    settings = BeeknoeeSettings.load(ROOT / ".env.beeknoee")
    if settings.model != MODEL or not settings.credential:
        raise RuntimeError("Exact configured DeepSeek model is required")
    repair_text_views(ledger, settings, root)
    initial_seen = {r["result"]["analysis"]["content_key"] for r in rows(initial_labels)}
    previous = initial_dataset
    all_labels = initial_labels

    def status(stage, **extra):
        state.update({"state": "running", "stage": stage, "heartbeat_at": time.time(), **extra})
        write(state_path, state)
        with (root / "events.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"stage": stage, "at": time.time(), **extra}) + "\n")
        print(json.dumps({"stage": stage, **extra}), flush=True)

    state.pop("error_type", None)
    state.pop("error_reason", None)
    try:
        for number in range(1, args.rounds + 1):
            if time.time() >= campaign_deadline(state):
                raise CampaignDeadlineExceeded("Campaign time budget exhausted")
            directory = root / f"round-{number:02}"
            directory.mkdir(exist_ok=True)
            if len(state["rounds"]) < number:
                state["rounds"].append({"number": number})
            round_state = state["rounds"][number - 1]
            if round_state.get("done"):
                previous = directory / "dataset"
                all_labels = directory / "combined-labels.jsonl"
                continue
            if shutil.disk_usage(root).free < MIN_CAMPAIGN_FREE_BYTES:
                status("reclaiming_storage", round=number)
                reclaim_finished_checkpoints(
                    training_root, root, stop_file, campaign_deadline(state)
                )
                check_annotation_stop(stop_file, campaign_deadline(state))
                if shutil.disk_usage(root).free < MIN_CAMPAIGN_FREE_BYTES:
                    raise CampaignDiskSpaceError("Need at least 12 GiB free on campaign drive")
            if stop_file.exists():
                raise RuntimeError("Campaign stopped")
            if not saved_requests:
                status("selecting_creators", round=number)
            coverage_path = directory / "coverage.json"
            if saved_requests:
                ranking = []
            elif coverage_path.exists():
                ranking = json.loads(coverage_path.read_text(encoding="utf-8"))
            else:
                ranking = rank_topics(previous, topics)
                if hierarchy_enabled:
                    ranking = target_child_queries(
                        ranking,
                        training_root
                        / (
                            "hierarchy/best.json"
                            if method == "lexical"
                            else "hierarchy/phobert-latest.json"
                        ),
                        getattr(args, "query_variant", 0),
                    )
                write(coverage_path, ranking)
            selection_path = directory / "selected-creators.json"
            if not saved_requests and not selection_path.exists():
                candidates = []
                if any(p != "youtube" for p in platforms):
                    candidates, diagnostics = social_candidates(
                        Path(args.crawler_python).parent.parent.parent,
                        ROOT / "config/autotrain-social-creators.json",
                        platforms,
                        training_root / "platform-probes",
                        project_history=training_root / "autolearn",
                    )
                    write(directory / "platform-discovery.json", diagnostics)
                for item in ranking[: args.creators]:
                    if "youtube" not in platforms:
                        break
                    output = directory / ("search-" + item["topic"] + ".json")
                    if not output.exists():
                        command(
                            [
                                args.crawler_python,
                                ROOT / "scripts/autotrain-source.py",
                                "discover",
                                "--query",
                                item["query"]
                                + (
                                    [
                                        "",
                                        " Việt Nam",
                                        " hướng dẫn",
                                        " chia sẻ kinh nghiệm",
                                        " kiến thức",
                                        " thực tế",
                                    ][getattr(args, "query_variant", 0) % 6]
                                ),
                                "--output",
                                output,
                                *(
                                    ["--search-limit", "8"]
                                    if getattr(args, "exclude_history", False)
                                    else []
                                ),
                            ],
                            directory / ("search-" + item["topic"] + ".log"),
                            120,
                            stop_file,
                        )
                    if output.exists():
                        candidates += [
                            {**r, "topic": item["topic"]}
                            for r in json.loads(output.read_text(encoding="utf-8"))
                        ]
                used = used_creator_urls(root)
                history = (
                    creator_history(root.parent) if getattr(args, "backfill_known", False) else {}
                )
                continuous = getattr(args, "continue_known", False)

                def ready(info):
                    return backfill_ready(info, args.posts, continuous=continuous)

                if getattr(args, "exclude_history", False):
                    used.update(
                        row["url"]
                        for path in root.parent.glob("*/round-*/selected-creators.json")
                        for row in json.loads(path.read_text(encoding="utf-8"))
                        if not ready(history.get(creator_key(row["url"]), {}))
                    )
                if history:
                    candidates = [
                        info["creator"]
                        for info in sorted(
                            history.values(), key=lambda h: h.get("last_attempt", {}).get("at", 0)
                        )
                        if ready(info)
                    ] + candidates
                selected = select_creators(
                    candidates, ranking, used, args.creators, platform_diversity=len(platforms) > 1
                )
                if getattr(args, "backfill_known", False):
                    selected = [
                        {
                            **c,
                            "history_records": history.get(creator_key(c["url"]), {}).get(
                                "count", 0
                            ),
                            "crawl_limit": max(
                                1,
                                args.posts
                                if continuous
                                else args.posts
                                - history.get(creator_key(c["url"]), {}).get("count", 0),
                            ),
                        }
                        for c in selected
                    ]
                write(selection_path, selected)
            selected = (
                [] if saved_requests else json.loads(selection_path.read_text(encoding="utf-8"))
            )
            if not saved_requests and not selected:
                status("no_verified_sources", state="finished", stop_reason="no_verified_sources")
                return 0
            if not saved_requests:
                status("crawling", selected_creators=len(selected))
            raw_inputs = []
            crawl_results = []
            for index, creator in enumerate(selected):
                crawl_id = f"creator-{index:02}"
                raw = directory / "raw" / crawl_id
                params = [
                    args.crawler_python,
                    ROOT / "scripts/autotrain-source.py",
                    "crawl",
                    creator["url"],
                    "--output-root",
                    directory / "raw",
                    "--storage",
                    "local",
                    "--run-id",
                    crawl_id,
                    "--limit-per-source",
                    str(creator.get("crawl_limit", args.posts)),
                    "--youtube-tabs",
                    "videos",
                    "shorts",
                    "--timeout",
                    "20",
                    "--retries",
                    "0",
                    "--no-wait-for-network",
                    "--request-delay",
                    "2",
                    "--download-workers",
                    "1",
                    "--upload-workers",
                    "1",
                    "--transfer-buffer-mb",
                    "50",
                ]
                if source_platform(creator["url"]) == "facebook":
                    params += [
                        "--max-scrolls",
                        str(max(5, creator.get("crawl_limit", args.posts))),
                        "--stale-scrolls",
                        "3",
                        "--scroll-delay",
                        "2",
                    ]
                if getattr(args, "backfill_known", False):
                    history_file = directory / "crawl-history-roots.json"
                    if history_file.exists():
                        roots = json.loads(history_file.read_text(encoding="utf-8"))
                    else:
                        tool_root = Path(args.crawler_python).parent.parent.parent
                        roots = sorted(
                            {
                                str(p)
                                for p in root.parent.glob("*/round-*/raw")
                                if p != directory / "raw"
                            }
                        )
                        roots += [
                            str(p)
                            for p in (tool_root / "data/raw", tool_root / ".cache/drive")
                            if p.exists()
                        ]
                        write(history_file, roots)
                    for previous_raw in roots:
                        params += ["--history-root", previous_raw]
                process_file = directory / f"crawl-{index:02}.process.json"
                active_child = process_file.exists() and child_alive(
                    json.loads(process_file.read_text(encoding="utf-8"))
                )
                if (raw / "content.jsonl").exists() and not active_child:
                    # Frozen completed metadata is reused; do not extend scope after a restart.
                    raw_inputs.append((raw / "content.jsonl", True))
                    crawl_results.append(
                        {
                            "url": creator["url"],
                            "platform": source_platform(creator["url"]),
                            "records": len(rows(raw / "content.jsonl")),
                            "state": "reused",
                        }
                    )
                    write(directory / "source-results.json", crawl_results)
                    continue
                code = command(
                    params,
                    directory / f"crawl-{index:02}.log",
                    crawl_seconds(creator.get("crawl_limit", args.posts)),
                    stop_file,
                )
                crawl_results.append(
                    {
                        "url": creator["url"],
                        "platform": source_platform(creator["url"]),
                        "records": len(rows(raw / "content.jsonl"))
                        if (raw / "content.jsonl").exists()
                        else 0,
                        "state": "completed" if code == 0 else "partial_or_blocked",
                    }
                )
                write(directory / "source-results.json", crawl_results)
                if (raw / "content.jsonl").exists():
                    raw_inputs.append((raw / "content.jsonl", True))
            requests, quarantine = read_inputs(raw_inputs)
            if getattr(args, "backfill_known", False):
                requests = annotation_backlog(root.parent, directory) + requests
            write(directory / "quarantine.json", quarantine)
            seen = initial_seen | {
                r["result"]["analysis"]["content_key"] for r in ledger.proposals()
            }
            remaining = args.max_posts - sum(
                r.get("new_contents", 0) for r in state["rounds"][: number - 1]
            )
            unique = {}
            for request in requests:
                if request.content.content_key not in seen:
                    unique.setdefault(request.content.content_key, request)
            available = list(unique.values())
            requests = available[:remaining]
            if getattr(args, "backfill_known", False) and len(available) > remaining:
                retain_pending(
                    directory, [r.model_dump(mode="json") for r in available[remaining:]]
                )
            # Immutable request selection allows annotation reservations to survive restarts.
            request_file = directory / "requests.jsonl"
            if request_file.exists():
                from kol.multimodal import PreparationRequest

                requests = [PreparationRequest.model_validate(r) for r in rows(request_file)]
                if saved_requests and len(requests) > args.max_posts:
                    raise ValueError("Saved requests exceed the campaign input limit")
            else:
                write_rows(request_file, [r.model_dump(mode="json") for r in requests])
            round_state["new_contents"] = len(requests)
            status("labeling", round=number, new_contents=len(requests))
            proposals = annotations(
                requests,
                directory,
                ledger,
                settings,
                number,
                stop_file,
                campaign_deadline(state),
                *([args.batch_size] if getattr(args, "batch_size", 1) > 1 else []),
            )
            if saved_requests and recovered.exists():
                proposals = proposals + rows(recovered)
            kept = filter_duplicate_proposals(proposals, previous)
            write_rows(directory / "accepted-ai-proposals.jsonl", kept)
            round_state["usable_new_labels"] = len(kept)
            if len(kept) < 10:
                status("finished", state="finished", stop_reason="fewer_than_10_usable_new_labels")
                return 0
            status("building_dataset", round=number)
            combined = directory / "combined-labels.jsonl"
            if not combined.exists():
                write_rows(combined, rows(all_labels) + kept)
            dataset = directory / "dataset"
            if not dataset.exists():
                build_dataset(combined, dataset, previous)
            assert_locked(previous, dataset)
            if method == "lexical":
                status("training_lexical", round=number)
                result = train_lexical(
                    directory, dataset, args.baseline_metrics, training_root, stop_file
                )
                round_state["metrics"] = result["metrics"]
                if hierarchy_enabled:
                    status("training_hierarchy", round=number)
                    router = result["best_checkpoint_dir"] or str(
                        args.baseline_metrics.parent / "best-model"
                    )
                    round_state["hierarchy_metrics"] = train_hierarchy(
                        directory, router, training_root, stop_file
                    )
            else:
                status("training_colab", round=number)
                result = train_colab(
                    directory,
                    dataset,
                    combined,
                    training_root,
                    stop_file,
                    epochs=args.epochs,
                    hierarchy=hierarchy_enabled,
                )
            score = result["dev_micro_f1"]
            improved = score > state["best_dev_micro_f1"]
            round_state.update(
                done=True,
                candidate_dev_micro_f1=score,
                improved=improved,
                checkpoint=result["best_checkpoint_dir"],
            )
            if improved:
                state["best_dev_micro_f1"] = score
                write(
                    root / "best-candidate.json",
                    {
                        "checkpoint": result["best_checkpoint_dir"],
                        "dev_micro_f1": score,
                        "selection_split": "dev",
                        "deployed": False,
                        "label_quality": "AI weak supervision; not human ground truth",
                    },
                )
            previous, all_labels = dataset, combined
            status("round_finished", round=number, improved=improved)
            if not improved and no_gain_streak(state["rounds"]) >= state.get("no_gain_patience", 1):
                status("finished", state="finished", stop_reason="no_dev_improvement")
                return 0
        status("finished", state="finished", stop_reason="round_budget_complete")
        return 0
    except Exception as exc:
        diagnostic = (
            {"error_reason": sqlite_failure_reason(exc)}
            if isinstance(exc, sqlite3.OperationalError)
            else {}
        )
        status(
            "needs_attention", state="needs_attention", error_type=type(exc).__name__, **diagnostic
        )
        return 1
    finally:
        ledger.connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "run", "status", "stop"])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--crawler-python",
        type=Path,
        default=Path("D:/Data/Project/tool/crawl-data-for-se363/.venv-win/Scripts/python.exe"),
    )
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--creators", type=int, default=6)
    parser.add_argument("--posts", type=int, default=10)
    parser.add_argument("--max-posts", type=int, default=200)
    parser.add_argument("--api-cap", type=int, default=200)
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--backfill-known", action="store_true")
    parser.add_argument("--continue-known", action="store_true")
    parser.add_argument("--hierarchy", action=argparse.BooleanOptionalAction, default=None)
    parser.add_argument("--resume-no-gain", action="store_true")
    parser.add_argument("--training-method", choices=["colab", "lexical"], default="colab")
    parser.add_argument("--seed-round", type=Path)
    parser.add_argument("--baseline-metrics", type=Path)
    parser.add_argument("--query-variant", type=int, default=0)
    parser.add_argument("--exclude-history", action="store_true")
    parser.add_argument(
        "--saved-requests",
        action="store_true",
        help="Use prepared round-01 requests without crawling",
    )
    parser.add_argument(
        "--platforms", nargs="+", choices=["youtube", "tiktok", "instagram", "facebook"]
    )
    args = parser.parse_args()
    if args.saved_requests and (not args.seed_round or args.rounds != 1):
        parser.error("--saved-requests requires a seed and exactly one round")
    if args.continue_known and not args.backfill_known:
        parser.error("--continue-known requires --backfill-known")
    if args.resume_no_gain and args.action != "run":
        parser.error("--resume-no-gain requires run")
    if (args.training_method == "lexical" or args.seed_round) and not args.baseline_metrics:
        parser.error("A seeded/lexical campaign needs --baseline-metrics")
    if args.action == "status":
        state = json.loads((args.output / "campaign.json").read_text(encoding="utf-8"))
        journal = args.output / "teacher.sqlite3"
        if journal.exists():
            with sqlite3.connect(journal) as connection:
                count = connection.execute(
                    "SELECT count(*),sum(proposal IS NOT NULL),sum(error IS NOT NULL) FROM calls"
                ).fetchone()
                state["annotation_progress"] = dict(zip(("reserved", "proposals", "errors"), count))
                state["annotation_progress"]["http_requests"] = http_reservations(connection)
        state["raw_records"] = sum(
            len(rows(path)) for path in args.output.glob("round-*/raw/*/content.jsonl")
        )
        print(json.dumps(state, indent=2))
        return 0
    if args.action == "stop":
        (args.output / "stop.request").touch()
        return 0
    if not (
        1 <= args.rounds <= 2
        and 1 <= args.creators <= 12
        and 1 <= args.posts <= 150
        and 1 <= args.max_posts <= (5000 if args.saved_requests else 1800)
        and 1 <= args.api_cap <= 1800
        and 1 <= args.batch_size <= 10
        and 1 <= args.epochs <= 8
    ):
        parser.error("Campaign exceeds bounded defaults")
    try:
        return execute_campaign(args)
    except Exception as exc:
        print("Campaign blocked: " + type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
