import json
import os
import sys
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from kol.autotrain import (
    MODEL,
    PROMO_END,
    CampaignDeadlineExceeded,
    LabelLedger,
    assert_locked,
    backfill_ready,
    campaign_deadline,
    check_annotation_stop,
    child_alive,
    crawl_seconds,
    creator_history,
    execute_campaign,
    labeling_keys,
    no_gain_streak,
    promotion_free,
    rank_topics,
    repair_text_views,
    resume_no_gain,
    select_creators,
    target_child_queries,
    text_teacher_request,
    used_creator_urls,
    valid_creator,
)
from kol.multimodal import PreparationRequest


def test_campaign_deadline_credits_only_recorded_pause_and_distinguishes_timeout(
    tmp_path, monkeypatch
):
    state = {"created_at": 1000, "paused_seconds": 3600}
    deadline = campaign_deadline(state)
    assert deadline == 1000 + 13 * 3600
    assert campaign_deadline({"created_at": 1000}) == 1000 + 12 * 3600
    stop = tmp_path / "stop.request"
    monkeypatch.setattr("kol.autotrain.time.time", lambda: deadline - 1)
    check_annotation_stop(stop, deadline)
    monkeypatch.setattr("kol.autotrain.time.time", lambda: deadline)
    with pytest.raises(CampaignDeadlineExceeded):
        check_annotation_stop(stop, deadline)
    stop.touch()
    with pytest.raises(RuntimeError, match="Campaign stopped"):
        check_annotation_stop(stop, deadline)


def creator(index, topic):
    return {
        "url": "https://www.youtube.com/channel/UC" + str(index).zfill(22),
        "creator_id": "UC" + str(index).zfill(22),
        "display_name": "Creator " + str(index),
        "evidence_url": "https://www.youtube.com/watch?v=abcdefghijk",
        "evidence_title": "Observed public video",
        "topic": topic,
    }


def test_no_gain_patience_counts_consecutive_completed_rounds():
    failed = {"done": True, "improved": False}
    improved = {"done": True, "improved": True}
    assert no_gain_streak([failed, {"number": 2}]) == 1
    assert no_gain_streak([failed, failed]) == 2
    assert no_gain_streak([failed, improved, failed]) == 1


def test_resume_preserves_budget_and_done_rounds_and_audits_policy():
    state = {
        "state": "finished",
        "stop_reason": "no_dev_improvement",
        "created_at": 100,
        "rounds": [{"done": True, "improved": False}],
        "identity": {"api_cap": 200},
    }
    resume_no_gain(state, 2, 200)
    assert state["no_gain_patience"] == 2 and state["state"] == "prepared"
    assert state["identity"] == {"api_cap": 200} and state["rounds"][0]["done"]
    assert state["policy_history"][0]["previous_patience"] == 1
    with pytest.raises(ValueError):
        resume_no_gain(state, 2, 201)


@pytest.mark.parametrize(
    "change",
    [
        {"stop_reason": "round_budget_complete"},
        {"rounds": [{"done": True}, {"done": True}]},
        {"created_at": -50000},
    ],
)
def test_resume_cannot_bypass_other_stops_or_exhausted_budget(change):
    state = {
        "state": "finished",
        "stop_reason": "no_dev_improvement",
        "created_at": 100,
        "rounds": [{"done": True}],
        **change,
    }
    with pytest.raises(ValueError, match="budgeted"):
        resume_no_gain(state, 2, 200)


def test_creator_selection_prioritizes_deficits_and_topic_diversity():
    pool = [creator(1, "health"), creator(2, "health"), creator(3, "gaming")]
    ranked = [{"topic": "health"}, {"topic": "gaming"}]
    selected = select_creators(pool, ranked, set(), 2)
    assert [c["topic"] for c in selected] == ["health", "gaming"]
    assert select_creators(pool, ranked, {pool[0]["url"]}, 1)[0]["url"] == pool[1]["url"]
    assert not valid_creator({**pool[0], "url": "https://example.com/channel/UC1"})
    assert not valid_creator({**pool[0], "evidence_title": None})


