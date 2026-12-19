"""Memory-bounded CPU fine-tuning of PhoBERT's final two blocks and topic head."""

import argparse
import gc
import hashlib
import json
from pathlib import Path

from kol.phobert_train import (
    BASE_REVISION,
    FEATURE_POLICY,
    chunks,
    metrics,
    segment_texts,
    validate_base_dir,
    write_json,
)

POLICY = "phobert-final-two-blocks-v1"


def validate_continuation(prior, manifest, rows):
    if prior.get("feature_policy") not in (FEATURE_POLICY, FEATURE_POLICY + ";" + POLICY):
        raise ValueError("Preprocessing policy mismatch")
    for key in ("labels", "taxonomy_checksum", "taxonomy_id", "taxonomy_version"):
        if prior[key] != manifest[key]:
            raise ValueError(f"Fine-tuning incompatible with {key}")
    if prior["base_revision"] != BASE_REVISION:
        raise ValueError("Base encoder revision mismatch")
    for split in ("dev", "test"):
        if (
            sorted(r["content_key"] for r in rows if r["split"] == split)
            != prior["evaluation_keys"][split]
        ):
            raise ValueError("Evaluation examples must remain locked")
    if not set(prior["training_keys"]).issubset(
        r["content_key"] for r in rows if r["split"] == "train"
    ):
        raise ValueError("Replay previous training samples")


def prepare_prefixes(rows, base, cache, status):
    import numpy as np
    import torch
    from transformers import AutoModel, AutoTokenizer

    validate_base_dir(base)
    tokenizer = AutoTokenizer.from_pretrained(str(base), use_fast=False, local_files_only=True)
    model = AutoModel.from_pretrained(str(base), use_safetensors=False, local_files_only=True)
    model.eval()
    tail = torch.nn.ModuleList(list(model.encoder.layer[-2:]))
    model.encoder.layer = torch.nn.ModuleList(list(model.encoder.layer[:-2]))
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    segmented = segment_texts([r["text"] for r in rows], cache)
    prefix_dir = cache / "prefix-ten-blocks-fp16-v1"
    prefix_dir.mkdir(exist_ok=True)
    files = []
    with torch.inference_mode():
        for i, (row, text) in enumerate(zip(rows, segmented)):
            key = hashlib.sha256(
                (BASE_REVISION + FEATURE_POLICY + POLICY + row["text"]).encode()
            ).hexdigest()
            file = prefix_dir / (key + ".npz")
            if not file.exists():
                arrays = {}
                for j, part in enumerate(
                    chunks(tokenizer.encode(text, add_special_tokens=False, truncation=False))
                ):
                    inputs = tokenizer.prepare_for_model(
                        part, return_tensors="pt", return_attention_mask=True
                    )
                    inputs = {k: v.unsqueeze(0) if v.ndim == 1 else v for k, v in inputs.items()}
                    arrays[f"part_{j}"] = (
                        model(**inputs).last_hidden_state.squeeze(0).numpy().astype("float16")
                    )
                temporary = file.with_suffix(".tmp")
                with temporary.open("wb") as stream:
                    np.savez_compressed(stream, **arrays)
                temporary.replace(file)
            files.append(file)
            if (i + 1) % 100 == 0:
                write_json(
                    status, {"state": "preparing_frozen_prefix", "done": i + 1, "total": len(rows)}
                )
                print(f"Frozen prefix {i + 1}/{len(rows)}", flush=True)
    del model, tokenizer
    gc.collect()
    return tail, files


def logits_for(file, tail, head, mean, scale):
    import numpy as np
    import torch

    pooled, count = None, 0
    with np.load(file, allow_pickle=False) as arrays:
        for name in sorted(arrays.files, key=lambda n: int(n.split("_")[-1])):
            hidden = torch.from_numpy(arrays[name].astype("float32")).unsqueeze(0)
            for layer in tail:
                hidden = layer(hidden, attention_mask=None)[0]
            total = hidden.sum(1).squeeze(0)
            pooled = total if pooled is None else pooled + total
            count += hidden.shape[1]
    return head((pooled / count - mean) / scale)


def choose_threshold(truth, probabilities, labels):
    import numpy as np

    choices = [
        (float(t), metrics(truth, probabilities, t, labels)) for t in np.linspace(0.2, 0.9, 29)
    ]
    return max(choices, key=lambda pair: pair[1]["micro_f1"])


