import json
import sqlite3
from contextlib import closing

import pytest

from kol.annotation_budget import http_reservations
from kol.autotrain import LabelLedger
from kol.beeknoee_annotation import BeeknoeeError, BeeknoeeSettings
from kol.beeknoee_batch import BeeknoeeBatchAnnotator
from kol.multimodal import PreparationRequest
from kol.taxonomy import load_taxonomy


def article(index, text="Hướng dẫn chăm sóc da."):
    return PreparationRequest.model_validate(
        {
            "content": {
                "source": "synthetic",
                "source_id": str(index),
                "source_revision": "r1",
                "creator_id": "private-creator",
                "data_origin": "synthetic",
                "content_type": "post",
                "published_at": "2026-12-20T00:00:00Z",
                "text": text,
            }
        }
    )


def decision(quote="chăm sóc da"):
    return {
        "status": "classified",
        "terminal_nodes": ["beauty.skincare"],
        "used_modalities": ["text"],
        "evidence": [{"node": "beauty.skincare", "source_id": "t0", "quote": quote}],
    }


def answer(items):
    return {
        "model": BeeknoeeSettings.model,
        "usage": {"prompt_tokens": 1000, "completion_tokens": 200},
        "choices": [
            {"finish_reason": "stop", "message": {"content": json.dumps({"items": items})}}
        ],
    }


def test_batch_payload_shares_taxonomy_and_maps_out_of_order_ids(tmp_path, monkeypatch):
    teacher = BeeknoeeBatchAnnotator(BeeknoeeSettings(), tmp_path)
    tree = load_taxonomy("draft-0.2")
    articles = [article(0), article(1)]
    body = teacher.batch_payload(articles, tree)
    assert body["max_tokens"] > 2048 and len(body["messages"]) == 2
    assert "private-creator" not in json.dumps(body)
    monkeypatch.setattr(
        teacher,
        "message",
        lambda body: answer(
            [{"id": "p1", "decision": decision()}, {"id": "p0", "decision": decision()}]
        ),
    )
    results, usage = teacher.infer_batch(articles, tree, body)
    assert all(
        result["analysis"]["status"] == "classified" and error is None for result, error in results
    )
    assert usage["completion_tokens"] == 200
    assert all(result["usage"] == {} for result, _ in results)


def test_missing_item_does_not_shift_other_labels_and_cross_item_quote_is_rejected(
    tmp_path, monkeypatch
):
    teacher = BeeknoeeBatchAnnotator(BeeknoeeSettings(), tmp_path)
    tree = load_taxonomy("draft-0.2")
    articles = [article(0), article(1, "Đá bóng ngoài sân.")]
    body = teacher.batch_payload(articles, tree)
    monkeypatch.setattr(
        teacher, "message", lambda body: answer([{"id": "p1", "decision": decision()}])
    )
    results, _ = teacher.infer_batch(articles, tree, body)
    assert results[0] == (None, "beeknoee_batch_missing_id")
    assert results[1][0]["analysis"]["status"] == "needs_review"
    assert results[1][0]["analysis"]["topic_paths"] == []


@pytest.mark.parametrize("ids", [["p0", "p0"], ["p0", "unknown"]])
def test_duplicate_or_unknown_id_rejects_envelope(tmp_path, monkeypatch, ids):
    teacher = BeeknoeeBatchAnnotator(BeeknoeeSettings(), tmp_path)
    tree = load_taxonomy("draft-0.2")
    articles = [article(0), article(1)]
    monkeypatch.setattr(
        teacher, "message", lambda body: answer([{"id": i, "decision": decision()} for i in ids])
    )
    with pytest.raises(BeeknoeeError, match="invalid_batch"):
        teacher.infer_batch(articles, tree, teacher.batch_payload(articles, tree))


def test_batch_reservations_are_atomic_count_one_http_and_never_repeated(tmp_path):
    ledger = LabelLedger(tmp_path / "journal.sqlite3", 2)
    assert ledger.reserve("legacy", 1)
    identifier = ledger.reserve_batch([f"item{i}" for i in range(10)], 1)
    assert identifier and http_reservations(ledger.connection) == 2
    assert ledger.connection.execute("SELECT count(*) FROM calls").fetchone()[0] == 11
    assert ledger.reserve_batch(["item0", "new"], 1) is None
    assert not ledger.connection.execute("SELECT 1 FROM calls WHERE key='new'").fetchone()
    with pytest.raises(RuntimeError, match="cap"):
        ledger.reserve_batch(["different"], 1)
    ledger.connection.close()
    reopened = LabelLedger(tmp_path / "journal.sqlite3", 2)
    assert reopened.reserve_batch(["item0"], 1) is None
    assert http_reservations(reopened.connection) == 2
    reopened.connection.close()


