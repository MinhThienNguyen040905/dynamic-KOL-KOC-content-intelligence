"""Frozen V2 encoder, regularized heads and train-only out-of-fold decision offsets."""

import argparse
import json
import shutil
from pathlib import Path

from kol.phobert_colab import (
    atomic_copy,
    fp16_boundary,
    pack_articles,
    pool_articles,
    sha256,
    verify_bundle,
    write_json,
)
from kol.phobert_finetune import choose_threshold, validate_continuation
from kol.phobert_train import FEATURE_POLICY, metrics, validate_base_dir

POLICY = "frozen-v2-regularized-oof-head-v1"


def decision_cutoff(truth, scores):
    """Fit a label's decision boundary on train OOF scores only; ties prefer precision."""
    import numpy as np

    if truth.sum() == 0:
        return float(np.max(scores) + 1)
    choices = np.unique(np.quantile(scores, np.linspace(0.05, 0.95, 37)))
    best = (-1, float("-inf"))
    for cutoff in choices:
        predicted = scores >= cutoff
        tp = int((predicted & truth.astype(bool)).sum())
        denominator = int(predicted.sum() + truth.sum())
        score = 2 * tp / denominator if denominator else 0
        best = max(best, (score, float(cutoff)))
    return best[1]


def fit_head(features, truth, algorithm, c_value, *, folds=3):
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import StratifiedKFold
    from sklearn.svm import LinearSVC

    weights, biases, cutoffs = [], [], []
    for index in range(truth.shape[1]):
        target = truth[:, index].astype(int)
        positives = int(target.sum())
        if not 0 < positives < len(target):
            raise ValueError("Every refit label needs positive and negative train examples")

        def estimator(y):
            positive_weight = min(5.0, ((len(y) - y.sum()) / max(1, y.sum())) ** 0.5)
            kwargs = {
                "C": c_value,
                "class_weight": {0: 1.0, 1: positive_weight},
                "max_iter": 2000,
                "random_state": 363,
            }
            return (
                LogisticRegression(solver="lbfgs", **kwargs)
                if algorithm == "logistic"
                else LinearSVC(dual="auto", **kwargs)
            )

        count = min(folds, positives, len(target) - positives)
        if count < 2:
            raise ValueError("Insufficient positives for train-only OOF calibration")
        oof = np.zeros(len(target), dtype=np.float64)
        split = StratifiedKFold(n_splits=count, shuffle=True, random_state=363)
        for train, held_out in split.split(features, target):
            fold_mean, fold_scale = features[train].mean(0), features[train].std(0)
            fold_scale[fold_scale < 1e-6] = 1
            model = estimator(target[train]).fit(
                (features[train] - fold_mean) / fold_scale, target[train]
            )
            oof[held_out] = model.decision_function((features[held_out] - fold_mean) / fold_scale)
        cutoff = decision_cutoff(target, oof)
        model = estimator(target).fit(features, target)
        weights.append(model.coef_[0])
        biases.append(float(model.intercept_[0]) - cutoff)
        cutoffs.append(cutoff)
    # Folding the OOF decision offset into bias keeps a standard affine head + scalar threshold.
    return np.asarray(weights, dtype=np.float32), np.asarray(biases, dtype=np.float32), cutoffs


def probabilities(features, weight, bias):
    import numpy as np

    scores = np.clip(features @ weight.T + bias, -50, 50)
    return 1 / (1 + np.exp(-scores))


def select_candidate(current, candidate):
    # Do not buy a micro-F1 gain by reducing macro performance across rare labels.
    return (
        candidate["micro_f1"] > current["micro_f1"]
        and candidate["macro_f1_all_labels"] >= current["macro_f1_all_labels"]
    )


