"""Bounded promotional API concurrency; SQLite and media preparation stay on one thread."""

import json
import time
from collections import deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone

from kol.annotation_provider import ProviderError
from kol.beeknoee_annotation import BeeknoeeError
from kol.models import utcnow
from kol.multimodal import AnalysisValidationRequest, PreparationRequest, digest, prepare

PROMO_MODEL = "bee-tok/deepseek-v4.1-flash-1214"
# The supplied promotion includes all of 25 December, Vietnam time.
PROMO_END = datetime(2026, 12, 25, 17, tzinfo=timezone.utc)


class RequestPacer:
    def __init__(self, rpm, *, clock=time.monotonic, sleep=time.sleep):
        if not 1 <= rpm <= 50:
            raise ValueError("Promotional requests per minute must be between 1 and 50")
        self.interval, self.clock, self.sleep = 60 / rpm, clock, sleep
        self.next_start = 0
        self.starts = deque()

    def acquire(self):
        now = self.clock()
        while self.starts and now - self.starts[0] >= 60:
            self.starts.popleft()
        delay = max(0, self.next_start - now)
        if len(self.starts) >= round(60 / self.interval):
            delay = max(delay, self.starts[0] + 60 - now)
        if delay:
            self.sleep(delay)
        now = self.clock()
        self.starts.append(now)
        self.next_start = now + self.interval


def item_key(request):
    return digest(
        {
            "content_key": request.content.content_key,
            "source_revision": request.content.source_revision,
        }
    )


def proposal_for(original, bundle, result, tree, *, groq_enabled):
    request = PreparationRequest.model_validate(bundle["request"])
    analysis = AnalysisValidationRequest(request=request, analysis=result["analysis"]).analysis
    if (analysis.taxonomy_id, analysis.taxonomy_version) != (tree.taxonomy_id, tree.version):
        raise ValueError("Classifier returned a different dataset taxonomy")
    return {
        "label_origin": "llm_proposal",
        "review_status": "not_requested",
        "label_acceptance": "automatic",
        "data_origin": original.content.data_origin,
        "source_revision": original.content.source_revision,
        "original_input_version": prepare(original).input_version,
        "request": request.model_dump(mode="json"),
        "result": result,
        "preparation_stages": bundle["stages"],
        "preparation_release": bundle["service_release"],
        "selection": {
            "requested": "claude-local",
            "used": "beeknoee",
            "fallback_reason": None,
            "beeknoee_fallback_reason": None,
            "provider_chain": ["beeknoee", "claude"]
            + (["groq"] if groq_enabled else [])
            + ["local"],
        },
        "taxonomy_checksum": digest(tree.document),
    }


def export_progress(journal, total, state="running"):
    from kol.dataset_annotation import write_json

    progress = journal.export()
    progress.update(
        input_contents=total,
        state=state,
        automatic=True,
        updated_at=utcnow().isoformat(),
        beeknoee_execution=journal.get("beeknoee_execution"),
    )
    temporary = journal.output / "labels.jsonl.tmp"
    temporary.write_bytes((journal.output / "proposals.jsonl").read_bytes())
    temporary.replace(journal.output / "labels.jsonl")
    write_json(journal.output / "manifest.json", progress)


