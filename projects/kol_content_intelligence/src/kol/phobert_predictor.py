"""Serve a local full-encoder PhoBERT checkpoint through the V2 trained adapter."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import Field

from kol.multimodal import Contract, TextBlock, digest
from kol.phobert_colab import fp16_boundary, pack_articles, pool_articles, sha256
from kol.phobert_hierarchy import decode
from kol.phobert_train import setup_segmenter
from kol.taxonomy import load_taxonomy
from kol.trained_classifier import TrainedPrediction
from kol.training_data import normalize_text


class PredictionRequest(Contract):
    schema_version: Literal["1"]
    content_key: str = Field(pattern=r"^[a-f0-9]{64}$")
    input_version: str = Field(pattern=r"^[a-f0-9]{64}$")
    taxonomy_id: str
    taxonomy_version: str
    taxonomy_checksum: str
    text_blocks: list[TextBlock]


def create_app(checkpoint: Path, segmenter_cache: Path):
    import numpy as np
    import torch
    from safetensors.torch import load_file
    from transformers import AutoConfig, AutoModel, PhobertTokenizer

    torch.set_num_threads(4)
    config = json.loads((checkpoint / "config.json").read_text(encoding="utf8"))
    hierarchy = json.loads((checkpoint / "hierarchy-config.json").read_text(encoding="utf8"))
    tree = load_taxonomy(config["taxonomy_version"])
    identity = {
        "taxonomy_id": tree.taxonomy_id,
        "taxonomy_version": tree.version,
        "taxonomy_checksum": digest(tree.document),
    }
    if any(config[key] != value for key, value in identity.items()):
        raise ValueError("PhoBERT checkpoint taxonomy mismatch")
    if hierarchy["taxonomy_checksum"] != identity["taxonomy_checksum"]:
        raise ValueError("PhoBERT hierarchy taxonomy mismatch")
    files = {
        name: sha256(checkpoint / name)
        for name in (
            "config.json",
            "encoder-config.json",
            "encoder.safetensors",
            "head.safetensors",
            "hierarchy-config.json",
            "child-head.safetensors",
            "normalization.npz",
            "bpe.codes",
            "vocab.txt",
        )
    }
    expected = {
        "encoder.safetensors": config["encoder_sha256"],
        "head.safetensors": config["head_sha256"],
        "hierarchy-config.json": config["hierarchy"]["config_sha256"],
        "child-head.safetensors": config["hierarchy"]["head_sha256"],
    }
    if any(files[name] != checksum for name, checksum in expected.items()):
        raise ValueError("PhoBERT artifact checksum mismatch")
    artifact_digest = digest(files)
    tokenizer = PhobertTokenizer(str(checkpoint / "vocab.txt"), str(checkpoint / "bpe.codes"))
    encoder = AutoModel.from_config(AutoConfig.from_pretrained(checkpoint / "encoder-config.json"))
    encoder.load_state_dict(load_file(checkpoint / "encoder.safetensors"))
    encoder.encoder.layer[9].register_forward_hook(fp16_boundary)
    encoder.eval()
    with np.load(checkpoint / "normalization.npz", allow_pickle=False) as norm:
        mean, scale = torch.tensor(norm["mean"]), torch.tensor(norm["scale"])
    labels = config["labels"]
    head = torch.nn.Linear(len(mean), len(labels)).eval()
    head.load_state_dict(load_file(checkpoint / "head.safetensors"))
    child_labels = hierarchy["labels"]
    child_head = torch.nn.Linear(hierarchy["feature_dim"], len(child_labels)).eval()
    child_head.load_state_dict(load_file(checkpoint / "child-head.safetensors"))
    child_mean = torch.tensor(hierarchy["feature_mean"])
    child_scale = torch.tensor(hierarchy["feature_scale"])
    setup_segmenter(segmenter_cache)
    segmenter = segmenter_cache / "vncorenlp"
    helper = Path(__file__).resolve().parents[4] / "scripts/java/SegmentCorpus.java"

    app = FastAPI(title="PhoBERT Topic Predictor")

    @app.get("/ready")
    def ready():
        return {"model": "phobert-topic-classifier", "model_digest": artifact_digest, **identity}

    @app.post("/predict", response_model=TrainedPrediction)
    def predict(request: PredictionRequest):
        if any(getattr(request, key) != value for key, value in identity.items()):
            raise HTTPException(409, "checkpoint_taxonomy_mismatch")
        blocks = [(block, normalize_text(block.text)) for block in request.text_blocks]
        unique = list(dict.fromkeys(text for _, text in blocks if text))
        kept = [
            text for text in unique if not any(text != other and text in other for other in unique)
        ]
        text = " ".join(kept)
        if len(text.encode("utf8")) > 131072:
            raise HTTPException(413, "prediction_text_budget_exceeded")
        paths, modalities = [], []
        status = "insufficient_information"
        if text:
            modalities = sorted(
                {
                    block.field if block.field in {"transcript", "ocr"} else "text"
                    for block, value in blocks
                    if value in kept
                }
            )
            with tempfile.TemporaryDirectory(prefix="kol-phobert-") as scratch:
                source, output = Path(scratch) / "raw.txt", Path(scratch) / "seg.txt"
                source.write_text(text + "\n", encoding="utf8")
                subprocess.run(
                    [
                        "java",
                        "-Xmx512m",
                        "-cp",
                        str(segmenter / "VnCoreNLP-1.2.jar"),
                        str(helper),
                        str(source),
                        str(output),
                    ],
                    cwd=segmenter,
                    check=True,
                    timeout=60,
                    capture_output=True,
                )
                segmented = output.read_text(encoding="utf8").strip()
            if segmented:
                batch, owners = pack_articles(tokenizer, [segmented], "cpu")
                with torch.inference_mode():
                    hidden = torch.cat(
                        [
                            encoder(
                                **{key: value[start : start + 8] for key, value in batch.items()}
                            ).last_hidden_state
                            for start in range(0, len(owners), 8)
                        ]
                    )
                    features = (
                        pool_articles(hidden, batch["attention_mask"], owners, 1) - mean
                    ) / scale
                    scores = torch.sigmoid(head(features))[0].tolist()
                    broad = [
                        label
                        for label, score in zip(labels, scores)
                        if score >= config["threshold"]
                    ]
                    child_scores = torch.sigmoid(child_head((features - child_mean) / child_scale))
                    paths = decode(
                        [broad],
                        child_scores.numpy(),
                        child_labels,
                        hierarchy["threshold"],
                        hierarchy["nodes"],
                    )[0]
                if len(paths) > 16:
                    paths = [[label] for label in broad]
                status = "classified" if paths else "needs_review"
        return TrainedPrediction(
            content_key=request.content_key,
            input_version=request.input_version,
            **identity,
            model="phobert-topic-classifier",
            model_version="phobert-hierarchical-cpu-v1",
            model_digest=artifact_digest,
            status=status,
            terminal_nodes=[path[-1] for path in paths],
            used_modalities=modalities if status != "insufficient_information" else [],
        )

    return app


def main():
    import uvicorn

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--segmenter-cache", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8003)
    args = parser.parse_args()
    uvicorn.run(
        create_app(args.checkpoint.resolve(), args.segmenter_cache.resolve()),
        host="127.0.0.1",
        port=args.port,
        access_log=False,
    )


if __name__ == "__main__":
    main()