def train(root, output, persist):
    import numpy as np
    import torch
    from safetensors.torch import load_file, save_file
    from transformers import AutoModel, AutoTokenizer

    if not torch.cuda.is_available():
        raise RuntimeError("GPU is required for encoder feature extraction")
    bundle = verify_bundle(root)
    manifest = json.loads((root / "dataset/manifest.json").read_text())
    records = [
        json.loads(line) for line in (root / "dataset/dataset.jsonl").read_text().splitlines()
    ]
    prior = json.loads((root / "checkpoint/config.json").read_text())
    validate_continuation(prior, manifest, records)
    validate_base_dir(root / "base-model")
    output.mkdir(exist_ok=True, parents=True)
    persist.mkdir(exist_ok=True, parents=True)
    identity = {
        "bundle": bundle["bundle_digest"],
        "policy": POLICY,
        "algorithms": ["logistic", "linear_svc"],
        "C": [0.001, 0.01, 0.1],
        "oof_folds": 3,
    }
    config_file = persist / "run-config.json"
    if config_file.exists() and json.loads(config_file.read_text()) != identity:
        raise ValueError("Experiment identity changed")
    write_json(config_file, identity)
    if (persist / "status.json").exists() and json.loads((persist / "status.json").read_text()).get(
        "state"
    ) == "finished":
        return
    labels = manifest["labels"]
    indices = {
        s: [i for i, row in enumerate(records) if row["split"] == s]
        for s in ("train", "dev", "test")
    }
    truth = np.asarray([[int(label in row["labels"]) for label in labels] for row in records])
    torch.manual_seed(363)
    encoder = AutoModel.from_pretrained(
        str(root / "base-model"), local_files_only=True, use_safetensors=False
    )
    tail = torch.nn.ModuleList(list(encoder.encoder.layer[-2:]))
    tail.load_state_dict(load_file(str(root / "checkpoint/encoder-tail.safetensors")))
    del tail
    encoder.encoder.layer[9].register_forward_hook(fp16_boundary)
    encoder.requires_grad_(False)
    encoder.eval().to("cuda")
    tokenizer = AutoTokenizer.from_pretrained(
        str(root / "base-model"), use_fast=False, local_files_only=True
    )
    feature_path = persist / "features.npz"
    if feature_path.exists():
        data = np.load(feature_path, allow_pickle=False)
        features = data["features"]
        if str(data["dataset_digest"]) != manifest["dataset_digest"]:
            raise ValueError("Feature cache identity mismatch")
    else:
        features = []
        with torch.inference_mode():
            for start in range(0, len(records), 2):
                current = records[start : start + 2]
                batch, owners = pack_articles(
                    tokenizer, [r["segmented_text"] for r in current], "cuda"
                )
                with torch.autocast(device_type="cuda", dtype=torch.float16):
                    hidden = encoder(**batch).last_hidden_state
                features.extend(
                    pool_articles(hidden, batch["attention_mask"], owners, len(current))
                    .cpu()
                    .numpy()
                )
                if start % 100 == 0:
                    write_json(
                        persist / "status.json",
                        {"state": "extracting_features", "done": start, "total": len(records)},
                    )
                    print(f"Frozen features {start}/{len(records)}", flush=True)
        features = np.asarray(features, dtype=np.float32)
        temp = output / "features.npz"
        np.savez(temp, features=features, dataset_digest=manifest["dataset_digest"])
        atomic_copy(temp, feature_path)
    old_norm = np.load(root / "checkpoint/normalization.npz", allow_pickle=False)
    old_head = load_file(str(root / "checkpoint/head.safetensors"))
    old_weight, old_bias = old_head["weight"].numpy(), old_head["bias"].numpy()
    old_features = (features - old_norm["mean"]) / old_norm["scale"]
    baseline_probs = probabilities(old_features[indices["dev"]], old_weight, old_bias)
    old_threshold, baseline = choose_threshold(truth[indices["dev"]], baseline_probs, labels)
    best = {
        "name": "baseline-v2",
        "dev": baseline,
        "threshold": old_threshold,
        "weight": old_weight,
        "bias": old_bias,
        "mean": old_norm["mean"],
        "scale": old_norm["scale"],
    }
    mean = features[indices["train"]].mean(0)
    scale = features[indices["train"]].std(0)
    scale[scale < 1e-6] = 1
    normalized = ((features - mean) / scale).astype(np.float32)
    history = [{"candidate": "baseline-v2", "dev": baseline}]
    for algorithm in identity["algorithms"]:
        for c_value in identity["C"]:
            name = algorithm + "-C" + str(c_value)
            write_json(persist / "status.json", {"state": "refitting_head", "candidate": name})
            weight, bias, thresholds = fit_head(
                normalized[indices["train"]], truth[indices["train"]], algorithm, c_value
            )
            probs = probabilities(normalized[indices["dev"]], weight, bias)
            candidate = metrics(truth[indices["dev"]], probs, 0.5, labels)
            improved = select_candidate(best["dev"], candidate)
            history.append(
                {
                    "candidate": name,
                    "dev": candidate,
                    "accepted": improved,
                    "decision_offsets_fit_on": "train-OOF-only",
                }
            )
            write_json(persist / "history.json", history)
            print(
                f"{name}: dev micro={candidate['micro_f1']:.5f}, macro={candidate['macro_f1_all_labels']:.5f}, accepted={improved}",
                flush=True,
            )
            if improved:
                best = {
                    "name": name,
                    "dev": candidate,
                    "threshold": 0.5,
                    "weight": weight,
                    "bias": bias,
                    "mean": mean,
                    "scale": scale,
                    "oof_offsets": thresholds,
                }
    folder = persist / "best-model"
    folder.mkdir(exist_ok=True)
    save_file(
        {k: v.detach().cpu().contiguous() for k, v in encoder.state_dict().items()},
        str(output / "encoder.safetensors"),
    )
    atomic_copy(output / "encoder.safetensors", folder / "encoder.safetensors")
    save_file(
        {"weight": torch.from_numpy(best["weight"]), "bias": torch.from_numpy(best["bias"])},
        str(output / "head.safetensors"),
    )
    atomic_copy(output / "head.safetensors", folder / "head.safetensors")
    np.savez(output / "normalization.npz", mean=best["mean"], scale=best["scale"])
    atomic_copy(output / "normalization.npz", folder / "normalization.npz")
    for name in ("vocab.txt", "bpe.codes"):
        shutil.copyfile(root / "base-model" / name, folder / name)
    shutil.copyfile(root / "base-model/config.json", folder / "encoder-config.json")
    config = {
        **prior,
        "training_mode": POLICY,
        "feature_policy": FEATURE_POLICY + ";" + POLICY,
        "dataset_digest": manifest["dataset_digest"],
        "threshold": best["threshold"],
        "selected_head": best["name"],
        "trainable_encoder_blocks": [],
        "embedding_trainable": False,
        "prefix_boundary_precision": "float16_round_trip_after_block_9_straight_through",
        "training_keys": sorted(records[i]["content_key"] for i in indices["train"]),
        "evaluation_keys": {
            s: sorted(records[i]["content_key"] for i in indices[s]) for s in ("dev", "test")
        },
        "encoder_sha256": sha256(folder / "encoder.safetensors"),
        "head_sha256": sha256(folder / "head.safetensors"),
        "oof_offsets": best.get("oof_offsets"),
        "run_identity": identity,
    }
    for key in (
        "encoder_tail_sha256",
        "feature_cache",
        "prefix_cache",
        "previous_checkpoint",
        "base_directory",
        "dataset",
    ):
        config.pop(key, None)
    write_json(folder / "config.json", config)
    write_json(
        folder / "weights.json",
        {n: sha256(folder / n) for n in ("encoder.safetensors", "head.safetensors")},
    )
    # Test labels are evaluated once, after all train-OOF calibration and dev selection are complete.
    test_features = (features[indices["test"]] - best["mean"]) / best["scale"]
    test_probs = probabilities(test_features, best["weight"], best["bias"])
    report = {
        "evaluation_kind": "agreement_with_AI_labels; not independent ground truth",
        "training_mode": POLICY,
        "selected_head": best["name"],
        "best_epoch": 0,
        "epochs_completed": 0,
        "candidate_count": 6,
        "baseline_dev": baseline,
        "dev": best["dev"],
        "test": metrics(truth[indices["test"]], test_probs, best["threshold"], labels),
        "history": history,
        "selection_split": "dev",
        "threshold_fit_split": "dev" if best["name"] == "baseline-v2" else "train-OOF",
        "train_count": len(indices["train"]),
        "dev_count": len(indices["dev"]),
        "test_count": len(indices["test"]),
    }
    write_json(persist / "metrics.json", report)
    write_json(
        persist / "status.json",
        {"state": "finished", "best_checkpoint_dir": str(folder), "selected_head": best["name"]},
    )
    print(
        json.dumps(
            {
                "selected": best["name"],
                "dev": best["dev"]["micro_f1"],
                "test": report["test"]["micro_f1"],
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("bundle", "output", "persist"):
        parser.add_argument("--" + field, type=Path, required=True)
    args = parser.parse_args()
    train(args.bundle, args.output, args.persist)
