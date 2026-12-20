"""Conditional child classifiers over a pinned taxonomy; parent-only fallback is valid."""

import argparse
import json
import shutil
import time
from collections import Counter
from pathlib import Path

from kol.hierarchy_data import build
from kol.lexical_training import predict as predict_router
from kol.lexical_training import scores, vectorizer
from kol.multimodal import digest
from kol.phobert_colab import sha256, write_json
from kol.taxonomy import Taxonomy

POLICY = "conditional-tfidf-taxonomy-v1"


def decode(broad_predictions, values, labels, threshold, tree):
    indices = {n: i for i, n in enumerate(labels)}
    children = {}
    for node in labels:
        children.setdefault(tree.nodes[node]["parent_id"], []).append(node)
    result = []
    for roots, row in zip(broad_predictions, values):
        paths = []

        def visit(path):
            selected = [n for n in children.get(path[-1], []) if row[indices[n]] >= threshold]
            if not selected:
                paths.append(path)
            else:
                for node in selected:
                    visit(path + [node])

        for root in roots:
            if root not in tree.nodes or tree.nodes[root]["parent_id"] != tree.root:
                raise ValueError("Router returned an invalid broad node")
            visit([root])
        tree.validate_paths(paths)
        result.append(paths)
    return result


def evaluate(rows, predictions, tree):
    import numpy as np

    nodes = sorted(set(tree.nodes) - {tree.root})
    truth = np.asarray([[n in r["positive_nodes"] for n in nodes] for r in rows])
    known = np.asarray([[n not in r["unknown_nodes"] for n in nodes] for r in rows])
    guessed = np.asarray(
        [[n in {n for path in paths for n in path} for n in nodes] for paths in predictions]
    )

    def measure(indices):
        y, p, mask = truth[:, indices], guessed[:, indices], known[:, indices]
        tp = ((y & p) & mask).sum(0)
        fp = ((~y & p) & mask).sum(0)
        fn = ((y & ~p) & mask).sum(0)
        denominator = 2 * tp + fp + fn
        f1 = np.divide(
            2 * tp, denominator, out=np.zeros(len(indices), dtype=float), where=denominator > 0
        )
        total_tp, total_fp, total_fn = int(tp.sum()), int(fp.sum()), int(fn.sum())
        return {
            "micro_f1": 2 * total_tp / max(1, 2 * total_tp + total_fp + total_fn),
            "macro_f1_all_labels": float(f1.mean()) if len(f1) else 0,
            "precision": total_tp / max(1, total_tp + total_fp),
            "recall": total_tp / max(1, total_tp + total_fn),
            "positive_support": int((y & mask).sum()),
            "predicted_known_positives": total_tp + total_fp,
            "evaluated_nodes": len(indices),
        }

    return {
        "broad": measure([i for i, n in enumerate(nodes) if tree.nodes[n]["depth"] == 1]),
        "children": measure([i for i, n in enumerate(nodes) if tree.nodes[n]["depth"] > 1]),
        "all_nodes": measure(list(range(len(nodes)))),
    }


def load(checkpoint):
    import joblib
    import numpy as np

    config = json.loads((checkpoint / "config.json").read_text(encoding="utf8"))
    for name, expected in config["files"].items():
        target = (checkpoint / name).resolve()
        if not target.is_relative_to(checkpoint.resolve()) or sha256(target) != expected:
            raise ValueError("Hierarchy checkpoint checksum/path mismatch")
    tree = Taxonomy(config["taxonomy"])
    if digest(tree.document) != config["taxonomy_checksum"]:
        raise ValueError("Hierarchy taxonomy snapshot checksum mismatch")
    feature = joblib.load(checkpoint / "detail-vectorizer.joblib")
    with np.load(checkpoint / "heads.npz", allow_pickle=False) as arrays:
        weight, bias = arrays["weight"], arrays["bias"]
    return config, tree, feature, weight, bias


def predict(checkpoint, texts):
    config, tree, feature, weight, bias = load(checkpoint)
    roots = predict_router(checkpoint / "router", texts)
    values = scores(feature.transform(texts), weight, bias)
    return decode(roots, values, config["child_labels"], config["threshold"], tree)