def train(dataset, previous, base, cache, output, *, epochs=8, patience=3):
    import numpy as np
    import torch
    from safetensors.torch import load_file, save_file

    if output.exists() or not 1 <= epochs <= 20:
        raise ValueError("Use a new checkpoint output and 1-20 epochs")
    prior = json.loads((previous / "config.json").read_text(encoding="utf8"))
    manifest = json.loads((dataset / "manifest.json").read_text(encoding="utf8"))
    rows = [
        json.loads(x) for x in (dataset / "dataset.jsonl").read_text(encoding="utf8").splitlines()
    ]
    validate_continuation(prior, manifest, rows)
    if (
        hashlib.sha256((previous / "head.safetensors").read_bytes()).hexdigest()
        != prior["head_sha256"]
    ):
        raise ValueError("Previous head checksum mismatch")
    output.mkdir(parents=True)
    torch.set_num_threads(4)
    torch.manual_seed(363)
    rng = np.random.default_rng(363)
    write_json(output / "status.json", {"state": "loading_encoder"})
    tail, files = prepare_prefixes(rows, base, cache, output / "status.json")
    if (previous / "encoder-tail.safetensors").exists():
        expected = prior["encoder_tail_sha256"]
        if (
            hashlib.sha256((previous / "encoder-tail.safetensors").read_bytes()).hexdigest()
            != expected
        ):
            raise ValueError("Previous encoder tail checksum mismatch")
        tail.load_state_dict(load_file(str(previous / "encoder-tail.safetensors")))
    for parameter in tail.parameters():
        parameter.requires_grad_(True)
    norm = np.load(previous / "normalization.npz", allow_pickle=False)
    mean, scale = torch.from_numpy(norm["mean"]), torch.from_numpy(norm["scale"])
    labels = manifest["labels"]
    head = torch.nn.Linear(len(mean), len(labels))
    head.load_state_dict(load_file(str(previous / "head.safetensors")))
    targets = torch.tensor([[float(n in r["labels"]) for n in labels] for r in rows])
    indices = {
        s: [i for i, r in enumerate(rows) if r["split"] == s] for s in ("train", "dev", "test")
    }
    positive = targets[indices["train"]].sum(0)
    if (positive == 0).any():
        raise ValueError("All classifier labels require training examples")
    loss_fn = torch.nn.BCEWithLogitsLoss(
        pos_weight=((len(indices["train"]) - positive) / positive).sqrt().clamp(1, 10)
    )
    optimizer = torch.optim.AdamW(
        [{"params": tail.parameters(), "lr": 1e-5}, {"params": head.parameters(), "lr": 1e-4}],
        weight_decay=0.01,
    )

    def evaluate(split):
        tail.eval()
        head.eval()
        with torch.inference_mode():
            logits = torch.stack(
                [logits_for(files[i], tail, head, mean, scale) for i in indices[split]]
            )
            loss = float(loss_fn(logits, targets[indices[split]]))
            probabilities = torch.sigmoid(logits).numpy()
        return loss, probabilities

    def save_best():
        for name, module in (("encoder-tail", tail), ("head", head)):
            temp = output / (name + ".tmp")
            save_file(
                {k: v.detach().contiguous() for k, v in module.state_dict().items()}, str(temp)
            )
            temp.replace(output / (name + ".safetensors"))

    initial_loss, initial_probs = evaluate("dev")
    threshold, initial_metrics = choose_threshold(
        targets[indices["dev"]].numpy(), initial_probs, labels
    )
    best_score, best_loss, best_epoch = initial_metrics["micro_f1"], initial_loss, 0
    save_best()
    history = [{"epoch": 0, "dev_loss": initial_loss, "dev_micro_f1": best_score}]
    stale = 0
    for epoch in range(1, epochs + 1):
        tail.train()
        head.train()
        optimizer.zero_grad()
        shuffled = rng.permutation(indices["train"])
        train_loss = 0
        for position, i in enumerate(shuffled, 1):
            logits = logits_for(files[i], tail, head, mean, scale)
            loss = loss_fn(logits, targets[i])
            train_loss += float(loss.detach())
            # Accumulate exactly the number of examples in this optimizer window.
            window_size = min(8, len(shuffled) - ((position - 1) // 8) * 8)
            (loss / window_size).backward()
            if position % 8 == 0 or position == len(shuffled):
                torch.nn.utils.clip_grad_norm_(list(tail.parameters()) + list(head.parameters()), 1)
                optimizer.step()
                optimizer.zero_grad()
            if position % 100 == 0:
                write_json(
                    output / "status.json",
                    {
                        "state": "fine_tuning",
                        "epoch": epoch,
                        "max_epochs": epochs,
                        "done": position,
                        "total": len(shuffled),
                        "best_dev_micro_f1": best_score,
                    },
                )
        dev_loss, probs = evaluate("dev")
        candidate_threshold, candidate_metrics = choose_threshold(
            targets[indices["dev"]].numpy(), probs, labels
        )
        score = candidate_metrics["micro_f1"]
        improved = (score, -dev_loss) > (best_score, -best_loss)
        if improved:
            best_score, best_loss, best_epoch, threshold = (
                score,
                dev_loss,
                epoch,
                candidate_threshold,
            )
            save_best()
            stale = 0
        else:
            stale += 1
        history.append(
            {
                "epoch": epoch,
                "train_loss": train_loss / len(shuffled),
                "dev_loss": dev_loss,
                "dev_micro_f1": score,
                "accepted": improved,
            }
        )
        write_json(output / "history.json", history)
        print(
            f"Epoch {epoch}/{epochs}: dev micro-F1={score:.4f}, best={best_score:.4f}", flush=True
        )
        if stale >= patience:
            break
    tail.load_state_dict(load_file(str(output / "encoder-tail.safetensors")))
    head.load_state_dict(load_file(str(output / "head.safetensors")))
    _, dev_probs = evaluate("dev")
    _, test_probs = evaluate("test")
    config = {
        **prior,
        "training_mode": POLICY,
        "feature_policy": FEATURE_POLICY + ";" + POLICY,
        "previous_checkpoint": str(previous.resolve()),
        "base_directory": str(base.resolve()),
        "dataset": str(dataset.resolve()),
        "dataset_digest": manifest["dataset_digest"],
        "training_keys": sorted(r["content_key"] for r in rows if r["split"] == "train"),
        "threshold": threshold,
        "best_epoch": best_epoch,
        "epochs_completed": len(history) - 1,
        "epochs": len(history) - 1,
        "epochs_requested": epochs,
        "best_dev_loss": best_loss,
        "initial_dev_micro_f1": initial_metrics["micro_f1"],
        "prefix_cache": str((cache / "prefix-ten-blocks-fp16-v1").resolve()),
        "trainable_encoder_blocks": [10, 11],
        "prefix_cache_precision": "float16",
        "head_sha256": hashlib.sha256((output / "head.safetensors").read_bytes()).hexdigest(),
        "encoder_tail_sha256": hashlib.sha256(
            (output / "encoder-tail.safetensors").read_bytes()
        ).hexdigest(),
    }
    np.savez(output / "normalization.npz", mean=mean.numpy(), scale=scale.numpy())
    write_json(output / "config.json", config)
    report = {
        "evaluation_kind": "agreement_with_AI_labels; not independent ground-truth accuracy",
        "threshold_selected_on": "dev",
        "best_epoch": best_epoch,
        "history": history,
        "train_count": len(indices["train"]),
        "dev_count": len(indices["dev"]),
        "test_count": len(indices["test"]),
        "dev": metrics(targets[indices["dev"]].numpy(), dev_probs, threshold, labels),
        "test": metrics(targets[indices["test"]].numpy(), test_probs, threshold, labels),
    }
    write_json(output / "metrics.json", report)
    write_json(
        output / "status.json",
        {
            "state": "finished",
            "best_epoch": best_epoch,
            "epochs_completed": len(history) - 1,
            "dev_micro_f1": report["dev"]["micro_f1"],
            "test_micro_f1": report["test"]["micro_f1"],
        },
    )
    print(
        json.dumps(
            {
                "checkpoint": str(output),
                "dev_micro_f1": best_score,
                "test_micro_f1": report["test"]["micro_f1"],
            }
        ),
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dataset", "previous", "base-dir", "cache", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=8)
    args = parser.parse_args()
    try:
        train(
            args.dataset, args.previous, args.base_dir, args.cache, args.output, epochs=args.epochs
        )
    except Exception as exc:
        if args.output.is_dir():
            write_json(
                args.output / "status.json", {"state": "failed", "error_type": type(exc).__name__}
            )
        raise


if __name__ == "__main__":
    main()
