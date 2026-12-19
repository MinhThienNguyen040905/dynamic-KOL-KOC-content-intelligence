import json
import threading
import time
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from kol import annotation_parallel
from kol.annotation_parallel import PROMO_MODEL, RequestPacer, item_key, run_beeknoee_pool
from kol.annotation_review import REVIEW, ReviewAnnotator, ReviewSettings, merge_candidates
from kol.beeknoee_annotation import BeeknoeeError
from kol.dataset_annotation import Journal, annotate
from kol.multimodal import PreparationRequest, TopicAnalysis, prepare
from kol.taxonomy import load_taxonomy
from kol.v2_events import ProcessingPolicy


def request_data(index):
    return PreparationRequest.model_validate(
        {
            "content": {
                "source": "synthetic",
                "source_id": str(index),
                "creator_id": "creator",
                "source_revision": "r1",
                "data_origin": "synthetic",
                "content_type": "post",
                "published_at": "2026-12-19T00:00:00Z",
                "text": "Chăm sóc da.",
            }
        }
    )


def result_for(request, tree, status="classified", backend="beeknoee"):
    prepared = prepare(request)
    return {
        "backend": backend,
        "model": PROMO_MODEL,
        "analysis": TopicAnalysis(
            content_key=prepared.content_key,
            input_version=prepared.input_version,
            model_version="mock",
            taxonomy_id=tree.taxonomy_id,
            taxonomy_version=tree.version,
            status=status,
            topic_paths=[["beauty", "beauty.skincare"]] if status == "classified" else [],
            used_modalities=["text"] if status == "classified" else [],
        ).model_dump(mode="json"),
    }


class PreparedPipeline:
    def run(self, request, policy, *, prepare_only):
        return {"request": request.model_dump(mode="json"), "stages": [], "service_release": "mock"}


class FakeBee:
    settings = SimpleNamespace(
        model=PROMO_MODEL, credential="secret", public={"model": PROMO_MODEL}
    )

    def __init__(self, barrier=None, outcome=None):
        self.calls, self.barrier, self.outcome = [], barrier, outcome

    def payload(self, request, tree):
        return {}

    def infer(self, request, tree, body):
        self.calls.append((request.content.source_id, threading.get_ident()))
        if self.barrier:
            self.barrier.wait(timeout=5)
        return self.outcome(request, tree) if self.outcome else result_for(request, tree)


def test_explicit_review_versions_prompt_and_retains_evidence_guard(tmp_path):
    settings = ReviewSettings(credential="secret")
    bee = ReviewAnnotator(settings, tmp_path)
    body = bee.payload(request_data(0), load_taxonomy())
    assert REVIEW in body["messages"][0]["content"]
    assert settings.public["review_prompt"] == REVIEW
    assert settings.public["guard"]
    assert "secret" not in json.dumps(settings.public)


def test_explicit_review_merge_preserves_good_labels_and_archives_abstentions(tmp_path, fast_pacer):
    source_dir, review_dir = tmp_path / "source", tmp_path / "review"
    source_dir.mkdir()
    review_dir.mkdir()
    source, review = Journal(source_dir, "base"), Journal(review_dir, "review")
    requests = [request_data(i) for i in range(3)]
    run(source, requests, FakeBee(outcome=lambda req, tree: result_for(req, tree, "needs_review")))
    originals = [json.loads(source.item(item_key(req))["proposal"]) for req in requests]
    originals[2]["result"]["analysis"]["status"] = "classified"
    source.save(item_key(requests[2]), "proposal", originals[2])
    run(
        review,
        requests,
        FakeBee(
            outcome=lambda req, tree: result_for(
                req, tree, "needs_review" if req.content.source_id == "1" else "classified"
            )
        ),
    )
    assert merge_candidates(source, review, originals, "test-review") == 1
    assert json.loads(source.item(item_key(requests[1]))["proposal"]) == originals[1]
    assert json.loads(source.item(item_key(requests[2]))["proposal"]) == originals[2]
    assert (
        source.conn.execute(
            "SELECT count(*) FROM proposal_revisions WHERE reason='test-review'"
        ).fetchone()[0]
        == 3
    )
    assert merge_candidates(source, review, originals, "test-review") == 0
    source.conn.close()
    review.conn.close()


@pytest.fixture
def fast_pacer(monkeypatch):
    class NoWait:
        interval = 0
        next_start = 0

        def __init__(self, *args):
            self.starts = []
            self.clock = time.monotonic

        def acquire(self):
            pass

    monkeypatch.setattr(annotation_parallel, "RequestPacer", NoWait)


