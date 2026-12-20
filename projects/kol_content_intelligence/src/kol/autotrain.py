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

from kol.beeknoee_annotation import BeeknoeeAnnotator, BeeknoeeSettings
from kol.colab_training import digest as file_digest
from kol.colab_training import run_lock, write
from kol.dataset_annotation import read_inputs
from kol.multimodal import AnalysisValidationRequest, PreparationRequest, digest, prepare
from kol.source_pool import creator_key, social_candidates, source_platform, valid_social
from kol.taxonomy import load_taxonomy
from kol.training_data import build as build_dataset
from kol.training_data import normalize_text

ROOT = Path(__file__).resolve().parents[4]
PROMO_END = datetime(2026, 12, 25, 17, tzinfo=timezone.utc)
MODEL = "bee-tok/deepseek-v4.1-flash-1214"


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


def check_free_offer(settings):
    headers = {"Authorization": "Bearer " + settings.credential, "User-Agent": "kol-autotrain/1.0"}
    with httpx.Client(timeout=30, follow_redirects=False, trust_env=False) as client:
        response = client.get(settings.base_url + "/management/models/text", headers=headers)
    if response.status_code != 200:
        raise RuntimeError("Cannot verify free teacher model")
    selected = next((m for m in response.json().get("data", []) if m.get("model_id") == MODEL), {})
    if not promotion_free(selected, datetime.now(timezone.utc)):
        raise RuntimeError("Free promotion unavailable; paid fallback disabled")
    return {
        "model": MODEL,
        "discount_percent": 100,
        "rate_limits": selected.get("rate_limits"),
        "checked_at": time.time(),
    }