def test_batch_result_commit_while_dashboard_reader_holds_snapshot(tmp_path):
    path = tmp_path / "journal.sqlite3"
    ledger = LabelLedger(path, 10)
    identifier = ledger.reserve_batch(["one", "two"], 1)
    reader = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        reader.execute("BEGIN")
        assert reader.execute("SELECT count(proposal) FROM calls").fetchone()[0] == 0
        ledger.save_batch_results(
            identifier,
            [("one", {"label": "accepted"}, None), ("two", None, "invalid")],
            usage={"total_tokens": 2},
        )
        assert reader.execute("SELECT count(proposal) FROM calls").fetchone()[0] == 0
        reader.rollback()
        assert reader.execute("SELECT count(proposal), count(error) FROM calls").fetchone() == (
            1,
            1,
        )
        assert json.loads(reader.execute("SELECT usage FROM batches").fetchone()[0]) == {
            "total_tokens": 2
        }
        assert http_reservations(ledger.connection) == 1
        assert ledger.reserve_batch(["one"], 1) is None
    finally:
        reader.close()
        ledger.connection.close()


def test_oversized_batch_does_not_truncate(tmp_path):
    teacher = BeeknoeeBatchAnnotator(BeeknoeeSettings(), tmp_path)
    with pytest.raises(ValueError, match="64 KiB"):
        teacher.batch_payload([article(0, "x " * 40000)], load_taxonomy("draft-0.2"))


def test_batch_orchestration_commits_before_http_and_resume_never_calls_again(
    tmp_path, monkeypatch
):
    from kol import autotrain

    ledger = LabelLedger(tmp_path / "journal.sqlite3", 1)
    sent = []

    def message(self, body):
        assert http_reservations(ledger.connection) == 1
        assert ledger.connection.execute("SELECT count(*) FROM calls").fetchone()[0] == 10
        sent.append(body)
        return answer([{"id": f"p{i}", "decision": decision()} for i in reversed(range(10))])

    monkeypatch.setattr(BeeknoeeBatchAnnotator, "message", message)
    monkeypatch.setattr(autotrain, "check_free_offer", lambda settings: {"discount_percent": 100})
    monkeypatch.setattr(autotrain, "verify_teacher_usage", lambda settings: None)
    monkeypatch.setattr(autotrain.time, "sleep", lambda seconds: None)
    articles = [article(i) for i in range(10)]
    for _ in range(2):
        proposals = autotrain.annotations_batched(
            articles, tmp_path, ledger, BeeknoeeSettings(), 1, tmp_path / "stop", None, 10
        )
        assert len(proposals) == 10
        assert all(p["annotation_batch"]["size"] == 10 for p in proposals)
    assert len(sent) == 1 and http_reservations(ledger.connection) == 1
    ledger.connection.close()


def test_budget_exhaustion_queues_only_unsent_and_next_cycle_consumes_once(tmp_path, monkeypatch):
    from kol import autotrain

    root = tmp_path / "autolearn"
    old_dir = root / "old/round-01"
    new_dir = root / "new/round-01"
    old_dir.mkdir(parents=True)
    new_dir.mkdir(parents=True)
    calls = []

    def message(self, body):
        items = json.loads(body["messages"][1]["content"])["items"]
        calls.append(len(items))
        return answer([{"id": item["id"], "decision": decision()} for item in items])

    monkeypatch.setattr(BeeknoeeBatchAnnotator, "message", message)
    monkeypatch.setattr(autotrain, "check_free_offer", lambda settings: {"discount_percent": 100})
    monkeypatch.setattr(autotrain, "verify_teacher_usage", lambda settings: None)
    monkeypatch.setattr(autotrain.time, "sleep", lambda seconds: None)
    old = LabelLedger(root / "old/teacher.sqlite3", 1)
    result = autotrain.annotations_batched(
        [article(i) for i in range(20)],
        old_dir,
        old,
        BeeknoeeSettings(),
        1,
        tmp_path / "stop",
        None,
        10,
    )
    assert len(result) == 10 and calls == [10]
    assert len((old_dir / "pending-annotation.jsonl").read_text().splitlines()) == 10
    pending = autotrain.annotation_backlog(root, new_dir)
    assert len(pending) == 10
    new = LabelLedger(root / "new/teacher.sqlite3", 1)
    result = autotrain.annotations_batched(
        pending, new_dir, new, BeeknoeeSettings(), 1, tmp_path / "stop", None, 10
    )
    assert len(result) == 10 and calls == [10, 10]
    assert autotrain.annotation_backlog(root, new_dir) == []
    assert http_reservations(old.connection) + http_reservations(new.connection) == 2
    old.connection.close()
    new.connection.close()


