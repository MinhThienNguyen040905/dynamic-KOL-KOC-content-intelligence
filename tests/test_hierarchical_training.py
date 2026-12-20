import json

import pytest

from kol.hierarchical_training import decode, evaluate, train_heads
from kol.taxonomy import Taxonomy

np = pytest.importorskip("numpy")
pytest.importorskip("sklearn")


def tree():
    specs = [
        ("root", None, 0),
        ("a", "root", 1),
        ("b", "root", 1),
        ("a.x", "a", 2),
        ("a.y", "a", 2),
        ("a.x.one", "a.x", 3),
    ]
    return Taxonomy(
        {
            "taxonomy_id": "test",
            "version": "test",
            "root_id": "root",
            "nodes": [{"id": n, "parent_id": p, "depth": d, "name": n} for n, p, d in specs],
        }
    )


def test_decoder_never_crosses_router_and_stops_at_parent_when_uncertain():
    labels = ["a.x", "a.x.one", "a.y"]
    result = decode(
        [["a"], ["b"], ["a"]],
        np.array([[0.8, 0.8, 0.1], [1, 1, 1], [0.2, 0.9, 0.1]]),
        labels,
        0.5,
        tree(),
    )
    assert result == [[["a", "a.x", "a.x.one"]], [["b"]], [["a"]]]


def test_evaluation_masks_unknown_children_instead_of_calling_them_false_positives():
    rows = [{"positive_nodes": ["a"], "unknown_nodes": ["a.x", "a.y", "a.x.one"]}]
    result = evaluate(rows, [[["a", "a.x", "a.x.one"]]], tree())
    assert result["children"]["predicted_known_positives"] == 0
    assert result["broad"]["micro_f1"] == 1


def test_head_support_uses_train_only_and_unobserved_siblings_remain_unsupported():
    from scipy.sparse import csr_matrix

    rows = [{"positive_nodes": ["a", "a.x"], "unknown_nodes": ["a.x.one"]} for _ in range(6)]
    rows += [{"positive_nodes": ["a", "a.y"], "unknown_nodes": []} for _ in range(6)]
    features = csr_matrix(np.array([[1, 0]] * 6 + [[0, 1]] * 6, dtype=float))
    labels, weight, bias, coverage = train_heads(
        features, rows, ["a.x", "a.x.one", "a.y"], tree(), 1, 5
    )
    assert labels == ["a.x", "a.y"] and weight.shape == (2, 2)
    assert not coverage["a.x.one"]["trained"]


def test_hierarchy_training_exports_valid_paths_and_preserves_frozen_splits(tmp_path, monkeypatch):
    import joblib
    from sklearn.feature_extraction.text import TfidfVectorizer

    from kol import hierarchical_training as trainer
    from kol import hierarchy_data
    from kol.multimodal import PreparationRequest, digest, prepare
    from kol.phobert_colab import sha256, write_json
    from kol.training_data import training_rows

    taxonomy = tree()
    round_dir, router = tmp_path / "round", tmp_path / "router"
    (round_dir / "dataset").mkdir(parents=True)
    router.mkdir()
    proposals, split_map = [], {}
    for split, count in (("train", 24), ("dev", 6), ("test", 3)):
        for i in range(count):
            word, path = [("alpha", ["a", "a.x"]), ("beta", ["a", "a.y"]), ("gamma", ["b"])][i % 3]
            request = PreparationRequest.model_validate(
                {
                    "content": {
                        "source": "synthetic",
                        "creator_id": "synthetic",
                        "source_id": f"{split}-{i}",
                        "source_revision": "r1",
                        "data_origin": "synthetic",
                        "content_type": "post",
                        "published_at": "2026-12-20T00:00:00Z",
                        "text": word + " " + word + " context " + split + str(i),
                    }
                }
            )
            key = prepare(request).content_key
            split_map[key] = split
            proposals.append(
                {
                    "request": request.model_dump(mode="json"),
                    "source_revision": "r1",
                    "label_origin": "llm_proposal",
                    "result": {
                        "analysis": {
                            "content_key": key,
                            "taxonomy_id": "test",
                            "taxonomy_version": "test",
                            "status": "classified",
                            "used_modalities": ["text"],
                            "topic_paths": [path],
                            "model_version": "synthetic",
                        }
                    },
                }
            )
    labels_file = round_dir / "combined-labels.jsonl"
    labels_file.write_text("".join(json.dumps(x) + "\n" for x in proposals))
    rows, _ = training_rows(labels_file, taxonomy)
    for row in rows:
        row.update(split=split_map[row["content_key"]], group_members=[row["content_key"]])
    (round_dir / "dataset/dataset.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows))
    write_json(
        round_dir / "dataset/manifest.json",
        {
            "dataset_digest": digest(rows),
            "taxonomy_version": "test",
            "taxonomy_checksum": digest(taxonomy.document),
        },
    )
    monkeypatch.setattr(hierarchy_data, "load_taxonomy", lambda version: taxonomy)
    feature = TfidfVectorizer(vocabulary={"alpha": 0, "beta": 1, "gamma": 2})
    feature.fit([r["text"] for r in rows if r["split"] == "train"])
    joblib.dump(feature, router / "vectorizer.joblib")
    np.savez(
        router / "head.npz",
        weight=np.array([[2, 2, -2], [-2, -2, 2]], dtype=np.float32),
        bias=np.array([-0.1, -0.1], dtype=np.float32),
    )
    write_json(
        router / "config.json",
        {
            "labels": ["a", "b"],
            "threshold": 0.5,
            "training_keys": [r["content_key"] for r in rows if r["split"] == "train"],
            "files": {n: sha256(router / n) for n in ("vectorizer.joblib", "head.npz")},
        },
    )
    output, registry = tmp_path / "output", tmp_path / "registry.json"
    trainer.run(round_dir, router, output, registry)
    report = json.loads((output / "metrics.json").read_text())
    assert report["test"] is None and report["trained_child_nodes"] == 2
    assert report["promoted_to_candidate_registry"] and report["dev"]["children"]["micro_f1"] > 0
    projected = [json.loads(x) for x in (output / "dataset/dataset.jsonl").read_text().splitlines()]
    assert {r["content_key"]: r["split"] for r in projected} == split_map
    assert trainer.predict(output / "best-model", ["alpha alpha", "beta beta", "gamma gamma"]) == [
        [["a", "a.x"]],
        [["a", "a.y"]],
        [["b"]],
    ]

    trainer.run(round_dir, router, output, registry)
    changed = json.loads((router / "config.json").read_text())
    changed["threshold"] = 0.6
    write_json(router / "config.json", changed)
    with pytest.raises(ValueError, match="identity changed"):
        trainer.run(round_dir, router, output, registry)