class LabelLedger:
    """A committed HTTP reservation is never automatically repeated, even after a crash."""

    def __init__(self, path, cap):
        self.connection = sqlite3.connect(path)
        self.connection.execute("PRAGMA synchronous=FULL")
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS calls (key TEXT PRIMARY KEY, round INTEGER, "
            "reserved_at REAL, proposal TEXT, error TEXT)"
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
            if self.connection.execute("SELECT count(*) FROM calls").fetchone()[0] >= self.cap:
                raise RuntimeError("Campaign API cap reached")
            self.connection.execute(
                "INSERT INTO calls VALUES (?,?,?,NULL,NULL)", (key, round_number, time.time())
            )
        return True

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
        if key not in new or any(
            row[field] != new[key][field] for field in ("split", "text_digest", "labels")
        ):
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


def annotations(requests, directory, ledger, settings, round_number, stop_file, deadline=None):
    tree = load_taxonomy("draft-0.2")
    teacher = BeeknoeeAnnotator(settings, directory)
    for request in requests:
        if stop_file.exists() or (deadline and time.time() >= deadline):
            raise RuntimeError("Campaign stopped")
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
            ledger.save(key, proposal=proposal)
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
        write_rows(directory / "labels.jsonl", ledger.proposals(round_number))
        # Verify provider's newly recorded usage; never continue if it reports any charge.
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
        time.sleep(2)
    return ledger.proposals(round_number)


def load_builder():
    spec = importlib.util.spec_from_file_location(
        "autotrain_bundle_builder", ROOT / "scripts/build-colab-bundle.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


def resume_no_gain(state, rounds, now):
    """Explicit continuation only into already-budgeted, unfinished rounds."""
    if (
        state.get("state") != "finished"
        or state.get("stop_reason") != "no_dev_improvement"
        or sum(bool(r.get("done")) for r in state["rounds"]) >= rounds
        or now >= state["created_at"] + 12 * 3600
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
    platforms = getattr(args, "platforms", None) or (
        prior_identity.get("platforms", ["youtube"])
        if prior_identity is not None
        else ["youtube", "tiktok", "facebook", "instagram"]
        if method == "lexical"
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
    try:
        for number in range(1, args.rounds + 1):
            if time.time() > state["created_at"] + 12 * 3600:
                raise TimeoutError("Campaign wall-clock budget exhausted")
            directory = root / f"round-{number:02}"
            directory.mkdir(exist_ok=True)
            if len(state["rounds"]) < number:
                state["rounds"].append({"number": number})
            round_state = state["rounds"][number - 1]
            if round_state.get("done"):
                previous = directory / "dataset"
                all_labels = directory / "combined-labels.jsonl"
                continue
            if shutil.disk_usage(root).free < 12 * 1024**3:
                raise RuntimeError("Need at least 12 GiB free on campaign drive")
            if stop_file.exists():
                raise RuntimeError("Campaign stopped")
            status("selecting_creators", round=number)
            ranking = rank_topics(previous, topics)
            write(directory / "coverage.json", ranking)
            selection_path = directory / "selected-creators.json"
            if not selection_path.exists():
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
                if getattr(args, "exclude_history", False):
                    used.update(
                        row["url"]
                        for path in root.parent.glob("*/round-*/selected-creators.json")
                        for row in json.loads(path.read_text(encoding="utf-8"))
                    )
                selected = select_creators(
                    candidates, ranking, used, args.creators, platform_diversity=len(platforms) > 1
                )
                write(selection_path, selected)
            selected = json.loads(selection_path.read_text(encoding="utf-8"))
            if not selected:
                status("no_verified_sources", state="finished", stop_reason="no_verified_sources")
                return 0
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
                    str(args.posts),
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
                    params += ["--max-scrolls", "5", "--stale-scrolls", "2", "--scroll-delay", "2"]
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
                code = command(params, directory / f"crawl-{index:02}.log", 480, stop_file)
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
            write(directory / "quarantine.json", quarantine)
            seen = initial_seen | {
                r["result"]["analysis"]["content_key"] for r in ledger.proposals()
            }
            remaining = args.max_posts - sum(
                r.get("new_contents", 0) for r in state["rounds"][: number - 1]
            )
            requests = [r for r in requests if r.content.content_key not in seen][:remaining]
            # Immutable request selection allows annotation reservations to survive restarts.
            request_file = directory / "requests.jsonl"
            if request_file.exists():
                from kol.multimodal import PreparationRequest

                requests = [PreparationRequest.model_validate(r) for r in rows(request_file)]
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
                state["created_at"] + 12 * 3600,
            )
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
            else:
                archive = directory / "bundle" / "training.zip"
                if not archive.exists() or not (archive.parent / "export.json").exists():
                    load_builder().build(
                        ROOT, training_root, dataset=dataset, archive=archive, write_notebook=False
                    )
                exported = json.loads((archive.parent / "export.json").read_text(encoding="utf-8"))
                status("waiting_for_training_slot", round=number)
                existing = training_root / "automated-runs/phobert-auto-v1-20261220/run.json"
                wait_until = time.monotonic() + 3600
                while existing.exists() and json.loads(existing.read_text(encoding="utf-8")).get(
                    "state"
                ) not in {
                    "finished",
                    "stopped",
                    "failed",
                }:
                    if time.monotonic() > wait_until or stop_file.exists():
                        raise RuntimeError(
                            "Earlier training run needs attention; not allocating another GPU"
                        )
                    time.sleep(20)
                status("training_colab", round=number)
                training_output = directory / "training"
                training_output.mkdir(exist_ok=True)
                code = command(
                    [
                        Path(os.environ["LOCALAPPDATA"])
                        / "kol-colab-control/venv/Scripts/python.exe",
                        ROOT / "scripts/colab-training.py",
                        "run",
                        "--bundle",
                        archive,
                        "--bundle-sha256",
                        exported["sha256"],
                        "--output",
                        training_output,
                        "--epochs",
                        str(args.epochs),
                        "--max-hours",
                        "3",
                    ],
                    directory / "training.log",
                    3 * 3600 + 300,
                    stop_file,
                    training_output,
                )
                if code:
                    raise RuntimeError(
                        "Training controller needs attention; preserve its artifacts"
                    )
                result = json.loads((training_output / "run.json").read_text(encoding="utf-8"))
                if result.get("state") != "finished" or not result.get("cleanup_confirmed"):
                    raise RuntimeError("Training result or runtime cleanup is incomplete")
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
        status("needs_attention", state="needs_attention", error_type=type(exc).__name__)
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
    parser.add_argument("--resume-no-gain", action="store_true")
    parser.add_argument("--training-method", choices=["colab", "lexical"], default="colab")
    parser.add_argument("--seed-round", type=Path)
    parser.add_argument("--baseline-metrics", type=Path)
    parser.add_argument("--query-variant", type=int, default=0)
    parser.add_argument("--exclude-history", action="store_true")
    parser.add_argument(
        "--platforms", nargs="+", choices=["youtube", "tiktok", "instagram", "facebook"]
    )
    args = parser.parse_args()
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
        and 1 <= args.creators <= 6
        and 1 <= args.posts <= 10
        and 1 <= args.max_posts <= 200
        and 1 <= args.api_cap <= 200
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
