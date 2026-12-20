"""Bounded CPU head blending on cached frozen features; dev selects, test reports once."""

import argparse
import json
from pathlib import Path

from kol.phobert_colab import atomic_copy, sha256, write_json
from kol.phobert_finetune import choose_threshold, validate_continuation
from kol.phobert_refit import fit_head, probabilities, select_candidate
from kol.phobert_train import metrics

POLICY = "frozen-v2-affine-blend-dev-v1"


def convert_normalization(weight, bias, old_mean, old_scale, new_mean, new_scale):
    """Express the same affine map under a different train-only standardization."""
    return weight * (new_scale / old_scale), bias + weight @ ((new_mean - old_mean) / old_scale)


def run(features_path, dataset, checkpoint, encoder_checkpoint, output):
    import numpy as np
    import torch
    from safetensors.torch import load_file, save_file

    if output.exists():
        raise ValueError("Use a new immutable experiment output")
    manifest = json.loads((dataset / "manifest.json").read_text(encoding="utf8"))
    records = [
        json.loads(r) for r in (dataset / "dataset.jsonl").read_text(encoding="utf8").splitlines()
    ]
    prior = json.loads((checkpoint / "config.json").read_text(encoding="utf8"))
    validate_continuation(prior, manifest, records)
    cached = np.load(features_path, allow_pickle=False)
    if str(cached["dataset_digest"]) != manifest["dataset_digest"]:
        raise ValueError("Cached features are for a different dataset")
    features = cached["features"]
    if features.shape[0] != len(records) or not np.isfinite(features).all():
        raise ValueError("Invalid frozen features")
    cached_run = json.loads((features_path.parent / "run-config.json").read_text())
    cached_status = json.loads((features_path.parent / "status.json").read_text())
    if (
        cached_status.get("state") != "finished"
        or cached_run.get("policy") != "frozen-v2-regularized-oof-head-v1"
    ):
        raise ValueError("Need a completed V2 frozen-feature extraction run")
    encoder_config = json.loads((encoder_checkpoint / "config.json").read_text())
    if (
        encoder_config.get("training_mode") != cached_run["policy"]
        or encoder_config.get("dataset_digest") != manifest["dataset_digest"]
        or encoder_config.get("run_identity") != cached_run
    ):
        raise ValueError("Encoder provenance mismatch")
    if sha256(encoder_checkpoint / "encoder.safetensors") != encoder_config["encoder_sha256"]:
        raise ValueError("Encoder checksum mismatch")
    labels = manifest["labels"]
    indices = {
        s: [i for i, r in enumerate(records) if r["split"] == s] for s in ("train", "dev", "test")
    }
    truth = np.asarray([[int(n in r["labels"]) for n in labels] for r in records])
    mean, scale = features[indices["train"]].mean(0), features[indices["train"]].std(0)
    scale[scale < 1e-6] = 1
    normalized = (features - mean) / scale
    old_norm = np.load(checkpoint / "normalization.npz", allow_pickle=False)
    old_head = load_file(str(checkpoint / "head.safetensors"))
    old_weight, old_bias = convert_normalization(
        old_head["weight"].numpy(),
        old_head["bias"].numpy(),
        old_norm["mean"],
        old_norm["scale"],
        mean,
        scale,
    )
    threshold, baseline = choose_threshold(
        truth[indices["dev"]],
        probabilities(normalized[indices["dev"]], old_weight, old_bias),
        labels,
    )
    best = {
        "name": "baseline-v2",
        "dev": baseline,
        "threshold": threshold,
        "weight": old_weight,
        "bias": old_bias,
    }
    history = [{"candidate": "baseline-v2", "dev": baseline, "threshold": threshold}]
    output.mkdir(parents=True)
    write_json(
        output / "run-config.json",
        {
            "policy": POLICY,
            "dataset_digest": manifest["dataset_digest"],
            "features_sha256": sha256(features_path),
            "source_encoder_sha256": encoder_config["encoder_sha256"],
            "algorithms": ["logistic", "linear_svc"],
            "C": [0.001, 0.01, 0.1],
            "new_head_fractions": [0.25, 0.5, 0.75, 1.0],
            "threshold_fit_split": "dev-global-scalar",
            "source_feature_run": cached_run,
        },
    )
    for algorithm in ("logistic", "linear_svc"):
        for c_value in (0.001, 0.01, 0.1):
            new_weight, new_bias, _ = fit_head(
                normalized[indices["train"]], truth[indices["train"]], algorithm, c_value
            )
            for fraction in (0.25, 0.5, 0.75, 1.0):
                weight = ((1 - fraction) * old_weight + fraction * new_weight).astype(np.float32)
                bias = ((1 - fraction) * old_bias + fraction * new_bias).astype(np.float32)
                threshold, candidate = choose_threshold(
                    truth[indices["dev"]],
                    probabilities(normalized[indices["dev"]], weight, bias),
                    labels,
                )
                name = f"{algorithm}-C{c_value}-fraction{fraction}"
                accepted = select_candidate(best["dev"], candidate)
                history.append(
                    {
                        "candidate": name,
                        "dev": candidate,
                        "threshold": threshold,
                        "accepted": accepted,
                    }
                )
                if accepted:
                    best = {
                        "name": name,
                        "dev": candidate,
                        "threshold": threshold,
                        "weight": weight,
                        "bias": bias,
                    }
                write_json(output / "history.json", history)
                print(
                    f"{name}: dev micro={candidate['micro_f1']:.6f}, macro={candidate['macro_f1_all_labels']:.6f}, accepted={accepted}",
                    flush=True,
                )
    folder = output / "best-model"
    folder.mkdir()
    for name in ("encoder.safetensors", "encoder-config.json", "vocab.txt", "bpe.codes"):
        atomic_copy(encoder_checkpoint / name, folder / name)
    save_file(
        {"weight": torch.from_numpy(best["weight"]), "bias": torch.from_numpy(best["bias"])},
        str(folder / "head.safetensors"),
    )
    np.savez(folder / "normalization.npz", mean=mean, scale=scale)
    config = {
        **encoder_config,
        "training_mode": POLICY,
        "selected_head": best["name"],
        "threshold": best["threshold"],
        "threshold_fit_split": "dev-global-scalar",
        "head_sha256": sha256(folder / "head.safetensors"),
        "oof_offsets": None,
        "run_identity": json.loads((output / "run-config.json").read_text()),
    }
    write_json(folder / "config.json", config)
    write_json(
        folder / "weights.json",
        {n: sha256(folder / n) for n in ("encoder.safetensors", "head.safetensors")},
    )
    # This is the only evaluation of test labels, after the complete bounded dev search.
    test = metrics(
        truth[indices["test"]],
        probabilities(normalized[indices["test"]], best["weight"], best["bias"]),
        best["threshold"],
        labels,
    )
    write_json(
        output / "metrics.json",
        {
            "training_mode": POLICY,
            "selected_head": best["name"],
            "baseline_dev": baseline,
            "dev": best["dev"],
            "test": test,
            "candidate_count": 24,
            "selection_split": "dev",
            "threshold_fit_split": "dev-global-scalar",
            "evaluation_kind": "agreement_with_AI_labels; not independent ground truth",
            "deployed": False,
        },
    )
    write_json(output / "status.json", {"state": "finished", "best_checkpoint_dir": str(folder)})
    print(
        json.dumps(
            {"selected": best["name"], "dev": best["dev"]["micro_f1"], "test": test["micro_f1"]}
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("features", "dataset", "checkpoint", "encoder-checkpoint", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    run(args.features, args.dataset, args.checkpoint, args.encoder_checkpoint, args.output)