def train_heads(features, rows, labels, tree, c_value, min_samples):
    import numpy as np
    from sklearn.svm import LinearSVC

    trained, weights, biases, coverage = [], [], [], {}
    for label in labels:
        parent = tree.nodes[label]["parent_id"]
        indices = [
            i
            for i, r in enumerate(rows)
            if parent in r["positive_nodes"] and label not in r["unknown_nodes"]
        ]
        y = np.asarray([int(label in rows[i]["positive_nodes"]) for i in indices])
        positive, negative = int(y.sum()), len(y) - int(y.sum())
        coverage[label] = {
            "positive": positive,
            "negative": negative,
            "trained": positive >= min_samples and negative >= min_samples,
        }
        if not coverage[label]["trained"]:
            continue
        estimator = LinearSVC(
            C=c_value,
            class_weight={0: 1, 1: min(5, (negative / positive) ** 0.5)},
            dual="auto",
            max_iter=5000,
            random_state=363,
        )
        estimator.fit(features[indices], y)
        trained.append(label)
        weights.append(estimator.coef_[0])
        biases.append(estimator.intercept_[0])
    if not trained:
        raise ValueError("No child labels have enough positive and negative train examples")
    reachable = []
    for index, label in enumerate(trained):
        parent = tree.nodes[label]["parent_id"]
        valid = True
        while tree.nodes[parent]["depth"] > 1:
            if parent not in trained:
                valid = False
                break
            parent = tree.nodes[parent]["parent_id"]
        if valid:
            reachable.append(index)
        else:
            coverage[label].update(trained=False, reason="ancestor_not_supported")
    if not reachable:
        raise ValueError("No child heads are reachable from supported broad roots")
    return (
        [trained[i] for i in reachable],
        np.asarray(weights, dtype=np.float32)[reachable],
        np.asarray(biases, dtype=np.float32)[reachable],
        coverage,
    )


