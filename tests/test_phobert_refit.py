import pytest

from kol.phobert_blend import convert_normalization
from kol.phobert_refit import decision_cutoff, fit_head, probabilities, select_candidate

np = pytest.importorskip("numpy")
pytest.importorskip("sklearn")


def test_oof_head_separates_signal_and_exports_affine_decisions():
    rng = np.random.default_rng(363)
    features = rng.normal(size=(180, 5)).astype(np.float32)
    truth = np.column_stack((features[:, 0] > 0.6, features[:, 1] < -0.6)).astype(int)
    for algorithm in ("logistic", "linear_svc"):
        weight, bias, cutoffs = fit_head(features, truth, algorithm, 0.01)
        predictions = probabilities(features, weight, bias) >= 0.5
        assert np.mean(predictions == truth) > 0.9
        assert np.array_equal(predictions, features @ weight.T + bias >= 0)
        assert weight.shape == (2, 5) and len(cutoffs) == 2


def test_oof_rejects_single_positive_instead_of_calibrating_on_training_fit():
    with pytest.raises(ValueError, match="Insufficient positives"):
        fit_head(np.arange(20).reshape(10, 2), np.eye(10, 1, dtype=int), "logistic", 0.01)


def test_cutoff_and_selection_protect_rare_label_performance():
    truth = np.array([0, 0, 1, 1])
    scores = np.array([-4, -3, 2, 3])
    assert np.array_equal(scores >= decision_cutoff(truth, scores), truth.astype(bool))
    current = {"micro_f1": 0.6, "macro_f1_all_labels": 0.35}
    assert not select_candidate(current, {"micro_f1": 0.61, "macro_f1_all_labels": 0.34})
    assert select_candidate(current, {"micro_f1": 0.61, "macro_f1_all_labels": 0.36})


def test_blending_converts_normalization_without_changing_old_model_logits():
    rng = np.random.default_rng(363)
    features, weight = rng.normal(size=(20, 8)), rng.normal(size=(3, 8))
    bias = rng.normal(size=3)
    old_mean, new_mean = rng.normal(size=8), rng.normal(size=8)
    old_scale, new_scale = rng.uniform(0.2, 2, size=8), rng.uniform(0.2, 2, size=8)
    converted_weight, converted_bias = convert_normalization(
        weight, bias, old_mean, old_scale, new_mean, new_scale
    )
    expected = ((features - old_mean) / old_scale) @ weight.T + bias
    actual = ((features - new_mean) / new_scale) @ converted_weight.T + converted_bias
    np.testing.assert_allclose(actual, expected, atol=1e-10)


def test_cached_blend_selects_only_on_dev_and_evaluates_test_once(tmp_path, monkeypatch):
    import json

    torch = pytest.importorskip("torch")
    from safetensors.torch import save_file

    from kol import phobert_blend as blend
    from kol.phobert_colab import sha256

    rng = np.random.default_rng(363)
    features = rng.normal(size=(36, 4)).astype(np.float32)
    truth = np.column_stack((features[:, 0] > 0, features[:, 1] > 0)).astype(int)
    folders = {n: tmp_path / n for n in ("cached", "dataset", "checkpoint", "encoder")}
    for path in folders.values():
        path.mkdir()
    dataset, checkpoint, cached, encoder = [
        folders[n] for n in ("dataset", "checkpoint", "cached", "encoder")
    ]
    labels = ["a", "b"]
    records = [
        {
            "split": "train" if i < 24 else "dev" if i < 30 else "test",
            "labels": [n for j, n in enumerate(labels) if truth[i, j]],
        }
        for i in range(36)
    ]
    (dataset / "dataset.jsonl").write_text("\n".join(json.dumps(r) for r in records))
    (dataset / "manifest.json").write_text(
        json.dumps({"dataset_digest": "fixed", "labels": labels})
    )
    np.savez(cached / "features.npz", features=features, dataset_digest="fixed")
    (cached / "run-config.json").write_text(
        json.dumps({"policy": "frozen-v2-regularized-oof-head-v1"})
    )
    (cached / "status.json").write_text('{"state":"finished"}')
    (checkpoint / "config.json").write_text("{}")
    np.savez(checkpoint / "normalization.npz", mean=np.zeros(4), scale=np.ones(4))
    save_file(
        {"weight": torch.zeros((2, 4)), "bias": torch.zeros(2)},
        str(checkpoint / "head.safetensors"),
    )
    for name in ("encoder.safetensors", "encoder-config.json", "vocab.txt", "bpe.codes"):
        (encoder / name).write_bytes(b"synthetic")
    (encoder / "config.json").write_text(
        json.dumps(
            {
                "training_mode": "frozen-v2-regularized-oof-head-v1",
                "dataset_digest": "fixed",
                "run_identity": {"policy": "frozen-v2-regularized-oof-head-v1"},
                "encoder_sha256": sha256(encoder / "encoder.safetensors"),
            }
        )
    )
    monkeypatch.setattr(blend, "validate_continuation", lambda *args: None)
    fitting_calls, test_calls = [], []
    original_threshold, original_metrics = blend.choose_threshold, blend.metrics

    def head(x, y, *args):
        np.testing.assert_array_equal(y, truth[:24])
        fitting_calls.append(len(x))
        return (
            np.array([[2, 0, 0, 0], [0, 2, 0, 0]], dtype=np.float32),
            np.zeros(2, dtype=np.float32),
            [],
        )

    def threshold(y, probabilities, names):
        np.testing.assert_array_equal(y, truth[24:30])
        return original_threshold(y, probabilities, names)

    def test_metrics(y, probabilities, threshold, names):
        np.testing.assert_array_equal(y, truth[30:])
        test_calls.append(1)
        return original_metrics(y, probabilities, threshold, names)

    monkeypatch.setattr(blend, "fit_head", head)
    monkeypatch.setattr(blend, "choose_threshold", threshold)
    monkeypatch.setattr(blend, "metrics", test_metrics)
    output = tmp_path / "output"
    blend.run(cached / "features.npz", dataset, checkpoint, encoder, output)
    assert len(fitting_calls) == 6 and test_calls == [1]
    assert len(json.loads((output / "history.json").read_text())) == 25
    assert json.loads((output / "metrics.json").read_text())["deployed"] is False