def run(journal, requests, bee, *, cap=1785, quality=False, limit=10000, workers=2):
    return run_beeknoee_pool(
        journal,
        requests,
        pipeline=PreparedPipeline(),
        policy=ProcessingPolicy(stt=False, ocr=False, taxonomy_version="draft-0.2"),
        beeknoee=bee,
        tree=load_taxonomy(),
        cap=cap,
        workers=workers,
        rpm=45,
        limit=limit,
        groq_enabled=True,
        quality=quality,
    )


@pytest.mark.parametrize("code", ["beeknoee_stream_limit", "beeknoee_response_too_large"])
def test_oversized_or_slow_response_does_not_disable_other_items(tmp_path, fast_pacer, code):
    def outcome(request, tree):
        if request.content.source_id == "0":
            raise BeeknoeeError(code)
        return result_for(request, tree)

    journal = Journal(tmp_path, "base")
    bee = FakeBee(outcome=outcome)
    requests = [request_data(i) for i in range(4)]
    result = run(journal, requests, bee)
    assert result["attempted"] == 4 and result["updated"] == 3
    assert journal.get("beeknoee_disabled_reason") is None
    run(journal, requests, bee)
    assert len(bee.calls) == 4
    assert journal.item(item_key(requests[0]))["proposal"] is None
    journal.conn.close()


def test_pacer_keeps_spacing_and_rolling_minute_limit():
    clock = [100.0]
    pacer = RequestPacer(
        45, clock=lambda: clock[0], sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds)
    )
    starts = []
    for _ in range(100):
        pacer.acquire()
        starts.append(clock[0])
    assert all(b - a >= 60 / 45 - 1e-9 for a, b in zip(starts, starts[1:]))
    assert all(sum(end - 60 + 1e-9 < start <= end for start in starts) <= 45 for end in starts)
    with pytest.raises(ValueError):
        RequestPacer(51)


def test_api_concurrent_but_sqlite_and_result_commits_stay_on_main_thread(tmp_path, fast_pacer):
    journal = Journal(tmp_path, "base")
    main_thread = threading.get_ident()
    saves = []
    save = journal.save

    def tracked_save(*args):
        saves.append(threading.get_ident())
        return save(*args)

    journal.save = tracked_save
    bee = FakeBee(barrier=threading.Barrier(2))
    requests = [request_data(0), request_data(1)]
    result = run(journal, requests, bee)
    assert result["updated"] == result["attempted"] == 2
    assert all(thread != main_thread for _, thread in bee.calls)
    assert saves and set(saves) == {main_thread}
    assert journal.secondary_attempts("beeknoee") == 2
    run(journal, requests, bee)
    assert len(bee.calls) == 2
    journal.conn.close()


def test_budget_and_interrupted_reservation_do_not_repeat_api(tmp_path, fast_pacer):
    journal = Journal(tmp_path, "base")
    requests = [request_data(0), request_data(1)]
    journal.item(item_key(requests[0]))
    journal.reserve_secondary(item_key(requests[0]), "beeknoee", "label", 1)
    bee = FakeBee()
    result = run(journal, requests, bee, cap=1)
    assert result["attempted"] == 0 and not bee.calls
    journal.conn.close()


def seed(journal, request, status):
    key = item_key(request)
    journal.item(key)
    bundle = PreparedPipeline().run(request, None, prepare_only=True)
    old = {
        "request": bundle["request"],
        "preparation_stages": [],
        "preparation_release": "mock",
        "result": result_for(request, load_taxonomy(), status, backend="ollama"),
    }
    journal.save(key, "prepared", bundle)
    journal.save(key, "proposal", old)
    return journal.item(key)["proposal"]


def test_quality_pass_preserves_good_labels_and_archives_both_outcomes(tmp_path, fast_pacer):
    journal = Journal(tmp_path, "base")
    requests = [request_data(0), request_data(1), request_data(2)]
    original = [
        seed(journal, request, status)
        for request, status in zip(
            requests, ["classified", "needs_review", "insufficient_information"]
        )
    ]
    bee = FakeBee(
        outcome=lambda request, tree: result_for(
            request, tree, "classified" if request.content.source_id == "1" else "needs_review"
        )
    )
    result = run(journal, requests, bee, quality=True)
    assert result["attempted"] == 2 and result["updated"] == 1
    assert journal.item(item_key(requests[0]))["proposal"] == original[0]
    assert journal.item(item_key(requests[2]))["proposal"] == original[2]
    assert (
        json.loads(journal.item(item_key(requests[1]))["proposal"])["result"]["backend"]
        == "beeknoee"
    )
    history = list(
        journal.conn.execute("SELECT previous_proposal,accepted FROM proposal_revisions")
    )
    assert {row[0] for row in history} == {original[1], original[2]}
    assert sorted(row[1] for row in history) == [0, 1]
    run(journal, requests, bee, quality=True)
    assert len(bee.calls) == 2
    journal.conn.close()


