"""Masked child heads on the selected PhoBERT encoder; no test-set tuning or SVC."""

import hashlib
import json
from pathlib import Path


def topology(document):
    nodes = document["nodes"]
    if isinstance(nodes, list):
        nodes = {n["id"]: n for n in nodes}
    return nodes


def decode(roots, values, labels, threshold, nodes):
    indices = {n: i for i, n in enumerate(labels)}
    children = {}
    for n in labels:
        children.setdefault(nodes[n]["parent_id"], []).append(n)
    result = []
    for broad, row in zip(roots, values):
        paths = []

        def visit(path):
            selected = [n for n in children.get(path[-1], []) if row[indices[n]] >= threshold]
            if not selected:
                paths.append(path)
            for n in selected:
                visit(path + [n])

        for n in broad:
            visit([n])
        result.append(paths)
    return result


def evaluate(rows, paths, nodes):
    import numpy as np

    labels = sorted(n for n in nodes if nodes[n]["parent_id"] is not None)
    y = np.asarray([[n in r["positive_nodes"] for n in labels] for r in rows], dtype=bool)
    mask = np.asarray([[n not in r["unknown_nodes"] for n in labels] for r in rows], dtype=bool)
    p = np.asarray([[n in {n for path in item for n in path} for n in labels] for item in paths])

    def measure(ids):
        tp = (y[:, ids] & p[:, ids] & mask[:, ids]).sum(0)
        fp = (~y[:, ids] & p[:, ids] & mask[:, ids]).sum(0)
        fn = (y[:, ids] & ~p[:, ids] & mask[:, ids]).sum(0)
        den = 2 * tp + fp + fn
        return {
            "micro_f1": float(2 * tp.sum() / max(1, den.sum())),
            "macro_f1_all_labels": float(
                np.divide(2 * tp, den, out=np.zeros(len(ids)), where=den > 0).mean()
            )
            if ids
            else 0.0,
            "precision": float(tp.sum() / max(1, (tp + fp).sum())),
            "recall": float(tp.sum() / max(1, (tp + fn).sum())),
        }

    return {
        "broad": measure([i for i, n in enumerate(labels) if nodes[n]["depth"] == 1]),
        "children": measure([i for i, n in enumerate(labels) if nodes[n]["depth"] > 1]),
        "all_nodes": measure(list(range(len(labels)))),
    }


def child_targets(rows, nodes, *, min_samples=5):
    import numpy as np

    children = sorted(
        (n for n in nodes if nodes[n]["depth"] > 1), key=lambda n: (nodes[n]["depth"], n)
    )
    trained, counts = [], {}
    for n in children:
        parent = nodes[n]["parent_id"]
        known = [
            r
            for r in rows
            if r["split"] == "train"
            and parent in r["positive_nodes"]
            and n not in r["unknown_nodes"]
        ]
        pos = sum(n in r["positive_nodes"] for r in known)
        neg = len(known) - pos
        valid = (
            pos >= min_samples
            and neg >= min_samples
            and (nodes[parent]["depth"] == 1 or parent in trained)
        )
        counts[n] = {"positive": pos, "negative": neg, "trained": valid}
        if valid:
            trained.append(n)
    targets = np.asarray(
        [[n in r["positive_nodes"] for n in trained] for r in rows], dtype="float32"
    ).reshape(len(rows), len(trained))
    masks = np.asarray(
        [
            [
                n not in r["unknown_nodes"] and nodes[n]["parent_id"] in r["positive_nodes"]
                for n in trained
            ]
            for r in rows
        ],
        dtype="float32",
    ).reshape(len(rows), len(trained))
    return trained, targets, masks, counts


