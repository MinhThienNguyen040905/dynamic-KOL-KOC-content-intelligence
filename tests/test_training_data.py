import json

import pytest

from kol.multimodal import digest
from kol.phobert_finetune import validate_continuation
from kol.phobert_train import BASE_REVISION, FEATURE_POLICY, chunks, validate_base_dir
from kol.taxonomy import load_taxonomy
from kol.training_data import continue_rows, normalize_text, split_rows, training_rows


def row(i, text=None, labels=None):
    text = text or f"content {i}"
    return {
        "content_key": str(i),
        "text": text,
        "labels": labels or ["beauty"],
        "text_digest": digest(text.casefold()),
        "published_at": f"2026-12-{i + 1:02d}",
    }


def test_encoder_finetuning_locks_tree_policy_evaluation_and_replay():
    manifest = {
        "labels": ["beauty"],
        "taxonomy_checksum": "fixed",
        "taxonomy_id": "test",
        "taxonomy_version": "v1",
    }
    prior = {
        **manifest,
        "base_revision": BASE_REVISION,
        "feature_policy": FEATURE_POLICY,
        "evaluation_keys": {"dev": ["dev"], "test": ["test"]},
        "training_keys": ["train"],
    }
    rows = [{"content_key": s, "split": s} for s in ("train", "dev", "test")]
    validate_continuation(prior, manifest, rows)
    with pytest.raises(ValueError, match="locked"):
        validate_continuation(prior, manifest, [r for r in rows if r["split"] != "test"])
    with pytest.raises(ValueError, match="Replay"):
        validate_continuation(prior, manifest, [r for r in rows if r["split"] != "train"])
    with pytest.raises(ValueError, match="taxonomy_checksum"):
        validate_continuation(prior, {**manifest, "taxonomy_checksum": "changed"}, rows)
    with pytest.raises(ValueError, match="policy"):
        validate_continuation({**prior, "feature_policy": "changed"}, manifest, rows)


def test_time_split_groups_duplicates_and_keeps_existing_evaluation():
    rows = [row(i) for i in range(10)]
    first, _ = split_rows(rows)
    mapping = {k: r["split"] for r in first for k in r["group_members"]}
    assert [r["split"] for r in first] == ["train"] * 8 + ["dev", "test"]
    extra = row(10, rows[9]["text"])
    second, excluded = split_rows(rows + [extra, row(11)], mapping)
    assert excluded["duplicate_copies"] == 1
    assert next(r for r in second if "10" in r["group_members"])["content_key"] == "9"
    assert next(r for r in second if r["content_key"] == "11")["split"] == "train"
    assert {r["content_key"]: r["split"] for r in second if r["split"] != "train"} == {
        "8": "dev",
        "9": "test",
    }


def test_conflicting_duplicate_labels_are_excluded_and_split_bridges_rejected():
    rows = [row(0, "same", ["beauty"]), row(1, "same", ["food"])]
    result, excluded = split_rows(rows)
    assert not result and excluded["duplicate_label_conflict"] == 2
    with pytest.raises(ValueError, match="locked splits"):
        split_rows(rows, {"0": "train", "1": "test"})


def test_normalization_removes_urls_mentions_without_erasing_topics():
    assert normalize_text("Review @someone https://example.com #skincare") == "Review #skincare"


def test_continuation_quarantines_new_conflicts_without_dropping_frozen_train():
    original = row(0, "identical source text", ["beauty"])
    frozen = [{**original, "split": "train", "group_members": ["0"]}]
    new_conflict = row(1, original["text"], ["food"])
    fresh = row(2, "independent new article", ["food"])
    result, excluded, audit = continue_rows([original, new_conflict, fresh], frozen)
    assert result[0] == frozen[0]
    assert [r["content_key"] for r in result] == ["0", "2"]
    assert result[1]["split"] == "train"
    assert excluded["new_label_conflict_with_frozen"] == 1
    assert audit[0]["excluded_keys"] == ["1"]


def test_continuation_rejects_new_bridge_but_keeps_both_locked_splits_exact():
    common = " ".join(f"word{i}" for i in range(12))
    a, b, bridge = row(0, common + " alpha beta"), row(1, common + " gamma delta"), row(2, common)
    frozen = [
        {**a, "split": "train", "group_members": ["0"]},
        {**b, "split": "test", "group_members": ["1"]},
    ]
    result, excluded, audit = continue_rows([a, b, bridge], frozen)
    assert result == frozen
    assert excluded["new_duplicate_bridge"] == 1
    assert audit[0]["frozen_keys"] == ["0", "1"]
    assert continue_rows([bridge, b, a], frozen) == (result, excluded, audit)


@pytest.mark.parametrize(
    "change", [{"labels": ["food"]}, {"text_digest": "changed"}, {"published_at": None}]
)
def test_continuation_still_blocks_real_changes_to_frozen_sources(change):
    original = row(0)
    frozen = [{**original, "split": "dev", "group_members": ["0"]}]
    with pytest.raises(ValueError, match="Frozen example"):
        continue_rows([{**original, **change}], frozen)


def test_long_input_chunks_preserve_every_token():
    ids = list(range(1000))
    parts = chunks(ids)
    assert all(len(p) <= 254 for p in parts)
    assert [x for p in parts for x in p] == ids


def test_local_model_rejects_incomplete_or_different_revision(tmp_path, monkeypatch):
    import hashlib

    from kol import phobert_train

    monkeypatch.setattr(
        phobert_train,
        "BASE_FILES",
        {"weights.bin": (3, "sha256", hashlib.sha256(b"abc").hexdigest())},
    )
    with pytest.raises(ValueError, match="incomplete"):
        validate_base_dir(tmp_path)
    (tmp_path / "weights.bin").write_bytes(b"def")
    with pytest.raises(ValueError, match="checksum"):
        validate_base_dir(tmp_path)
    (tmp_path / "weights.bin").write_bytes(b"abc")
    validate_base_dir(tmp_path)


def test_dataset_excludes_image_only_and_retains_ai_provenance(tmp_path):
    request = {
        "content": {
            "source": "synthetic",
            "source_id": "1",
            "creator_id": "creator",
            "source_revision": "r1",
            "data_origin": "synthetic",
            "content_type": "post",
            "published_at": "2026-12-19T00:00:00Z",
            "title": "Review kem",
            "description": "Review kem duong da",
        }
    }
    proposal = {
        "request": request,
        "source_revision": "r1",
        "label_origin": "llm_proposal",
        "result": {
            "analysis": {
                "content_key": "test",
                "taxonomy_id": "kol-content-topics",
                "taxonomy_version": "draft-0.2",
                "status": "classified",
                "used_modalities": ["text"],
                "topic_paths": [["beauty", "beauty.skincare"]],
                "model_version": "mock",
            }
        },
    }
    image_only = json.loads(json.dumps(proposal))
    image_only["result"]["analysis"]["used_modalities"] = ["image"]
    path = tmp_path / "labels.jsonl"
    path.write_text(json.dumps(proposal) + "\n" + json.dumps(image_only))
    rows, excluded = training_rows(path, load_taxonomy())
    assert len(rows) == 1 and excluded["image_only_label"] == 1
    assert rows[0]["text"] == "Review kem duong da"
    assert rows[0]["labels"] == ["beauty"] and rows[0]["label_origin"] == "llm_proposal"