def test_promotion_expiration_never_calls_paid_model(tmp_path, fast_pacer, monkeypatch):
    monkeypatch.setattr(
        annotation_parallel, "utcnow", lambda: datetime(2026, 12, 26, tzinfo=timezone.utc)
    )
    journal = Journal(tmp_path, "base")
    bee = FakeBee()
    result = run(journal, [request_data(0)], bee)
    assert result["attempted"] == 0 and not bee.calls
    assert journal.get("beeknoee_disabled_reason") == "promotion_expired"
    journal.conn.close()


def test_quota_stops_admission_without_unbounded_retry(tmp_path, fast_pacer):
    def quota(request, tree):
        raise BeeknoeeError("beeknoee_http_429", quota=True)

    journal = Journal(tmp_path, "base")
    bee = FakeBee(outcome=quota)
    run(journal, [request_data(i) for i in range(10)], bee)
    assert 1 <= len(bee.calls) <= 2
    assert len({key for key, _ in bee.calls}) == len(bee.calls)
    assert journal.get("beeknoee_disabled_reason") == "beeknoee_http_429"
    journal.conn.close()


def test_invalid_identity_not_saved_and_new_item_limit_respected(tmp_path, fast_pacer):
    def wrong_identity(request, tree):
        result = result_for(request, tree)
        result["analysis"]["input_version"] = "a" * 64
        return result

    journal = Journal(tmp_path, "base")
    bee = FakeBee(outcome=wrong_identity)
    result = run(journal, [request_data(i) for i in range(5)], bee, limit=2)
    assert result["attempted"] == 2 and result["updated"] == 0
    assert len(result["selected"]) == 2 and len(bee.calls) == 2
    assert journal.export()["proposal"] == 0
    journal.conn.close()


def test_parallel_annotate_limit_and_single_threaded_fallback(tmp_path, fast_pacer):
    def outcome(request, tree):
        if request.content.source_id == "0":
            raise BeeknoeeError("beeknoee_invalid_result")
        return result_for(request, tree)

    bee = FakeBee(outcome=outcome)
    main_thread = threading.get_ident()

    def fallback(request, tree):
        assert threading.get_ident() == main_thread
        return result_for(request, tree, backend="ollama")

    result = annotate(
        [request_data(i) for i in range(3)],
        tmp_path,
        policy=ProcessingPolicy(taxonomy_version="draft-0.2"),
        provider="claude-local",
        api_cap=0,
        pipeline=PreparedPipeline(),
        claude=SimpleNamespace(settings=SimpleNamespace(credential="")),
        local=fallback,
        fingerprint="base",
        automatic=True,
        beeknoee=bee,
        beeknoee_api_cap=1785,
        beeknoee_workers=2,
        limit=2,
    )
    assert result["proposal"] == 2 and result["error"] == 0
    assert result["attempted_this_invocation"] == 2 and result["state"] == "limited"
    assert len(bee.calls) == 2


def test_parallel_annotate_runs_quality_without_relabeling_good_item(tmp_path, fast_pacer):
    requests = [request_data(0), request_data(1)]
    journal = Journal(tmp_path, "base")
    good = seed(journal, requests[0], "classified")
    seed(journal, requests[1], "needs_review")
    journal.conn.close()
    bee = FakeBee()
    result = annotate(
        requests,
        tmp_path,
        policy=ProcessingPolicy(taxonomy_version="draft-0.2"),
        provider="claude-local",
        api_cap=0,
        pipeline=PreparedPipeline(),
        claude=SimpleNamespace(settings=SimpleNamespace(credential="")),
        local=result_for,
        fingerprint="base",
        automatic=True,
        beeknoee=bee,
        beeknoee_api_cap=1785,
        beeknoee_workers=2,
        beeknoee_quality=True,
    )
    assert result["proposal"] == 2 and result["quality_upgraded"] == 1
    assert [key for key, _ in bee.calls] == ["1"]
    journal = Journal(tmp_path, "base")
    assert journal.item(item_key(requests[0]))["proposal"] == good
    journal.conn.close()
