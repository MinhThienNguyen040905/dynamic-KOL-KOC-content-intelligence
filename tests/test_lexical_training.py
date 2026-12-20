import json

import pytest

from kol import lexical_training as training

np = pytest.importorskip("numpy")
pytest.importorskip("sklearn")


@pytest.mark.parametrize("evaluate_test", [True, False])
def test_lexical_search_fits_train_only_exports_and_reads_test_once(
    tmp_path, monkeypatch, evaluate_test
):
    dataset, output = tmp_path / "dataset", tmp_path / "experiment"
    dataset.mkdir()
    rows = []
    for split, count in (("train", 30), ("dev", 8), ("test", 8)):
        for i in range(count):
            label = "food" if i % 2 else "sports"
            text = "cooking kitchen food dinner" if i % 2 else "football sports match team"
            if split != "train":
                text += " heldoutcanary"
            rows.append(
                {"content_key": f"{split}-{i}", "split": split, "text": text, "labels": [label]}
            )
    (dataset / "dataset.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
    (dataset / "manifest.json").write_text(
        json.dumps({"labels": ["food", "sports"], "dataset_digest": "synthetic"})
    )
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"dev": {"micro_f1": 0.1, "macro_f1_all_labels": 0.1}}))
    original_metrics, calls = training.metrics, []

    def final_metrics(truth, scores, threshold, labels):
        calls.append(len(truth))
        assert (output / "history.json").exists()
        assert len(json.loads((output / "history.json").read_text())) == 6
        return original_metrics(truth, scores, threshold, labels)

    monkeypatch.setattr(training, "metrics", final_metrics)
    training.run(dataset, baseline, output, evaluate_test=evaluate_test)
    assert calls == ([8] if evaluate_test else [])
    result = json.loads((output / "metrics.json").read_text())
    assert result["deployed"] is False
    assert (result["test"]["micro_f1"] == 1) if evaluate_test else result["test"] is None
    import joblib

    transformer = joblib.load(output / "best-model/vectorizer.joblib")
    components = (
        [transformer]
        if hasattr(transformer, "vocabulary_")
        else [v for _, v in transformer.transformer_list]
    )
    assert all("heldoutcanary" not in v.vocabulary_ for v in components)
    assert training.predict(
        output / "best-model", ["football sports match team", "cooking kitchen food dinner"]
    ) == [["sports"], ["food"]]
    with (output / "best-model/head.npz").open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError, match="checksum"):
        training.predict(output / "best-model", ["food"])