def test_batch_recovers_size_and_keeps_committed_labels_when_offer_ends(tmp_path, monkeypatch):
    from kol import autotrain

    calls = []
    autotrain.write(tmp_path / "batch-progress.json", {"batch_size": 1})

    def message(self, body):
        items = json.loads(body["messages"][1]["content"])["items"]
        calls.append(len(items))
        return answer([{"id": item["id"], "decision": decision()} for item in items])

    def offer(settings):
        if len(calls) == 4:
            raise autotrain.FreeTeacherOfferUnavailable("test promotion ended")
        return {"discount_percent": 100}

    monkeypatch.setattr(BeeknoeeBatchAnnotator, "message", message)
    monkeypatch.setattr(autotrain, "check_free_offer", offer)
    monkeypatch.setattr(autotrain, "verify_teacher_usage", lambda settings: None)
    monkeypatch.setattr(autotrain.time, "sleep", lambda seconds: None)
    ledger = LabelLedger(tmp_path / "journal.sqlite3", 10)
    with closing(ledger.connection):
        proposals = autotrain.annotations_batched(
            [article(i) for i in range(10)],
            tmp_path,
            ledger,
            BeeknoeeSettings(),
            1,
            tmp_path / "stop",
            None,
            10,
        )
        assert calls == [1, 1, 1, 2]
        assert len(proposals) == 5 and http_reservations(ledger.connection) == 4
    assert json.loads((tmp_path / "batch-progress.json").read_text())["free_offer_unavailable"]
    assert len(autotrain.rows(tmp_path / "pending-annotation.jsonl")) == 5


def test_stop_labeling_keeps_saved_labels_and_skips_provider(tmp_path, monkeypatch):
    from kol import autotrain

    monkeypatch.setattr(autotrain, "check_free_offer", lambda settings: {"discount_percent": 100})
    monkeypatch.setattr(autotrain, "verify_teacher_usage", lambda settings: None)
    monkeypatch.setattr(autotrain.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(
        BeeknoeeBatchAnnotator,
        "message",
        lambda self, body: answer([{"id": "p0", "decision": decision()}]),
    )
    ledger = LabelLedger(tmp_path / "journal.sqlite3", 10)
    with closing(ledger.connection):
        arguments = (tmp_path, ledger, BeeknoeeSettings(), 1, tmp_path / "stop", None, 10)
        saved = autotrain.annotations_batched([article(0)], *arguments)
        (tmp_path / "stop-labeling.request").touch()

        def unexpected_offer(settings):
            pytest.fail("Stopped labeling must not contact the provider")

        monkeypatch.setattr(autotrain, "check_free_offer", unexpected_offer)
        assert autotrain.annotations_batched([article(0), article(1)], *arguments) == saved
        assert http_reservations(ledger.connection) == 1
    assert json.loads((tmp_path / "batch-progress.json").read_text())["stopped_by_user"]
    assert len(autotrain.rows(tmp_path / "pending-annotation.jsonl")) == 1


def test_batch_connection_failure_advances_to_unsent_items(tmp_path, monkeypatch):
    from kol import autotrain

    sent = []

    def message(self, body):
        payload = json.loads(body["messages"][1]["content"])["items"]
        sent.append(payload)
        if len(sent) == 1:
            raise BeeknoeeError("beeknoee_connection_failed_no_retry")
        return answer([{"id": item["id"], "decision": decision()} for item in payload])

    monkeypatch.setattr(BeeknoeeBatchAnnotator, "message", message)
    monkeypatch.setattr(autotrain, "check_free_offer", lambda settings: {"discount_percent": 100})
    monkeypatch.setattr(autotrain, "verify_teacher_usage", lambda settings: None)
    monkeypatch.setattr(autotrain.time, "sleep", lambda seconds: None)
    ledger = LabelLedger(tmp_path / "journal.sqlite3", 4)
    requests = [article(i, f"Nội dung riêng số {i}") for i in range(4)]
    with closing(ledger.connection):
        proposals = autotrain.annotations_batched(
            requests, tmp_path, ledger, BeeknoeeSettings(), 1, tmp_path / "stop", None, 2
        )
        failed = ledger.connection.execute(
            "SELECT count(*) FROM calls WHERE error = 'beeknoee_connection_failed_no_retry'"
        ).fetchone()[0]
        assert failed == 2 and len(proposals) == 2
        assert http_reservations(ledger.connection) == 2
    assert list(map(len, sent)) == [2, 2]
    assert sent[0] != sent[1]