def test_creator_backfill_counts_unique_posts_and_cools_down_exhausted_feed(tmp_path):
    from kol.source_pool import creator_key

    old = creator(1, "health")
    for run, ids in [("old", [1, 2]), ("new", [2, 3])]:
        folder = tmp_path / run / "round-01"
        (folder / "raw/creator-00").mkdir(parents=True)
        (folder / "selected-creators.json").write_text(
            json.dumps([{**old, "history_records": 2, "crawl_limit": 148}])
        )
        (folder / "raw/creator-00/content.jsonl").write_text(
            "".join(json.dumps({"source": "youtube", "source_id": str(i)}) + "\n" for i in ids)
        )
    info = creator_history(tmp_path)[creator_key(old["url"])]
    assert info["count"] == 3
    assert not backfill_ready(info, 150, now=info["last_attempt"]["at"] + 10)
    assert backfill_ready(info, 150, now=info["last_attempt"]["at"] + 86401)
    assert not backfill_ready({"count": 150}, 150)
    assert backfill_ready({"count": 25}, 150)
    assert crawl_seconds(25) == 480 and crawl_seconds(150) == 1920


def test_incremental_crawl_continues_beyond_150_and_waits_for_exhausted_feeds():
    for count in (25, 150, 300, 1200):
        assert backfill_ready({"count": count}, 150, now=1000, continuous=True)
    exhausted = {
        "count": 300,
        "last_attempt": {"at": 1000, "added": 20, "limit": 150, "target": 450},
    }
    assert not backfill_ready(exhausted, 150, now=1001, continuous=True)
    assert backfill_ready(exhausted, 150, now=87401, continuous=True)
    full = {"count": 300, "last_attempt": {"at": 1000, "added": 150, "limit": 150}}
    assert backfill_ready(full, 150, now=1001, continuous=True)
    assert not backfill_ready({"count": 0}, 150, continuous=True)


def test_child_source_queries_use_only_train_support_not_dev_scores(tmp_path):
    from kol.multimodal import digest
    from kol.taxonomy import load_taxonomy

    metrics = tmp_path / "metrics.json"
    metrics.write_text(
        json.dumps(
            {
                "taxonomy_checksum": digest(load_taxonomy("draft-0.2").document),
                "train_counts": {"beauty.skincare": {"positive": 2}},
                "dev": {"ignored": 999},
            }
        )
    )
    registry = tmp_path / "best.json"
    registry.write_text(json.dumps({"metrics": str(metrics)}))
    result = target_child_queries([{"topic": "beauty", "query": "public query"}], registry)
    assert result[0]["target_child"] == "beauty.skincare"
    assert result[0]["target_child_train_support"] == 2


@pytest.mark.parametrize("case", ["legacy", "new", "wrong_tree", "tampered", "explicit_mismatch"])
def test_phobert_child_targeting_uses_verified_taxonomy_provenance(tmp_path, case):
    from kol.colab_training import digest as file_digest
    from kol.colab_training import write
    from kol.multimodal import digest
    from kol.taxonomy import load_taxonomy

    checksum = digest(load_taxonomy("draft-0.2").document)
    metrics = tmp_path / "artifacts/metrics.json"
    hierarchy = {"train_counts": {"beauty.skincare": {"positive": 2}}}
    if case in {"new", "explicit_mismatch"}:
        hierarchy["taxonomy_checksum"] = checksum if case == "new" else "different"
    write(metrics, {"training_mode": "phobert-hierarchical-v1", "hierarchy": hierarchy})
    write(
        tmp_path / "run.json",
        {
            "state": "finished",
            "hierarchy": hierarchy,
            "dataset": {"taxonomy_checksum": "different" if case == "wrong_tree" else checksum},
        },
    )
    write(
        tmp_path / "inventory.json",
        [
            {
                "name": "metrics.json",
                "sha256": "different" if case == "tampered" else file_digest(metrics),
            }
        ],
    )
    registry = tmp_path / "phobert-latest.json"
    write(registry, {"metrics": str(metrics), "learner": "phobert"})
    ranking = [{"topic": "beauty", "query": "public query"}]
    if case in {"legacy", "new"}:
        assert target_child_queries(ranking, registry)[0]["target_child"] == "beauty.skincare"
    else:
        with pytest.raises(ValueError, match="taxonomy differs"):
            target_child_queries(ranking, registry)


def test_previous_creators_with_vietnamese_names_ignore_windows_default_encoding(
    tmp_path, monkeypatch
):
    from pathlib import Path

    folder = tmp_path / "round-01"
    folder.mkdir()
    row = {**creator(1, "health"), "display_name": "Ánh Dương"}
    (folder / "selected-creators.json").write_text(
        json.dumps([row], ensure_ascii=False), encoding="utf-8"
    )
    original = Path.read_text

    def windows_default(path, encoding=None, **kwargs):
        return original(path, encoding=encoding or "cp1252", **kwargs)

    monkeypatch.setattr(Path, "read_text", windows_default)
    assert used_creator_urls(tmp_path) == {row["url"]}


