"""CPU baseline: frozen PhoBERT features and a trained multilabel broad-topic head."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

BASE_MODEL = "vinai/phobert-base"
BASE_REVISION = "ce23bbd954438fd5299906435183a8f9c93d009a"
FEATURE_POLICY = (
    "vncorenlp-1.2-wseg;256-token-nonoverlap-chunks;masked-mean;chunk-token-weighted-v1"
)
VNCORE_REVISION = "62bbc58fe5d113c898eae112656be97dcf50b3a0"
VNCORE_FILES = {
    "VnCoreNLP-1.2.jar": "9e2811cdbc2ddfc71d04be5dc36e185c88dcd1ad4d5d69e4ff2e1369dccf7793",
    "models/wordsegmenter/vi-vocab": "0a47c5b55bbce163029d37730a67b9479740388695c29c106c112b815613eaa5",
    "models/wordsegmenter/wordsegmenter.rdr": "9e62f96bd93e37a24f364238e8d8ae986fa5dad6dbc9f4eae622ab3651b7fa06",
}
BASE_FILES = {
    "config.json": (557, "git", "e1edc8f79249ceb0650b17eca0826e94def909e7"),
    "vocab.txt": (895321, "git", "0dbdec11459dd9d1f6e985bf6c58dbcf6adaeabd"),
    "bpe.codes": (1135173, "git", "b9a70c1a314ef0c6d97dffd98b34a1c60b988a6e"),
    "pytorch_model.bin": (
        542923308,
        "sha256",
        "a0b0f0912c710147fbaac015b0a4011216a0061a56c03b840b639e40d3bb49cc",
    ),
}


def validate_base_dir(path):
    """Accept browser downloads only when they match the pinned official revision."""
    for name, (size, kind, expected) in BASE_FILES.items():
        file = path / name
        if not file.is_file() or file.stat().st_size != size:
            raise ValueError(f"Missing or incomplete official model file: {name}")
        hasher = hashlib.sha256() if kind == "sha256" else hashlib.sha1()
        if kind == "git":
            hasher.update(f"blob {size}\0".encode())
        with file.open("rb") as stream:
            while block := stream.read(1024 * 1024):
                hasher.update(block)
        if hasher.hexdigest() != expected:
            raise ValueError(f"Official model revision checksum mismatch: {name}")


def setup_segmenter(cache):
    import urllib.request

    for name, checksum in VNCORE_FILES.items():
        file = cache / "vncorenlp" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        if not file.exists():
            url = f"https://raw.githubusercontent.com/vncorenlp/VnCoreNLP/{VNCORE_REVISION}/{name}"
            with urllib.request.urlopen(url, timeout=60) as response:
                content = response.read(30_000_000)
            if hashlib.sha256(content).hexdigest() != checksum:
                raise ValueError("Downloaded word segmenter checksum mismatch")
            file.write_bytes(content)
        if hashlib.sha256(file.read_bytes()).hexdigest() != checksum:
            raise ValueError("Word segmenter checksum mismatch")


def segment_texts(texts, cache):
    setup_segmenter(cache)
    corpus_id = hashlib.sha256(json.dumps(texts).encode()).hexdigest()
    source = cache / (corpus_id + ".raw.txt")
    destination = cache / (corpus_id + ".seg.txt")
    if not destination.exists():
        source.write_text("".join(" ".join(t.split()) + "\n" for t in texts), encoding="utf8")
        root = cache / "vncorenlp"
        helper = Path(__file__).resolve().parents[4] / "scripts/java/SegmentCorpus.java"
        subprocess.run(
            [
                "java",
                "-Xmx512m",
                "-cp",
                str((root / "VnCoreNLP-1.2.jar").resolve()),
                str(helper),
                str(source.resolve()),
                str(destination.resolve()),
            ],
            cwd=root,
            check=True,
            timeout=180,
        )
    segmented = destination.read_text(encoding="utf8").splitlines()
    if len(segmented) != len(texts) or any(not x.strip() for x in segmented):
        raise ValueError("Word segmentation changed corpus record boundaries")
    return segmented


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")


def chunks(ids, size=254):
    return [ids[i : i + size] for i in range(0, len(ids), size)] or [[]]


def encode(texts, cache, status, *, threads=4, base_dir=None):
    import numpy as np
    import torch
    from transformers import AutoModel, AutoTokenizer

    torch.set_num_threads(threads)
    cache.mkdir(parents=True, exist_ok=True)
    if base_dir:
        validate_base_dir(base_dir)
    segmented = segment_texts(texts, cache)
    tokenizer = AutoTokenizer.from_pretrained(
        str(base_dir) if base_dir else BASE_MODEL,
        revision=BASE_REVISION,
        cache_dir=cache / "hf",
        use_fast=False,
        local_files_only=bool(base_dir),
    )
    model = AutoModel.from_pretrained(
        str(base_dir) if base_dir else BASE_MODEL,
        revision=BASE_REVISION,
        cache_dir=cache / "hf",
        use_safetensors=False,
        local_files_only=bool(base_dir),
    )
    model.eval()
    vectors = []
    for i, text in enumerate(texts):
        key = hashlib.sha256((BASE_REVISION + FEATURE_POLICY + text).encode()).hexdigest()
        file = cache / (key + ".npy")
        if file.exists():
            vectors.append(np.load(file, allow_pickle=False))
            continue
        ids = tokenizer.encode(segmented[i], add_special_tokens=False, truncation=False)
        parts = chunks(ids)
        features, weights = [], []
        with torch.inference_mode():
            for part in parts:
                batch = tokenizer.prepare_for_model(
                    part, return_tensors="pt", return_attention_mask=True
                )
                batch = {k: v.unsqueeze(0) if v.ndim == 1 else v for k, v in batch.items()}
                hidden = model(**batch).last_hidden_state
                mask = batch["attention_mask"].unsqueeze(-1)
                features.append((hidden * mask).sum(1).squeeze(0).numpy() / mask.sum().item())
                weights.append(len(part) + 2)
        vector = np.average(features, axis=0, weights=weights).astype("float32")
        np.save(file, vector, allow_pickle=False)
        vectors.append(vector)
        if (i + 1) % 50 == 0:
            write_json(status, {"state": "encoding", "done": i + 1, "total": len(texts)})
            print(f"Encoded {i + 1}/{len(texts)}", flush=True)
    return np.stack(vectors)


def predictions(probabilities, threshold):
    return probabilities >= threshold


def metrics(truth, probabilities, threshold, labels):
    from sklearn.metrics import f1_score, precision_recall_fscore_support

    pred = predictions(probabilities, threshold)
    precision, recall, f1, support = precision_recall_fscore_support(
        truth, pred, average=None, zero_division=0
    )
    return {
        "micro_f1": float(f1_score(truth, pred, average="micro", zero_division=0)),
        "macro_f1_all_labels": float(f1_score(truth, pred, average="macro", zero_division=0)),
        "exact_match": float((truth == pred).all(axis=1).mean()),
        "abstention_rate": float((pred.sum(axis=1) == 0).mean()),
        "per_label": {
            n: {
                "precision": float(precision[i]),
                "recall": float(recall[i]),
                "f1": float(f1[i]),
                "support": int(support[i]),
            }
            for i, n in enumerate(labels)
        },
    }


def train(dataset, output, cache, *, previous=None, epochs=150, base_dir=None):
    import copy
    import importlib.metadata

    import numpy as np
    import torch
    from safetensors.torch import load_file, save_file

    if output.exists():
        raise ValueError("Checkpoint output exists; use a new immutable version")
    output.mkdir(parents=True)
    torch.manual_seed(363)
    np.random.seed(363)
    manifest = json.loads((dataset / "manifest.json").read_text(encoding="utf8"))
    rows = [
        json.loads(x) for x in (dataset / "dataset.jsonl").read_text(encoding="utf8").splitlines()
    ]
    labels = manifest["labels"]
    config = {
        "base_model": BASE_MODEL,
        "base_revision": BASE_REVISION,
        "base_directory": str(base_dir.resolve()) if base_dir else None,
        "feature_policy": FEATURE_POLICY,
        "segmenter_revision": VNCORE_REVISION,
        "taxonomy_checksum": manifest["taxonomy_checksum"],
        "taxonomy_id": manifest["taxonomy_id"],
        "taxonomy_version": manifest["taxonomy_version"],
        "labels": labels,
        "dataset_digest": manifest["dataset_digest"],
        "training_mode": "frozen_encoder_trained_linear_multilabel_head",
        "label_quality": manifest["label_quality"],
        "dataset": str(dataset.resolve()),
        "previous_checkpoint": str(previous) if previous else None,
        "packages": {
            p: importlib.metadata.version(p)
            for p in ("torch", "transformers", "scikit-learn", "numpy")
        },
        "evaluation_keys": {
            s: sorted(r["content_key"] for r in rows if r["split"] == s) for s in ("dev", "test")
        },
        "training_keys": sorted(r["content_key"] for r in rows if r["split"] == "train"),
    }
    prior = None
    if previous:
        prior = json.loads((previous / "config.json").read_text(encoding="utf8"))
        if prior.get("training_mode") != "frozen_encoder_trained_linear_multilabel_head":
            raise ValueError(
                "Use phobert_finetune to continue a checkpoint with adapted encoder blocks"
            )
        for key in (
            "base_model",
            "base_revision",
            "feature_policy",
            "segmenter_revision",
            "taxonomy_checksum",
            "labels",
            "evaluation_keys",
        ):
            if config[key] != prior[key]:
                raise ValueError(f"Continued training incompatible with {key}")
        if not set(prior["training_keys"]).issubset(config["training_keys"]):
            raise ValueError("Replay previous training samples to limit forgetting")
    write_json(output / "status.json", {"state": "loading_encoder", "total": len(rows)})
    values = encode([r["text"] for r in rows], cache, output / "status.json", base_dir=base_dir)
    target = np.array([[float(n in r["labels"]) for n in labels] for r in rows], dtype="float32")
    indices = {
        s: np.array([i for i, r in enumerate(rows) if r["split"] == s])
        for s in ("train", "dev", "test")
    }
    if any(len(x) == 0 for x in indices.values()):
        raise ValueError("Need nonempty train/dev/test splits")
    mean, scale = values[indices["train"]].mean(0), values[indices["train"]].std(0).clip(0.01)
    if previous:
        norm = np.load(previous / "normalization.npz", allow_pickle=False)
        mean, scale = norm["mean"], norm["scale"]
    features = torch.from_numpy(((values - mean) / scale).astype("float32"))
    targets = torch.from_numpy(target)
    head = torch.nn.Linear(features.shape[1], len(labels))
    if previous:
        head.load_state_dict(load_file(str(previous / "head.safetensors")))
    positive = target[indices["train"]].sum(0)
    if (positive == 0).any():
        raise ValueError("Some classifier labels have no training examples")
    weights = torch.from_numpy(
        np.sqrt((len(indices["train"]) - positive) / positive).clip(1, 10).astype("float32")
    )
    loss_fn = torch.nn.BCEWithLogitsLoss(pos_weight=weights)
    optimizer = torch.optim.AdamW(
        head.parameters(), lr=0.001 if previous else 0.003, weight_decay=0.01
    )
    best, state, history = float("inf"), None, []
    for epoch in range(epochs):
        head.train()
        shuffled = indices["train"][np.random.permutation(len(indices["train"]))]
        for start in range(0, len(shuffled), 64):
            batch = shuffled[start : start + 64]
            optimizer.zero_grad()
            loss = loss_fn(head(features[batch]), targets[batch])
            loss.backward()
            optimizer.step()
        head.eval()
        with torch.inference_mode():
            dev_loss = float(loss_fn(head(features[indices["dev"]]), targets[indices["dev"]]))
        history.append({"epoch": epoch + 1, "dev_loss": dev_loss})
        if dev_loss < best:
            best, state = dev_loss, copy.deepcopy(head.state_dict())
        if epoch % 25 == 0:
            print(f"Epoch {epoch + 1}/{epochs}: dev loss {dev_loss:.4f}", flush=True)
    head.load_state_dict(state)
    with torch.inference_mode():
        probs = torch.sigmoid(head(features)).numpy()
    # Choose a global decision threshold on dev only. Test is evaluated once below.
    thresholds = np.linspace(0.2, 0.8, 25)
    threshold = float(
        max(
            thresholds,
            key=lambda t: metrics(target[indices["dev"]], probs[indices["dev"]], t, labels)[
                "micro_f1"
            ],
        )
    )
    config.update(
        threshold=threshold, best_dev_loss=best, epochs=epochs, feature_cache=str(cache.resolve())
    )
    save_file({k: v.contiguous() for k, v in state.items()}, str(output / "head.safetensors"))
    np.savez(output / "normalization.npz", mean=mean, scale=scale)
    config["head_sha256"] = hashlib.sha256((output / "head.safetensors").read_bytes()).hexdigest()
    write_json(output / "config.json", config)
    report = {
        "evaluation_kind": "agreement_with_AI_labels; not independent ground-truth accuracy",
        "threshold_selected_on": "dev",
        "train_count": len(indices["train"]),
        "dev_count": len(indices["dev"]),
        "test_count": len(indices["test"]),
        "dev": metrics(target[indices["dev"]], probs[indices["dev"]], threshold, labels),
        "test": metrics(target[indices["test"]], probs[indices["test"]], threshold, labels),
        "history": history,
    }
    write_json(output / "metrics.json", report)
    write_json(
        output / "status.json",
        {
            "state": "finished",
            "head_sha256": config["head_sha256"],
            "test_micro_f1": report["test"]["micro_f1"],
        },
    )
    print(
        json.dumps({"checkpoint": str(output), "test_micro_f1": report["test"]["micro_f1"]}),
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--continue-from", type=Path)
    parser.add_argument(
        "--base-dir", type=Path, help="Official model files downloaded using an authorized browser"
    )
    args = parser.parse_args()
    try:
        train(
            args.dataset,
            args.output,
            args.cache,
            previous=args.continue_from,
            base_dir=args.base_dir,
        )
    except Exception as exc:
        if args.output.is_dir() and not (args.output / "head.safetensors").exists():
            write_json(
                args.output / "status.json",
                {
                    "state": "blocked_model_access" if "gated repo" in str(exc) else "failed",
                    "error_type": type(exc).__name__,
                },
            )
        raise


if __name__ == "__main__":
    main()
