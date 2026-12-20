"""Bounded word/character TF-IDF topic experiment, with train-only vocabulary."""

import argparse
import json
import time
from pathlib import Path

from kol.phobert_colab import sha256, write_json
from kol.phobert_finetune import choose_threshold
from kol.phobert_train import metrics

POLICY = "tfidf-linear-svc-v1"


def predict(checkpoint, texts):
    """Load our trusted local artifact; never accept an untrusted joblib file."""
    import joblib
    import numpy as np

    config = json.loads((checkpoint / "config.json").read_text(encoding="utf8"))
    for name in ("vectorizer.joblib", "head.npz"):
        if sha256(checkpoint / name) != config["files"][name]:
            raise ValueError("Lexical model checksum mismatch")
    transformer = joblib.load(checkpoint / "vectorizer.joblib")
    with np.load(checkpoint / "head.npz", allow_pickle=False) as head:
        values = scores(transformer.transform(texts), head["weight"], head["bias"])
    return [
        [label for label, value in zip(config["labels"], row) if value >= config["threshold"]]
        for row in values
    ]


def vectorizer(mode):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.pipeline import FeatureUnion

    word = TfidfVectorizer(
        ngram_range=(1, 2), min_df=2, sublinear_tf=True, max_features=40000, strip_accents=None
    )
    if mode == "word":
        return word
    return FeatureUnion(
        [
            ("word", word),
            (
                "char",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    min_df=3,
                    sublinear_tf=True,
                    max_features=60000,
                ),
            ),
        ],
        transformer_weights={"word": 1.0, "char": 0.7},
    )


def fit_labels(features, truth, c_value):
    import numpy as np
    from sklearn.svm import LinearSVC

    models = []
    for target in truth.T:
        positive = int(target.sum())
        if not 0 < positive < len(target):
            raise ValueError("Each label needs positive and negative train examples")
        weight = min(5.0, ((len(target) - positive) / positive) ** 0.5)
        model = LinearSVC(
            C=c_value,
            class_weight={0: 1.0, 1: weight},
            dual="auto",
            max_iter=5000,
            random_state=363,
        )
        model.fit(features, target)
        models.append(model)
    return np.vstack([m.coef_[0] for m in models]).astype(np.float32), np.array(
        [m.intercept_[0] for m in models], dtype=np.float32
    )


def scores(features, weight, bias):
    import numpy as np

    values = np.clip(features @ weight.T + bias, -50, 50)
    return 1 / (1 + np.exp(-values))