def train_children(
    dataset,
    broad_rows,
    features,
    dev_probs,
    broad_labels,
    broad_threshold,
    checkpoint,
    *,
    max_epochs=300,
):
    import numpy as np
    import torch
    from safetensors.torch import save_file

    from kol.phobert_colab import sha256, write_json

    detail = [
        json.loads(x) for x in (dataset / "dataset.jsonl").read_text(encoding="utf8").splitlines()
    ]
    by_key = {r["content_key"]: r for r in detail}
    rows = []
    for broad in broad_rows:
        if broad["split"] not in {"train", "dev"}:
            raise ValueError("Test rows are forbidden in child training/selection")
        row = by_key[broad["content_key"]]
        if any(row[k] != broad[k] for k in ("split", "text_digest", "labels", "source_revision")):
            raise ValueError("PhoBERT hierarchy input differs from canonical broad corpus")
        if row["split"] not in {"train", "dev"}:
            raise ValueError("Test rows are forbidden in child training/selection")
        rows.append(row)
    taxonomy = json.loads((dataset / "taxonomy.json").read_text(encoding="utf8"))
    taxonomy_checksum = hashlib.sha256(
        json.dumps(taxonomy, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()
    nodes = topology(taxonomy)
    labels, y, mask, counts = child_targets(rows, nodes)
    train_ids = [i for i, r in enumerate(rows) if r["split"] == "train"]
    dev_ids = [i for i, r in enumerate(rows) if r["split"] == "dev"]
    dev_rows = [rows[i] for i in dev_ids]
    roots = [[n for n, p in zip(broad_labels, v) if p >= broad_threshold] for v in dev_probs]
    device = features.device
    # Clone inference tensors so the head can backpropagate without retaining encoder graphs.
    features = features.detach().clone().float()
    feature_mean = features[train_ids].mean(0)
    feature_scale = features[train_ids].std(0, unbiased=False).clamp_min(1e-3)
    features = (features - feature_mean) / feature_scale
    torch.manual_seed(363)
    head = torch.nn.Linear(features.shape[1], len(labels)).to(device)
    targets, masks = torch.tensor(y, device=device), torch.tensor(mask, device=device)
    best, best_state, stale, selected_threshold, history = None, None, 0, 0.5, []
    raw_best = None
    best_loss = float("inf")
    if labels:
        pos = (targets[train_ids] * masks[train_ids]).sum(0)
        neg = ((1 - targets[train_ids]) * masks[train_ids]).sum(0)
        weight = (neg / pos.clamp_min(1)).sqrt().clamp(1, 10)
        optimizer = torch.optim.AdamW(head.parameters(), lr=3e-3, weight_decay=0.01)
        for epoch in range(max_epochs + 1):
            if epoch:
                head.train()
                optimizer.zero_grad(set_to_none=True)
                logits = head(features[train_ids])
                losses = torch.nn.functional.binary_cross_entropy_with_logits(
                    logits, targets[train_ids], pos_weight=weight, reduction="none"
                )
                loss = (
                    (losses * masks[train_ids]).sum(0) / masks[train_ids].sum(0).clamp_min(1)
                ).mean()
                loss.backward()
                optimizer.step()
            head.eval()
            with torch.no_grad():
                values = torch.sigmoid(head(features[dev_ids])).cpu().numpy()
            candidates = []
            for threshold in (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
                scores = evaluate(dev_rows, decode(roots, values, labels, threshold, nodes), nodes)
                child = scores["children"]
                key = (
                    child["micro_f1"] if child["precision"] >= 0.5 else -1,
                    child["macro_f1_all_labels"],
                    threshold,
                )
                candidates.append((key, threshold, scores))
            key, threshold, scores = max(candidates, key=lambda c: c[0])
            unconstrained = max(candidates, key=lambda c: c[2]["children"]["micro_f1"])
            if (
                raw_best is None
                or unconstrained[2]["children"]["micro_f1"]
                > raw_best["dev"]["children"]["micro_f1"]
            ):
                raw_best = {"epoch": epoch, "threshold": unconstrained[1], "dev": unconstrained[2]}
            with torch.no_grad():
                dev_losses = torch.nn.functional.binary_cross_entropy_with_logits(
                    head(features[dev_ids]), targets[dev_ids], pos_weight=weight, reduction="none"
                )
                dev_loss = float(
                    (
                        (dev_losses * masks[dev_ids]).sum(0) / masks[dev_ids].sum(0).clamp_min(1)
                    ).mean()
                )
            history.append(
                {
                    "epoch": epoch,
                    "child_dev_micro_f1": scores["children"]["micro_f1"],
                    "child_dev_precision": scores["children"]["precision"],
                    "dev_loss": dev_loss,
                }
            )
            if best is None or key > best:
                best, selected_threshold = key, threshold
                best_state = {k: v.detach().clone() for k, v in head.state_dict().items()}
            if dev_loss < best_loss - 1e-5:
                best_loss, stale = dev_loss, 0
            else:
                stale += 1
            if epoch >= min(50, max_epochs) and stale >= 30:
                break
        head.load_state_dict(best_state)
    with torch.no_grad():
        values = (
            torch.sigmoid(head(features[dev_ids])).cpu().numpy()
            if labels
            else np.empty((len(dev_ids), 0))
        )
    # No precision-qualified head: keep parent-only predictions instead of asserting detail.
    if best is not None and best[0] < 0:
        selected_threshold = 1.0
    scores = evaluate(dev_rows, decode(roots, values, labels, selected_threshold, nodes), nodes)
    weights_path = checkpoint / "child-head.safetensors"
    temporary = weights_path.with_name(weights_path.name + ".writing")
    save_file(
        {k: v.detach().cpu().contiguous() for k, v in head.state_dict().items()},
        str(temporary),
    )
    temporary.replace(weights_path)
    config = {
        "training_mode": "phobert-hierarchical-v1",
        "taxonomy_checksum": taxonomy_checksum,
        "child_training_policy": "train-standardized-per-node-bce-v2",
        "labels": labels,
        "threshold": selected_threshold,
        "nodes": nodes,
        "feature_dim": features.shape[1],
        "feature_mean": feature_mean.cpu().tolist(),
        "feature_scale": feature_scale.cpu().tolist(),
        "head_sha256": sha256(checkpoint / "child-head.safetensors"),
        "encoder_sha256": sha256(checkpoint / "encoder.safetensors"),
        "selection_split": "dev",
        "trained_child_nodes": len(labels),
    }
    write_json(checkpoint / "hierarchy-config.json", config)
    return {
        "training_mode": "phobert-hierarchical-v1",
        "taxonomy_checksum": taxonomy_checksum,
        "child_training_policy": "train-standardized-per-node-bce-v2",
        "dev": scores,
        "raw_best_candidate": raw_best,
        "child_quality_gate_passed": best is not None and best[0] >= 0,
        "test": None,
        "trained_broad_nodes": len(broad_labels),
        "trained_child_nodes": len(labels),
        "untrained_child_nodes": len(counts) - len(labels),
        "train_counts": counts,
        "history": history,
        "selection_split": "dev",
        "deployed": False,
        "depth_coverage": {str(d): sum(nodes[n]["depth"] == d for n in labels) for d in (2, 3, 4)},
    }


def predict_children(checkpoint, features, broad_predictions):
    """Decode pooled, normalized features from this exact exported PhoBERT encoder."""
    import torch
    from safetensors.torch import load_file

    from kol.phobert_colab import sha256

    checkpoint = Path(checkpoint)
    config = json.loads((checkpoint / "hierarchy-config.json").read_text(encoding="utf8"))
    if (
        sha256(checkpoint / "child-head.safetensors") != config["head_sha256"]
        or sha256(checkpoint / "encoder.safetensors") != config["encoder_sha256"]
    ):
        raise ValueError("PhoBERT child checkpoint checksum mismatch")
    head = torch.nn.Linear(config["feature_dim"], len(config["labels"])).to(features.device)
    head.load_state_dict(load_file(str(checkpoint / "child-head.safetensors")))
    with torch.no_grad():
        if "feature_mean" in config:
            mean = torch.tensor(config["feature_mean"], device=features.device)
            scale = torch.tensor(config["feature_scale"], device=features.device)
            features = (features.float() - mean) / scale
        values = torch.sigmoid(head(features.float())).cpu().numpy()
    return decode(broad_predictions, values, config["labels"], config["threshold"], config["nodes"])