def run_beeknoee_pool(
    journal,
    requests,
    *,
    pipeline,
    policy,
    beeknoee,
    tree,
    cap,
    workers,
    rpm,
    limit,
    groq_enabled,
    quality=False,
):
    if not 1 <= workers <= 8 or beeknoee.settings.model != PROMO_MODEL:
        raise ValueError("Promotional pool supports 1-8 workers and the exact requested free model")
    journal.conn.execute(
        "CREATE TABLE IF NOT EXISTS proposal_revisions (id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "key TEXT NOT NULL, previous_proposal TEXT NOT NULL, candidate_proposal TEXT NOT NULL, "
        "accepted INTEGER NOT NULL, reason TEXT NOT NULL, created_at TEXT NOT NULL)"
    )
    execution = {
        "workers": workers,
        "rpm": rpm,
        "account_daily_limit": 2000,
        "dataset_attempt_cap": cap,
        "promotion_end": PROMO_END.isoformat(),
        "quality_pass": quality,
        "updated_at": utcnow().isoformat(),
    }
    if cap > 2000:
        raise ValueError("Promotional dataset budget must not exceed the account daily limit")
    journal.set("beeknoee_execution", execution)
    pacer = RequestPacer(rpm)
    # Include calls made by this run just before the restart in pacing.
    recent = [
        datetime.fromisoformat(row[0]).timestamp()
        for row in journal.conn.execute(
            "SELECT reserved_at FROM secondary_attempts WHERE provider='beeknoee' ORDER BY reserved_at"
        )
        if utcnow().timestamp() - datetime.fromisoformat(row[0]).timestamp() < 60
    ]
    now_wall, now_clock = utcnow().timestamp(), pacer.clock()
    pacer.starts.extend(now_clock - (now_wall - value) for value in recent)
    if recent:
        pacer.next_start = now_clock - (now_wall - recent[-1]) + pacer.interval

    stored = {
        key: (prepared, proposal)
        for key, prepared, proposal in journal.conn.execute(
            "SELECT key,prepared,proposal FROM items"
        )
    }
    candidates = []
    for original in requests:
        key = item_key(original)
        prepared, proposal = stored.get(key, (None, None))
        if quality:
            if not proposal or journal.secondary_attempts("beeknoee", key):
                continue
            if json.loads(proposal)["result"]["analysis"]["status"] == "classified":
                continue
        elif proposal:
            continue
        candidates.append((key, original, prepared, proposal))
        if not quality and len(candidates) >= limit:
            break

    selected = {item[0] for item in candidates}
    pending, updated, attempted = {}, 0, 0

    def consume(future):
        nonlocal updated
        key, original, bundle, previous = pending.pop(future)
        try:
            candidate = proposal_for(
                original, bundle, future.result(), tree, groq_enabled=groq_enabled
            )
            if quality:
                accepted = candidate["result"]["analysis"]["status"] == "classified"
                with journal.conn:
                    journal.conn.execute(
                        "INSERT INTO proposal_revisions "
                        "(key,previous_proposal,candidate_proposal,accepted,reason,created_at) VALUES (?,?,?,?,?,?)",
                        (
                            key,
                            previous,
                            json.dumps(candidate),
                            int(accepted),
                            "promotional_uncertain_review_v1",
                            utcnow().isoformat(),
                        ),
                    )
                    if accepted:
                        journal.conn.execute(
                            "UPDATE items SET proposal=? WHERE key=?", (json.dumps(candidate), key)
                        )
                if accepted:
                    updated += 1
            else:
                journal.save(key, "proposal", candidate)
                updated += 1
        except Exception as exc:
            if isinstance(exc, BeeknoeeError):
                if exc.quota and exc.retry_after is not None and exc.retry_after <= 120:
                    journal.set("beeknoee_not_before", utcnow().timestamp() + exc.retry_after)
                elif exc.code not in (
                    "beeknoee_invalid_result",
                    "beeknoee_incomplete_output",
                    "beeknoee_stream_limit",
                    "beeknoee_response_too_large",
                ):
                    journal.set("beeknoee_disabled_reason", exc.code)
            if not quality:
                journal.save(
                    key,
                    "error",
                    {
                        "content_key": original.content.content_key,
                        "source_revision": original.content.source_revision,
                        "error_type": type(exc).__name__,
                        "code": exc.code if isinstance(exc, ProviderError) else "processing_failed",
                    },
                )
        export_progress(journal, len(requests), "quality_pass" if quality else "running")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for key, original, cached, previous in candidates:
            if journal.secondary_attempts("beeknoee", key):
                continue
            if (
                journal.get("beeknoee_disabled_reason")
                or not beeknoee.settings.credential
                or journal.secondary_attempts("beeknoee") >= cap
            ):
                break
            if utcnow() >= PROMO_END:
                journal.set("beeknoee_disabled_reason", "promotion_expired")
                break
            while pending and (len(pending) >= workers or any(f.done() for f in pending)):
                done, _ = wait(pending, return_when=FIRST_COMPLETED)
                for future in done:
                    consume(future)
            # A prior response may have closed the provider circuit while draining.
            if journal.get("beeknoee_disabled_reason"):
                break
            cooldown = journal.get("beeknoee_not_before", 0) - utcnow().timestamp()
            while cooldown > 0:
                if pending:
                    done, _ = wait(pending, timeout=min(cooldown, 5), return_when=FIRST_COMPLETED)
                    for future in done:
                        consume(future)
                else:
                    time.sleep(min(cooldown, 5))
                cooldown = journal.get("beeknoee_not_before", 0) - utcnow().timestamp()
            try:
                journal.item(key)
                if cached:
                    bundle = json.loads(cached)
                elif quality:
                    old = json.loads(previous)
                    bundle = {
                        "request": old["request"],
                        "stages": old["preparation_stages"],
                        "service_release": old["preparation_release"],
                    }
                else:
                    bundle = pipeline.run(original, policy, prepare_only=True)
                    journal.save(key, "prepared", bundle)
                prepared_request = PreparationRequest.model_validate(bundle["request"])
                if quality and not prepare(prepared_request).available_modalities:
                    continue
                body = beeknoee.payload(prepared_request, tree)
                pacer.acquire()
                journal.reserve_secondary(key, "beeknoee", "label", cap)
                future = pool.submit(beeknoee.infer, prepared_request, tree, body)
                pending[future] = (key, original, bundle, previous)
                attempted += 1
            except Exception as exc:
                if not quality:
                    journal.save(
                        key,
                        "error",
                        {
                            "content_key": original.content.content_key,
                            "source_revision": original.content.source_revision,
                            "error_type": type(exc).__name__,
                            "code": exc.code
                            if isinstance(exc, ProviderError)
                            else "processing_failed",
                        },
                    )
        while pending:
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                consume(future)
    return {"selected": selected, "attempted": attempted, "updated": updated}