def run(dataset, baseline_metrics, output, *, evaluate_test=True):
    import joblib
    import numpy as np

    if output.exists():
        raise ValueError("Use a new immutable output")
    manifest = json.loads((dataset / "manifest.json").read_text(encoding="utf8"))
    records = [
        json.loads(r) for r in (dataset / "dataset.jsonl").read_text(encoding="utf8").splitlines()
    ]
    baseline = json.loads(baseline_metrics.read_text(encoding="utf8"))
    labels = manifest["labels"]
    if set(baseline["dev"].get("per_label", labels)) != set(labels):
        raise ValueError("Baseline and dataset label sets differ")
    indices = {
        s: [i for i, r in enumerate(records) if r["split"] == s] for s in ("train", "dev", "test")
    }
    if not all(indices.values()):
        raise ValueError("Train, dev and test splits are required")
    # Fit vocabulary/IDF and classifiers strictly on train; no creator ID input.
    texts = {s: [records[i]["text"] for i in ids] for s, ids in indices.items()}
    truth = {
        s: np.asarray([[int(n in records[i]["labels"]) for n in labels] for i in ids])
        for s, ids in indices.items()
    }
    output.mkdir(parents=True)
    identity = {
        "policy": POLICY,
        "dataset_digest": manifest["dataset_digest"],
        "dataset_file_sha256": sha256(dataset / "dataset.jsonl"),
        "baseline_metrics_sha256": sha256(baseline_metrics),
        "taxonomy": {
            k: manifest.get(k) for k in ("taxonomy_id", "taxonomy_version", "taxonomy_checksum")
        },
        "modes": ["word", "word_char"],
        "C": [0.25, 1.0, 4.0],
        "selection_split": "dev",
        "threshold_fit_split": "dev-global-scalar",
        "created_at": time.time(),
        "evaluate_test": evaluate_test,
    }
    write_json(output / "run-config.json", identity)
    history, best = [], None
    for mode in identity["modes"]:
        transformer = vectorizer(mode)
        train = transformer.fit_transform(texts["train"])
        dev = transformer.transform(texts["dev"])
        for c_value in identity["C"]:
            name = f"{mode}-C{c_value}"
            write_json(
                output / "status.json",
                {"state": "running", "candidate": name, "heartbeat_at": time.time()},
            )
            weight, bias = fit_labels(train, truth["train"], c_value)
            threshold, measured = choose_threshold(truth["dev"], scores(dev, weight, bias), labels)
            eligible = (
                measured["micro_f1"] > baseline["dev"]["micro_f1"]
                and measured["macro_f1_all_labels"] >= baseline["dev"]["macro_f1_all_labels"]
            )
            accepted = eligible and (best is None or measured["micro_f1"] > best["dev"]["micro_f1"])
            history.append(
                {
                    "candidate": name,
                    "dev": measured,
                    "threshold": threshold,
                    "eligible_vs_baseline": eligible,
                    "accepted": accepted,
                }
            )
            write_json(output / "history.json", history)
            print(
                f"{name}: dev micro={measured['micro_f1']:.6f}, macro={measured['macro_f1_all_labels']:.6f}, accepted={accepted}",
                flush=True,
            )
            if accepted:
                best = {
                    "name": name,
                    "dev": measured,
                    "threshold": threshold,
                    "transformer": transformer,
                    "weight": weight,
                    "bias": bias,
                }
    report = {
        "training_mode": POLICY,
        "selection_split": "dev",
        "candidate_count": 6,
        "baseline_dev": baseline["dev"],
        "selected": best["name"] if best else None,
        "dev": best["dev"] if best else None,
        "test": None,
        "deployed": False,
        "evaluation_kind": "agreement_with_AI_labels; not independent ground truth",
    }
    if best:
        folder = output / "best-model"
        folder.mkdir()
        joblib.dump(best["transformer"], folder / "vectorizer.joblib")
        np.savez(folder / "head.npz", weight=best["weight"], bias=best["bias"])
        config = {
            **identity,
            "selected": best["name"],
            "labels": labels,
            "threshold": best["threshold"],
            "score_calibration": "uncalibrated sigmoid decision scores",
            "training_keys": [records[i]["content_key"] for i in indices["train"]],
            "evaluation_keys": {
                s: [records[i]["content_key"] for i in indices[s]] for s in ("dev", "test")
            },
            "files": {n: sha256(folder / n) for n in ("vectorizer.joblib", "head.npz")},
        }
        write_json(folder / "config.json", config)
        # One test evaluation after the complete dev-only candidate search.
        if evaluate_test:
            test = best["transformer"].transform(texts["test"])
            report["test"] = metrics(
                truth["test"], scores(test, best["weight"], best["bias"]), best["threshold"], labels
            )
    write_json(output / "metrics.json", report)
    write_json(
        output / "status.json",
        {
            "state": "finished",
            "selected": report["selected"],
            "heartbeat_at": time.time(),
            "candidate_count": len(history),
        },
    )
    print(
        json.dumps({"selected": report["selected"], "dev": report["dev"], "test": report["test"]}),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dataset", "baseline-metrics", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--dev-only", action="store_true")
    args = parser.parse_args()
    run(args.dataset, args.baseline_metrics, args.output, evaluate_test=not args.dev_only)