def run(round_dir, router, output, registry, *, min_samples=5):
    import joblib
    from threadpoolctl import threadpool_limits

    if (output / "status.json").exists():
        status = json.loads((output / "status.json").read_text())
        if status.get("state") == "finished":
            prior = json.loads((output / "run-config.json").read_text())
            data = json.loads((output / "dataset/manifest.json").read_text())
            source = json.loads((round_dir / "dataset/manifest.json").read_text())
            if (
                prior["router_config_sha256"] != sha256(router / "config.json")
                or data["broad_dataset_digest"] != source["dataset_digest"]
                or data["source_sha256"] != sha256(round_dir / "combined-labels.jsonl")
                or prior["min_samples"] != min_samples
            ):
                raise ValueError("Finished hierarchy run identity changed")
            return
        raise ValueError("Partial hierarchy output needs inspection; use a new run")
    output.mkdir(parents=True, exist_ok=True)
    manifest = build(round_dir / "dataset", round_dir / "combined-labels.jsonl", output / "dataset")
    tree = Taxonomy(json.loads((output / "dataset/taxonomy.json").read_text(encoding="utf8")))
    rows = [
        json.loads(x)
        for x in (output / "dataset/dataset.jsonl").read_text(encoding="utf8").splitlines()
    ]
    by_split = {s: [r for r in rows if r["split"] == s] for s in ("train", "dev", "test")}
    train_rows, dev_rows = by_split["train"], by_split["dev"]
    router_config = json.loads((router / "config.json").read_text(encoding="utf8"))
    broad_nodes = {n for n in tree.nodes if tree.nodes[n]["parent_id"] == tree.root}
    if set(router_config["labels"]) != broad_nodes:
        raise ValueError("Router does not match hierarchical taxonomy")
    if any(r["content_key"] in router_config["training_keys"] for r in dev_rows + by_split["test"]):
        raise ValueError("Router trained on frozen evaluation samples")
    identity = {
        "policy": POLICY,
        "dataset_digest": manifest["dataset_digest"],
        "router_config_sha256": sha256(router / "config.json"),
        "min_samples": min_samples,
        "C": [0.25, 1.0, 4.0],
        "thresholds": [0.4, 0.5, 0.6, 0.7],
        "selection_split": "dev",
        "taxonomy_checksum": manifest["taxonomy_checksum"],
        "test_evaluated": False,
    }
    write_json(output / "run-config.json", identity)
    feature = vectorizer("word_char")
    x_train = feature.fit_transform([r["text"] for r in train_rows])
    x_dev = feature.transform([r["text"] for r in dev_rows])
    roots = predict_router(router, [r["text"] for r in dev_rows])
    baseline = evaluate(dev_rows, [[[n] for n in ns] for ns in roots], tree)
    child_nodes = sorted(n for n in tree.nodes if tree.nodes[n]["depth"] > 1)
    history, best, all_coverage = [], None, None
    with threadpool_limits(limits=2):
        for c_value in identity["C"]:
            write_json(
                output / "status.json",
                {"state": "training", "C": c_value, "heartbeat_at": time.time()},
            )
            labels, weight, bias, all_coverage = train_heads(
                x_train, train_rows, child_nodes, tree, c_value, min_samples
            )
            values = scores(x_dev, weight, bias)
            for threshold in identity["thresholds"]:
                paths = decode(roots, values, labels, threshold, tree)
                measured = evaluate(dev_rows, paths, tree)
                child = measured["children"]
                eligible = child["precision"] >= 0.5 and child["micro_f1"] > 0
                candidate = {
                    "C": c_value,
                    "threshold": threshold,
                    "dev": measured,
                    "eligible": eligible,
                }
                history.append(candidate)
                if (
                    best is None
                    or (
                        eligible,
                        child["micro_f1"],
                        child["macro_f1_all_labels"],
                        child["precision"],
                    )
                    > best["rank"]
                ):
                    best = {
                        **candidate,
                        "rank": (
                            eligible,
                            child["micro_f1"],
                            child["macro_f1_all_labels"],
                            child["precision"],
                        ),
                        "weight": weight,
                        "bias": bias,
                        "labels": labels,
                    }
                write_json(output / "history.json", history)
                print(
                    f"Hierarchy C={c_value} threshold={threshold}: child F1={child['micro_f1']:.4f} precision={child['precision']:.4f} eligible={eligible}",
                    flush=True,
                )
    folder = output / "best-model"
    folder.mkdir()
    (folder / "router").mkdir()
    for name in ("config.json", "vectorizer.joblib", "head.npz"):
        shutil.copyfile(router / name, folder / "router" / name)
    joblib.dump(feature, folder / "detail-vectorizer.joblib")
    import numpy as np

    np.savez_compressed(folder / "heads.npz", weight=best["weight"], bias=best["bias"])
    files = [
        "detail-vectorizer.joblib",
        "heads.npz",
        "router/config.json",
        "router/vectorizer.joblib",
        "router/head.npz",
    ]
    config = {
        **identity,
        "taxonomy": tree.document,
        "child_labels": best["labels"],
        "threshold": best["threshold"],
        "C": best["C"],
        "fallback": "stop at parent when no learned child passes threshold",
        "score_calibration": "uncalibrated sigmoid decision scores",
        "files": {n: sha256(folder / n) for n in files},
        "training_keys": [r["content_key"] for r in train_rows],
        "evaluation_keys": {s: [r["content_key"] for r in by_split[s]] for s in ("dev", "test")},
    }
    write_json(folder / "config.json", config)
    child_count = len(best["labels"])
    report = {
        "training_mode": POLICY,
        "dataset_digest": manifest["dataset_digest"],
        "taxonomy_checksum": manifest["taxonomy_checksum"],
        "total_taxonomy_nodes": len(tree.nodes) - 1,
        "trained_broad_nodes": len(broad_nodes),
        "trained_child_nodes": child_count,
        "untrained_child_nodes": len(child_nodes) - child_count,
        "train_counts": all_coverage,
        "depth_coverage": dict(Counter(tree.nodes[n]["depth"] for n in best["labels"])),
        "baseline_parent_only_dev": baseline,
        "dev": best["dev"],
        "test": None,
        "eligible": best["eligible"],
        "selection_split": "dev",
        "min_samples": min_samples,
        "C": best["C"],
        "threshold": best["threshold"],
        "splits": manifest["splits"],
        "label_quality": manifest["label_quality"],
        "deployed": False,
    }
    previous = json.loads(registry.read_text(encoding="utf8")) if registry.exists() else None
    promote = best["eligible"]
    if previous:
        prior_config = json.loads(
            (Path(previous["checkpoint"]) / "config.json").read_text(encoding="utf8")
        )
        if prior_config["taxonomy_checksum"] != manifest["taxonomy_checksum"]:
            raise ValueError("Hierarchy registry taxonomy changed; use a separate version")
        prior = evaluate(
            dev_rows, predict(Path(previous["checkpoint"]), [r["text"] for r in dev_rows]), tree
        )
        report["previous_dev_on_same_reference"] = prior
        promote = bool(
            promote
            and best["dev"]["children"]["micro_f1"] > prior["children"]["micro_f1"]
            and best["dev"]["children"]["macro_f1_all_labels"]
            >= prior["children"]["macro_f1_all_labels"]
            and best["dev"]["broad"]["micro_f1"] >= prior["broad"]["micro_f1"]
            and best["dev"]["broad"]["macro_f1_all_labels"] >= prior["broad"]["macro_f1_all_labels"]
        )
    report["promoted_to_candidate_registry"] = promote
    write_json(output / "metrics.json", report)
    if promote:
        write_json(
            registry,
            {
                "checkpoint": str(folder),
                "metrics": str(output / "metrics.json"),
                "selection_split": "dev",
                "deployed": False,
            },
        )
    write_json(
        output / "status.json",
        {
            "state": "finished",
            "trained_child_nodes": child_count,
            "promoted": promote,
            "heartbeat_at": time.time(),
        },
    )
    print(
        json.dumps(
            {
                "trained_child_nodes": child_count,
                "child_dev": best["dev"]["children"],
                "promoted": promote,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("round", "router", "output", "registry"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    run(args.round, args.router, args.output, args.registry)