def test_coverage_uses_actual_training_labels_only(tmp_path):
    (tmp_path / "dataset.jsonl").write_text(
        "\n".join(
            json.dumps(r)
            for r in [
                {"split": "train", "labels": ["health"]},
                {"split": "test", "labels": ["gaming"]},
                {"split": "dev", "labels": ["gaming"]},
            ]
        )
    )
    ranking = rank_topics(tmp_path, {"health": "h", "gaming": "g"})
    assert ranking[0]["topic"] == "gaming" and ranking[0]["support"] == 0


def test_api_reservation_survives_crash_and_cannot_be_repeated(tmp_path):
    path = tmp_path / "journal.sqlite3"
    ledger = LabelLedger(path, 1)
    assert ledger.reserve("content-revision", 1)
    ledger.connection.close()
    resumed = LabelLedger(path, 1)
    assert not resumed.reserve("content-revision", 1)
    with pytest.raises(RuntimeError, match="cap"):
        resumed.reserve("another", 2)
    resumed.connection.close()


def test_free_teacher_guard_requires_exact_model_discount_and_unexpired_offer():
    model = {"model_id": MODEL, "discount": {"percent": 100}}
    assert promotion_free(model, datetime(2026, 12, 20, tzinfo=timezone.utc))
    assert not promotion_free(model, PROMO_END)
    assert not promotion_free(
        {**model, "discount": {"percent": 99}}, datetime(2026, 12, 20, tzinfo=timezone.utc)
    )
    assert not promotion_free(
        {**model, "model_id": "paid-model"}, datetime(2026, 12, 20, tzinfo=timezone.utc)
    )


def test_teacher_sees_student_text_not_creator_or_media_features():
    request = PreparationRequest.model_validate(
        {
            "content": {
                "source": "synthetic",
                "source_id": "sample",
                "creator_id": "creator",
                "source_revision": "r1",
                "data_origin": "synthetic",
                "content_type": "post",
                "published_at": "2026-12-20T00:00:00Z",
                "text": "Review @handle https://example.com kem dưỡng da",
            }
        }
    )
    clean, original = text_teacher_request(request)
    assert clean.content.text == "Review kem dưỡng da"
    assert (
        clean.content.creator_id == "creator"
    )  # Identity retained for audit, never sent in provider payload.
    assert original["content"]["text"] == request.content.text
    assert clean.content.content_key == request.content.content_key


def test_video_teacher_view_remains_valid_and_legacy_labels_repair_without_new_call(tmp_path):
    from kol.beeknoee_annotation import BeeknoeeSettings
    from kol.multimodal import TopicAnalysis, prepare
    from kol.taxonomy import load_taxonomy

    original = PreparationRequest.model_validate(
        {
            "content": {
                "source": "youtube",
                "source_id": "video",
                "creator_id": "channel",
                "source_revision": "r1",
                "published_at": "2026-12-20T00:00:00Z",
                "content_type": "video",
                "title": "Chăm sóc sức khỏe",
                "media": [{"media_id": "video", "kind": "video", "status": "pending"}],
            }
        }
    )
    fixed, raw = text_teacher_request(original)
    assert (
        PreparationRequest.model_validate(fixed.model_dump(mode="json")).content.media[0].media_id
        == "video"
    )
    legacy = fixed.model_copy(update={"content": fixed.content.model_copy(update={"media": []})})
    tree = load_taxonomy("draft-0.2")
    analysis = TopicAnalysis(
        content_key=prepare(legacy).content_key,
        input_version=prepare(legacy).input_version,
        taxonomy_id=tree.taxonomy_id,
        taxonomy_version=tree.version,
        model_version="test",
        status="classified",
        topic_paths=[["health"]],
        used_modalities=["text"],
    )
    proposal = {
        "request": legacy.model_dump(mode="json"),
        "original_request": raw,
        "result": {"analysis": analysis.model_dump(mode="json")},
    }
    journal = LabelLedger(tmp_path / "journal.sqlite3", 1)
    current_key, old_key = labeling_keys(fixed)
    assert current_key != old_key
    assert journal.reserve(old_key, 1)
    journal.save(old_key, proposal=proposal)
    assert repair_text_views(journal, BeeknoeeSettings(), tmp_path) == 1
    corrected = journal.proposals()[0]
    PreparationRequest.model_validate(corrected["request"])
    assert corrected["request_contract_repair"]["teacher_payload_unchanged"] is True
    assert corrected["result"]["analysis"]["topic_paths"] == [["health"]]
    assert journal.connection.execute("SELECT count(*) FROM calls").fetchone()[0] == 1
    assert journal.connection.execute("SELECT count(*) FROM contract_repairs").fetchone()[0] == 1
    assert repair_text_views(journal, BeeknoeeSettings(), tmp_path) == 0
    journal.connection.close()


