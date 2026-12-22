"""Portable full-encoder GPU training, warm-started from the local PhoBERT checkpoint."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from kol.phobert_finetune import choose_threshold, validate_continuation
from kol.phobert_train import FEATURE_POLICY, chunks, metrics, validate_base_dir


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".writing")
    temporary.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")
    temporary.replace(path)


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while block := stream.read(1024 * 1024):
            h.update(block)
    return h.hexdigest()


def verify_bundle(root):
    manifest = json.loads((root / "bundle-manifest.json").read_text(encoding="utf8"))
    for name, expected in manifest["files"].items():
        target = (root / name).resolve()
        if not target.is_relative_to(root.resolve()) or sha256(target) != expected:
            raise ValueError("Training bundle checksum/path mismatch")
    return manifest


def atomic_copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.name + ".uploading")
    shutil.copyfile(source, temp)
    if sha256(source) != sha256(temp):
        raise ValueError("Persistent checkpoint copy checksum mismatch")
    temp.replace(target)


def pack_articles(tokenizer, texts, device):
    import torch

    sequences, owners = [], []
    for owner, text in enumerate(texts):
        for part in chunks(tokenizer.encode(text, add_special_tokens=False, truncation=False)):
            sequences.append(tokenizer.prepare_for_model(part, return_attention_mask=True))
            owners.append(owner)
    batch = tokenizer.pad(sequences, padding=True, return_tensors="pt")
    return {k: v.to(device) for k, v in batch.items()}, torch.tensor(owners, device=device)


def pool_articles(hidden, attention_mask, owners, count):
    import torch

    mask = attention_mask.unsqueeze(-1).float()
    sums = torch.zeros((count, hidden.shape[-1]), device=hidden.device)
    lengths = torch.zeros((count, 1), device=hidden.device)
    sums.index_add_(0, owners, (hidden.float() * mask).sum(1))
    lengths.index_add_(0, owners, mask.sum(1))
    return sums / lengths.clamp_min(1)


def fp16_boundary(_module, _inputs, output):
    # Reproduce V2's cached-prefix forward precision, with a straight-through gradient.
    value = output[0]
    rounded = value.to(dtype=__import__("torch").float16).to(value.dtype)
    return (value + (rounded - value).detach(),) + output[1:]


def train(root, output, persist, *, epochs=8, batch_size=2):
    import numpy as np
    import torch
    from safetensors.torch import load_file, save_file
    from transformers import AutoModel, AutoTokenizer

    if not torch.cuda.is_available():
        raise RuntimeError("Colab GPU is required: Runtime > Change runtime type > GPU")
    if not 1 <= epochs <= 20 or not 1 <= batch_size <= 4:
        raise ValueError("Use 1-20 epochs and article batch size 1-4")
    bundle = verify_bundle(root)
    experiment_path = root / "experiment.json"
    hierarchical = (
        experiment_path.exists()
        and json.loads(experiment_path.read_text()).get("method") == "phobert-hierarchical-v1"
    )
    dev_only = hierarchical
    broad_frozen = hierarchical and json.loads(experiment_path.read_text()).get(
        "broad_frozen", False
    )
    persist.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    previous = root / "checkpoint"
    prior = json.loads((previous / "config.json").read_text(encoding="utf8"))
    manifest = json.loads((root / "dataset/manifest.json").read_text(encoding="utf8"))
    rows = [
        json.loads(x)
        for x in (root / "dataset/dataset.jsonl").read_text(encoding="utf8").splitlines()
    ]
    validate_continuation(prior, manifest, rows)
    identity = {
        "bundle": bundle["bundle_digest"],
        "epochs": epochs,
        "batch_size": batch_size,
        "policy": "gpu-full-encoder-fp16-bridge-v1",
    }
    config_path = persist / "run-config.json"
    if config_path.exists() and json.loads(config_path.read_text()) != identity:
        raise ValueError("Run configuration changed; use a new RUN_NAME")
    write_json(config_path, identity)
    if (persist / "status.json").exists():
        status = json.loads((persist / "status.json").read_text())
        if status.get("state") == "finished":
            print("This run is already finished. Use a new RUN_NAME for another experiment.")
            print((persist / "metrics.json").read_text())
            return
    validate_base_dir(root / "base-model")
    device = torch.device("cuda")
    torch.manual_seed(363)
    torch.cuda.manual_seed_all(363)
    rng = np.random.default_rng(363)
    tokenizer = AutoTokenizer.from_pretrained(
        str(root / "base-model"), use_fast=False, local_files_only=True
    )
    encoder = AutoModel.from_pretrained(
        str(root / "base-model"), use_safetensors=False, local_files_only=True
    )
    tail = torch.nn.ModuleList(list(encoder.encoder.layer[-2:]))
    tail.load_state_dict(load_file(str(previous / "encoder-tail.safetensors")))
    del tail
    encoder.encoder.layer[9].register_forward_hook(fp16_boundary)
    encoder.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    encoder.config.use_cache = False
    encoder.to(device)
    if broad_frozen:
        encoder.requires_grad_(False)
    norm = np.load(previous / "normalization.npz", allow_pickle=False)
    mean, scale = (
        torch.tensor(norm["mean"], device=device),
        torch.tensor(norm["scale"], device=device),
    )
    labels = manifest["labels"]
    head = torch.nn.Linear(len(mean), len(labels)).to(device)
    head.load_state_dict(load_file(str(previous / "head.safetensors")))
    if broad_frozen:
        head.requires_grad_(False)
    indices = {
        s: [i for i, r in enumerate(rows) if r["split"] == s] for s in ("train", "dev", "test")
    }
    targets = torch.tensor([[float(n in r["labels"]) for n in labels] for r in rows], device=device)
    positive = targets[indices["train"]].sum(0)
    if (positive == 0).any():
        raise ValueError("All output labels need training examples")
    criterion = torch.nn.BCEWithLogitsLoss(
        pos_weight=((len(indices["train"]) - positive) / positive).sqrt().clamp(1, 10)
    )
    optimizer = torch.optim.AdamW(
        [{"params": encoder.parameters(), "lr": 5e-6}, {"params": head.parameters(), "lr": 5e-5}],
        weight_decay=0.01,
    )
    scaler = torch.amp.GradScaler("cuda")

    def features_for(ids):
        batch, owners = pack_articles(tokenizer, [rows[i]["segmented_text"] for i in ids], device)
        with torch.autocast(device_type="cuda", dtype=torch.float16):
            hidden = encoder(**batch).last_hidden_state
            features = pool_articles(hidden, batch["attention_mask"], owners, len(ids))
            return (features - mean) / scale

    def logits(ids):
        return head(features_for(ids)).float()

    def evaluate(split):
        encoder.eval()
        head.eval()
        probabilities, losses = [], []
        with torch.inference_mode():
            for start in range(0, len(indices[split]), batch_size):
                ids = indices[split][start : start + batch_size]
                value = logits(ids)
                probabilities.append(torch.sigmoid(value).cpu().numpy())
                losses.append((float(criterion(value, targets[ids])), len(ids)))
        return sum(v * n for v, n in losses) / sum(n for _, n in losses), np.concatenate(
            probabilities
        )

    def save_best(epoch):
        folder = output / "best"
        folder.mkdir(exist_ok=True)
        for name, module in (("encoder", encoder), ("head", head)):
            save_file(
                {k: v.detach().cpu().contiguous() for k, v in module.state_dict().items()},
                str(folder / (name + ".safetensors")),
            )
            atomic_copy(
                folder / (name + ".safetensors"),
                persist / f"best-epoch-{epoch:02}" / (name + ".safetensors"),
            )
        best_folder = persist / f"best-epoch-{epoch:02}"
        write_json(
            best_folder / "weights.json",
            {
                name: sha256(best_folder / name)
                for name in ("encoder.safetensors", "head.safetensors")
            },
        )

    history, best_score, best_loss, best_epoch, threshold, stale, start_epoch = (
        [],
        -1,
        float("inf"),
        0,
        0.5,
        0,
        1,
    )
    pointer = persist / "resume.json"
    if pointer.exists():
        info = json.loads(pointer.read_text())
        snapshot = persist / info["file"]
        if sha256(snapshot) != info["sha256"]:
            raise ValueError("Resume snapshot checksum mismatch")
        state = torch.load(snapshot, map_location="cpu", weights_only=True)
        encoder.load_state_dict(state["encoder"])
        head.load_state_dict(state["head"])
        optimizer.load_state_dict(state["optimizer"])
        for values in optimizer.state.values():
            for key, value in values.items():
                if isinstance(value, torch.Tensor) and key != "step":
                    values[key] = value.to(device)
        scaler.load_state_dict(state["scaler"])
        rng.bit_generator.state = state["numpy_rng"]
        torch.set_rng_state(state["cpu_rng"])
        torch.cuda.set_rng_state_all(state["cuda_rng"])
        history, best_score, best_loss, best_epoch, threshold, stale = (
            state[k]
            for k in ("history", "best_score", "best_loss", "best_epoch", "threshold", "stale")
        )
        start_epoch = state["epoch"] + 1
        del state
        print(f"Resumed after completed epoch {start_epoch - 1}", flush=True)
    else:
        initial_loss, initial_probs = evaluate("dev")
        threshold, score = choose_threshold(
            targets[indices["dev"]].cpu().numpy(), initial_probs, labels
        )
        best_score, best_loss = score["micro_f1"], initial_loss
        history.append({"epoch": 0, "dev_loss": initial_loss, "dev_micro_f1": best_score})
        save_best(0)

    for epoch in range(start_epoch, (0 if broad_frozen else epochs) + 1):
        if stale >= 3:
            break
        encoder.train()
        head.train()
        order = rng.permutation(indices["train"]).tolist()
        optimizer.zero_grad(set_to_none=True)
        loss_total = 0
        for window in range(0, len(order), 16):
            window_ids = order[window : window + 16]
            for offset in range(0, len(window_ids), batch_size):
                ids = window_ids[offset : offset + batch_size]
                value = logits(ids)
                loss = criterion(value, targets[ids])
                loss_total += float(loss.detach()) * len(ids)
                scaler.scale(loss * len(ids) / len(window_ids)).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(list(encoder.parameters()) + list(head.parameters()), 1)
            scaler.step(optimizer)
            scaler.update()
            optimizer.zero_grad(set_to_none=True)
            if window % 160 == 0:
                print(
                    f"Epoch {epoch}/{epochs}: {min(window + 16, len(order))}/{len(order)} train",
                    flush=True,
                )
        dev_loss, probabilities = evaluate("dev")
        candidate_threshold, candidate = choose_threshold(
            targets[indices["dev"]].cpu().numpy(), probabilities, labels
        )
        improved = (candidate["micro_f1"], -dev_loss) > (best_score, -best_loss)
        if improved:
            best_score, best_loss, best_epoch, threshold, stale = (
                candidate["micro_f1"],
                dev_loss,
                epoch,
                candidate_threshold,
                0,
            )
            save_best(epoch)
        else:
            stale += 1
        history.append(
            {
                "epoch": epoch,
                "train_loss": loss_total / len(order),
                "dev_loss": dev_loss,
                "dev_micro_f1": candidate["micro_f1"],
                "accepted": improved,
            }
        )
        write_json(persist / "history.json", history)
        state = {
            "epoch": epoch,
            "encoder": encoder.state_dict(),
            "head": head.state_dict(),
            "optimizer": optimizer.state_dict(),
            "scaler": scaler.state_dict(),
            "numpy_rng": rng.bit_generator.state,
            "cpu_rng": torch.get_rng_state(),
            "cuda_rng": torch.cuda.get_rng_state_all(),
            "history": history,
            "best_score": best_score,
            "best_loss": best_loss,
            "best_epoch": best_epoch,
            "threshold": threshold,
            "stale": stale,
        }
        local = output / "resume.pt"
        torch.save(state, local)
        slot = f"resume-{epoch % 2}.pt"
        atomic_copy(local, persist / slot)
        write_json(pointer, {"file": slot, "sha256": sha256(persist / slot), "epoch": epoch})
        write_json(
            persist / "status.json",
            {"state": "training", "epoch": epoch, "best_dev_micro_f1": best_score},
        )
        print(
            f"Epoch {epoch}: dev F1={candidate['micro_f1']:.4f}; best={best_score:.4f}; saved to Drive",
            flush=True,
        )

    best_dir = persist / f"best-epoch-{best_epoch:02}"
    for name, checksum in json.loads((best_dir / "weights.json").read_text()).items():
        if sha256(best_dir / name) != checksum:
            raise ValueError("Best checkpoint checksum mismatch")
    encoder.load_state_dict(load_file(str(best_dir / "encoder.safetensors")))
    head.load_state_dict(load_file(str(best_dir / "head.safetensors")))
    _, dev_probs = evaluate("dev")
    test_probs = None if dev_only else evaluate("test")[1]
    report = {
        "evaluation_kind": "agreement_with_AI_labels; not independent ground truth",
        "best_epoch": best_epoch,
        "epochs_completed": len(history) - 1,
        "epochs": len(history) - 1,
        "epochs_requested": epochs,
        "trainable_encoder_blocks": [] if broad_frozen else list(range(12)),
        "embedding_trainable": not broad_frozen,
        "broad_encoder_frozen": broad_frozen,
        "feature_policy": FEATURE_POLICY + ";gpu-full-fp16-bridge-v1",
        "prefix_boundary_precision": "float16_round_trip_after_block_9_straight_through",
        "dev": metrics(targets[indices["dev"]].cpu().numpy(), dev_probs, threshold, labels),
        "test": None
        if dev_only
        else metrics(targets[indices["test"]].cpu().numpy(), test_probs, threshold, labels),
        "history": history,
    }
    if hierarchical:
        from kol.phobert_hierarchy import train_children

        write_json(
            persist / "status.json",
            {"state": "training_children", "epoch": best_epoch, "best_dev_micro_f1": best_score},
        )
        encoder.eval()
        head.eval()
        selected_ids = indices["train"] + indices["dev"]
        pooled = []
        with torch.inference_mode():
            for start in range(0, len(selected_ids), batch_size):
                pooled.append(features_for(selected_ids[start : start + batch_size]).detach())
                if start % 100 == 0:
                    print(f"PhoBERT child features: {start}/{len(selected_ids)}", flush=True)
        pooled = torch.cat(pooled)
        report["hierarchy"] = train_children(
            root / "dataset/hierarchy",
            [rows[i] for i in selected_ids],
            pooled,
            dev_probs,
            labels,
            threshold,
            best_dir,
        )
        if report["hierarchy"]["taxonomy_checksum"] != manifest["taxonomy_checksum"]:
            raise ValueError("Hierarchy taxonomy differs from broad dataset")
        report["training_mode"] = "phobert-hierarchical-v1"
    config = {
        **prior,
        "training_mode": identity["policy"],
        "threshold": threshold,
        "base_directory": "base-model",
        "dataset_digest": manifest["dataset_digest"],
        "training_keys": sorted(rows[i]["content_key"] for i in indices["train"]),
        "evaluation_keys": {
            split: sorted(rows[i]["content_key"] for i in indices[split])
            for split in ("dev", "test")
        },
        "best_epoch": best_epoch,
        "epochs_completed": len(history) - 1,
        "encoder_sha256": sha256(best_dir / "encoder.safetensors"),
        "head_sha256": sha256(best_dir / "head.safetensors"),
        "run_identity": identity,
    }
    if hierarchical:
        config["hierarchy"] = {
            "config_sha256": sha256(best_dir / "hierarchy-config.json"),
            "head_sha256": sha256(best_dir / "child-head.safetensors"),
            "training_mode": "phobert-hierarchical-v1",
        }
    for key in (
        "epochs",
        "epochs_requested",
        "trainable_encoder_blocks",
        "embedding_trainable",
        "feature_policy",
        "prefix_boundary_precision",
        "broad_encoder_frozen",
    ):
        config[key] = report[key]
    for key in (
        "encoder_tail_sha256",
        "feature_cache",
        "prefix_cache",
        "encoder_changes",
        "prefix_cache_precision",
    ):
        config.pop(key, None)
    np.savez(output / "normalization.npz", mean=mean.cpu().numpy(), scale=scale.cpu().numpy())
    atomic_copy(output / "normalization.npz", best_dir / "normalization.npz")
    for name in ("vocab.txt", "bpe.codes"):
        atomic_copy(root / "base-model" / name, best_dir / name)
    atomic_copy(root / "base-model/config.json", best_dir / "encoder-config.json")
    write_json(best_dir / "config.json", config)
    write_json(persist / "metrics.json", report)
    write_json(
        persist / "status.json",
        {
            "state": "finished",
            "best_checkpoint_dir": str(best_dir),
            "best_epoch": best_epoch,
            "test_micro_f1": None if dev_only else report["test"]["micro_f1"],
        },
    )
    print(json.dumps(report, ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "output", "persist"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=8)
    args = parser.parse_args()
    train(args.bundle, args.output, args.persist, epochs=args.epochs)


if __name__ == "__main__":
    main()
