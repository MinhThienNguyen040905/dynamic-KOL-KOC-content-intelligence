import json

import pytest

from kol.phobert_hierarchy import child_targets, decode, evaluate, predict_children, train_children


def tree():
    return {
        "root": {"id": "root", "parent_id": None, "depth": 0},
        "food": {"id": "food", "parent_id": "root", "depth": 1},
        "food.cooking": {"id": "food.cooking", "parent_id": "food", "depth": 2},
        "food.cooking.baking": {
            "id": "food.cooking.baking",
            "parent_id": "food.cooking",
            "depth": 3,
        },
    }


def corpus():
    rows = []
    for split, size in (("train", 12), ("dev", 4)):
        for i in range(size):
            positive = i % 2 == 0
            rows.append(
                {
                    "content_key": f"{split}-{i}",
                    "split": split,
                    "text_digest": str(i),
                    "source_revision": "r1",
                    "labels": ["food"],
                    "positive_nodes": ["food"] + (["food.cooking"] if positive else []),
                    "unknown_nodes": ["food.cooking.baking"],
                }
            )
    return rows


def test_children_mask_parent_only_annotations_and_require_known_negatives():
    pytest.importorskip("numpy")
    rows = corpus()
    rows.append({**rows[0], "unknown_nodes": ["food.cooking", "food.cooking.baking"]})
    labels, _, mask, counts = child_targets(rows, tree())
    assert labels == ["food.cooking"]
    assert counts["food.cooking"] == {"positive": 6, "negative": 6, "trained": True}
    assert mask[-1, 0] == 0
    assert not counts["food.cooking.baking"]["trained"]
    paths = decode([["food"], []], [[0.8], [0.9]], labels, 0.5, tree())
    assert paths == [[["food", "food.cooking"]], []]


def test_phobert_child_head_trains_and_reloads_without_svc_or_test_rows(tmp_path):
    from kol.multimodal import digest

    np = pytest.importorskip("numpy")
    torch = pytest.importorskip("torch")
    pytest.importorskip("safetensors")
    rows = corpus()
    dataset = tmp_path / "dataset"
    dataset.mkdir()
    (dataset / "dataset.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
    (dataset / "taxonomy.json").write_text(json.dumps({"nodes": list(tree().values())}))
    checkpoint = tmp_path / "checkpoint"
    checkpoint.mkdir()
    (checkpoint / "encoder.safetensors").write_bytes(b"synthetic-encoder-identity")
    features = torch.tensor([[1.0 if i % 2 == 0 else -1.0, 1.0] for i in range(len(rows))])
    report = train_children(
        dataset, rows, features, np.ones((4, 1)), ["food"], 0.5, checkpoint, max_epochs=100
    )
    assert report["training_mode"] == "phobert-hierarchical-v1"
    assert report["taxonomy_checksum"] == digest({"nodes": list(tree().values())})
    assert report["test"] is None and report["trained_child_nodes"] == 1
    assert report["child_quality_gate_passed"]
    assert report["dev"]["children"]["micro_f1"] >= 0.95
    paths = predict_children(checkpoint, features[-4:], [["food"]] * 4)
    assert evaluate(rows[-4:], paths, tree()) == report["dev"]
    (checkpoint / "encoder.safetensors").write_bytes(b"different-encoder")
    with pytest.raises(ValueError, match="checksum"):
        predict_children(checkpoint, features[-4:], [["food"]] * 4)
    with pytest.raises(ValueError, match="Test rows"):
        train_children(
            dataset,
            [{**rows[0], "split": "test"}],
            features[:1],
            np.ones((1, 1)),
            ["food"],
            0.5,
            checkpoint,
            max_epochs=1,
        )