def test_new_dataset_must_preserve_replay_and_locked_evaluation(tmp_path):
    previous, current = tmp_path / "previous", tmp_path / "current"
    previous.mkdir()
    current.mkdir()
    row = {"content_key": "test", "split": "test", "labels": ["health"], "text_digest": "x"}
    for folder in (previous, current):
        (folder / "dataset.jsonl").write_text(json.dumps(row))
    assert_locked(previous, current)
    (current / "dataset.jsonl").write_text(json.dumps({**row, "labels": ["gaming"]}))
    with pytest.raises(ValueError, match="changed"):
        assert_locked(previous, current)


@pytest.mark.skipif(os.name != "nt", reason="Windows native child tracking")
def test_native_child_tracking_is_read_only_and_checks_our_executable():
    assert child_alive({"pid": os.getpid(), "executable": sys.executable})
    assert not child_alive({"pid": os.getpid(), "executable": "C:/wrong-executable.exe"})


@pytest.mark.parametrize(
    "method", ["colab", "colab_hierarchy", "colab_saved", "lexical", "lexical_hierarchy"]
)
def test_complete_campaign_selects_crawls_labels_builds_trains_and_keeps_test_locked(
    tmp_path, monkeypatch, method
):
    from kol import autotrain
    from kol.multimodal import prepare
    from kol.taxonomy import load_taxonomy
    from kol.training_data import training_rows

    project = tmp_path / "project"
    initial = project / "data/training/phobert-broad-v1-20261219"
    labels = project / "data/annotations/drive-all-fast-auto-20261219/labels.jsonl"
    initial.mkdir(parents=True)
    labels.parent.mkdir(parents=True)
    (project / "config").mkdir()
    (project / "config/autotrain-topics.json").write_text(json.dumps({"health": "public query"}))
    (project / "config/autotrain-social-creators.json").write_text('{"creators":[]}')

    def make_proposal(index, old=False):
        request = PreparationRequest.model_validate(
            {
                "content": {
                    "source": "synthetic",
                    "source_id": ("old" if old else "new") + str(index),
                    "creator_id": "test",
                    "source_revision": "r1",
                    "data_origin": "synthetic",
                    "content_type": "post",
                    "published_at": "2026-12-20T00:00:00Z",
                    "text": ("Previous example " if old else "Fresh lesson ") + str(index),
                }
            }
        )
        return {
            "request": request.model_dump(mode="json"),
            "source_revision": "r1",
            "label_origin": "llm_proposal",
            "result": {
                "analysis": {
                    "content_key": prepare(request).content_key,
                    "taxonomy_id": "kol-content-topics",
                    "taxonomy_version": "draft-0.2",
                    "status": "classified",
                    "used_modalities": ["text"],
                    "topic_paths": [["health"]],
                    "model_version": "synthetic-teacher",
                }
            },
        }

    old = [make_proposal(i, True) for i in range(3)]
    labels.write_text("\n".join(json.dumps(row) for row in old))
    previous_rows, _ = training_rows(labels, load_taxonomy("draft-0.2"))
    for row, split in zip(previous_rows, ["train", "dev", "test"]):
        row.update(split=split, group_members=[row["content_key"]])
    (initial / "dataset.jsonl").write_text("\n".join(json.dumps(row) for row in previous_rows))
    (initial / "manifest.json").write_text(
        json.dumps({"dataset_digest": autotrain.digest(previous_rows)})
    )
    new = [make_proposal(i) for i in range(10)]
    requests = [PreparationRequest.model_validate(row["request"]) for row in new]
    calls = []

    def fake_command(params, log, timeout, stop, training_output=None):
        values = [str(p) for p in params]
        calls.append(values)
        if "discover" in values:
            path = __import__("pathlib").Path(values[values.index("--output") + 1])
            path.write_text(json.dumps([creator(1, "health")]))
        elif "crawl" in values:
            path = (
                __import__("pathlib").Path(values[values.index("--output-root") + 1])
                / values[values.index("--run-id") + 1]
            )
            path.mkdir(parents=True)
            (path / "content.jsonl").write_text("{}")
        elif any(v.endswith("hierarchical-training.py") for v in values):
            output = __import__("pathlib").Path(values[values.index("--output") + 1])
            output.mkdir(parents=True)
            (output / "metrics.json").write_text('{"test":null,"trained_child_nodes":2}')
            (output / "status.json").write_text('{"state":"finished"}')
        elif any(v.endswith("lexical-training.py") for v in values):
            output = __import__("pathlib").Path(values[values.index("--output") + 1])
            output.mkdir(parents=True)
            (output / "metrics.json").write_text(
                json.dumps(
                    {
                        "dev": {"micro_f1": 0.7},
                        "baseline_dev": {"micro_f1": 0.6},
                        "test": None,
                        "selected": "synthetic",
                    }
                )
            )
            (output / "status.json").write_text('{"state":"finished"}')
            assert "--dev-only" in values
        else:
            checkpoint = training_output / "artifacts/best-epoch-01"
            checkpoint.mkdir(parents=True)
            (training_output / "run.json").write_text(
                json.dumps(
                    {
                        "state": "finished",
                        "cleanup_confirmed": True,
                        "dev_micro_f1": 0.7,
                        "best_checkpoint_dir": str(checkpoint),
                    }
                )
            )
        return 0

    class Builder:
        def build(self, project, training_root, *, dataset, archive, write_notebook, **options):
            assert method.startswith("colab")
            assert write_notebook is False
            if method == "colab_hierarchy":
                assert options["experiment"] == {
                    "method": "phobert-hierarchical-v1",
                    "dev_only": True,
                }
                detail = json.loads((options["hierarchy_dataset"] / "manifest.json").read_text())
                assert (
                    detail["broad_dataset_digest"]
                    == json.loads((dataset / "manifest.json").read_text())["dataset_digest"]
                )
            archive.parent.mkdir(parents=True)
            archive.write_bytes(b"synthetic-bundle")
            (archive.parent / "export.json").write_text(
                json.dumps({"sha256": autotrain.file_digest(archive)})
            )

    monkeypatch.setattr(autotrain, "ROOT", project)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))
    monkeypatch.setattr(
        autotrain.shutil, "disk_usage", lambda _: SimpleNamespace(free=20 * 1024**3)
    )
    monkeypatch.setattr(autotrain, "command", fake_command)
    monkeypatch.setattr(autotrain, "read_inputs", lambda paths: (requests, []))
    monkeypatch.setattr(autotrain, "annotations", lambda *args: new)
    monkeypatch.setattr(autotrain, "load_builder", lambda: Builder())
    monkeypatch.setattr(
        autotrain.BeeknoeeSettings,
        "load",
        lambda path: SimpleNamespace(model=MODEL, credential="synthetic"),
    )
    args = SimpleNamespace(
        output=tmp_path / "campaign",
        action="run",
        rounds=1,
        creators=1,
        posts=10,
        max_posts=200,
        api_cap=200,
        epochs=1,
        crawler_python=sys.executable,
        training_method="colab" if method.startswith("colab") else "lexical",
        hierarchy=method in {"lexical_hierarchy", "colab_hierarchy"},
        baseline_metrics=tmp_path / "baseline.json",
    )
    args.baseline_metrics.write_text('{"dev":{"micro_f1":0.6}}')
    if method == "colab_saved":
        args.saved_requests = True
        args.seed_round = tmp_path / "seed"
        args.seed_round.mkdir()
        import shutil

        shutil.copytree(initial, args.seed_round / "dataset")
        shutil.copyfile(labels, args.seed_round / "combined-labels.jsonl")
        round_dir = args.output / "round-01"
        round_dir.mkdir(parents=True)
        autotrain.write_rows(
            round_dir / "requests.jsonl",
            [request.model_dump(mode="json") for request in requests[:-1]],
        )
        autotrain.write_rows(round_dir / "recovered-proposals.jsonl", new[-1:])

        def fake_annotation(inputs, *args):
            assert inputs == requests[:-1]
            return new[:-1]

        monkeypatch.setattr(autotrain, "annotations", fake_annotation)
    assert execute_campaign(args) == 0
    state = json.loads((args.output / "campaign.json").read_text())
    assert state["state"] == "finished" and state["rounds"][0]["improved"]
    assert len(calls) == (
        1 if method == "colab_saved" else 4 if method == "lexical_hierarchy" else 3
    )
    if method == "colab_saved":
        assert state["rounds"][0]["usable_new_labels"] == 10
    assert_locked(initial, args.output / "round-01/dataset")
    candidate = json.loads((args.output / "best-candidate.json").read_text())
    assert candidate["deployed"] is False and candidate["selection_split"] == "dev"
    if not method.startswith("colab"):
        assert set(state["identity"]["platforms"]) == {"youtube", "tiktok", "instagram", "facebook"}
        # Existing YouTube-only identities keep their frozen source policy on resume.
        state["identity"].pop("platforms")
        state["identity"].pop("social_config")
        (args.output / "campaign.json").write_text(json.dumps(state))
        assert execute_campaign(args) == 0
        assert len(calls) == (4 if method == "lexical_hierarchy" else 3)
