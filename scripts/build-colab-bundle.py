"""Export an allowlisted, credential-free dataset/model bundle and Colab notebook."""

import argparse
import hashlib
import json
import os
import zipfile
from pathlib import Path

from kol.phobert_colab import sha256


def notebook(bundle_sha):
    cells = []

    def add(kind, text):
        cell = {"cell_type": kind, "metadata": {}, "source": text.splitlines(True)}
        if kind == "code":
            cell.update(execution_count=None, outputs=[])
        cells.append(cell)

    add(
        "markdown",
        """# Fine-tune PhoBERT trên GPU Colab
Chạy từ trên xuống. Chọn **Runtime → Change runtime type → GPU** rồi **Run all**.
1.420 mẫu, split 1137/142/141 giữ nguyên. Warm-start từ checkpoint V2 trên máy.
Train toàn encoder + head, tối đa 8 epoch, early stop theo validation. Test chỉ đánh giá sau chọn checkpoint.
Kết quả so với nhãn AI, chưa phải ground truth. Không bật model này vào hệ thống tự động.
Notebook cần bạn cho phép mount Drive. Dữ liệu/model/checkpoint chỉ nằm trong Drive của bạn.
""",
    )
    add(
        "code",
        """import torch
assert torch.cuda.is_available(), 'Hãy chọn Runtime > Change runtime type > GPU rồi kết nối lại.'
print('GPU:', torch.cuda.get_device_name(0))
print('PyTorch:', torch.__version__)
""",
    )
    add("code", "%pip -q install transformers==4.57.6 scikit-learn==1.7.2 safetensors==0.7.0\n")
    add(
        "code",
        """from google.colab import drive
drive.mount('/content/drive')
""",
    )
    add(
        "code",
        f"""from pathlib import Path
import hashlib, shutil, zipfile, json, os, sys
DRIVE_ROOT = Path('/content/drive/MyDrive/kol-phobert-colab')
BUNDLE = DRIVE_ROOT / 'kol-phobert-colab-20261219.zip'
EXPECTED_SHA256 = '{bundle_sha}'
def file_sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''): h.update(block)
    return h.hexdigest()
local_zip = Path('/content/kol-phobert-colab.zip')
shutil.copyfile(BUNDLE, local_zip)
assert file_sha(local_zip) == EXPECTED_SHA256, 'Gói training thiếu hoặc sai checksum'
PACKAGE = Path('/content/kol-phobert-package')
PACKAGE.mkdir(exist_ok=True)
with zipfile.ZipFile(local_zip) as z:
    assert sum(x.file_size for x in z.infolist()) < 1_000_000_000
    assert len(set(z.namelist())) == len(z.namelist())
    for name in z.namelist():
        assert (PACKAGE / name).resolve().is_relative_to(PACKAGE.resolve())
    z.extractall(PACKAGE)
sys.path.insert(0, str(PACKAGE / 'source'))
os.environ['PYTHONPATH'] = str(PACKAGE / 'source')
from kol.phobert_colab import verify_bundle
print('Đã kiểm tra bundle:', verify_bundle(PACKAGE)['bundle_digest'])
""",
    )
    add(
        "markdown",
        """## Train / chạy tiếp
Giữ nguyên RUN_NAME để tự resume sau epoch đã lưu khi runtime ngắt. Công việc đang dở trong epoch sẽ chạy lại.
Đổi RUN_NAME khi muốn thí nghiệm mới. Không đổi bundle/tham số trong cùng RUN_NAME.
Hai snapshot resume luân phiên và checkpoint tốt theo từng epoch được lưu Drive, có thể dùng vài GB.
Không chia sẻ notebook kèm output/dataset công khai.
""",
    )
    add(
        "code",
        """RUN_NAME = 'phobert-full-v3-20261219'
MAX_EPOCHS = 8
PERSIST = DRIVE_ROOT / 'runs' / RUN_NAME
LOCAL_OUTPUT = Path('/content/phobert-run')
import subprocess
subprocess.run([sys.executable, '-u', '-m', 'kol.phobert_colab',
                '--bundle', str(PACKAGE), '--output', str(LOCAL_OUTPUT),
                '--persist', str(PERSIST), '--epochs', str(MAX_EPOCHS)], check=True)
""",
    )
    add(
        "code",
        """print((PERSIST / 'status.json').read_text())
report = json.loads((PERSIST / 'metrics.json').read_text())
print('Dev micro-F1:', report['dev']['micro_f1'])
print('Test micro-F1:', report['test']['micro_f1'])
print('Checkpoint được lưu tại:', json.loads((PERSIST / 'status.json').read_text())['best_checkpoint_dir'])
""",
    )
    return {
        "nbformat": 4,
        "nbformat_minor": 0,
        "metadata": {
            "colab": {"name": "PhoBERT_GPU_SE363.ipynb", "provenance": []},
            "accelerator": "GPU",
            "kernelspec": {"name": "python3", "display_name": "Python 3"},
        },
        "cells": cells,
    }


def build(
    project,
    training_root,
    *,
    dataset=None,
    archive=None,
    write_notebook=True,
    experiment=None,
    hierarchy_dataset=None,
):
    from kol.phobert_train import segment_texts

    dataset = dataset or project / "data/training/phobert-broad-v1-20261219"
    checkpoint = training_root / "checkpoints/phobert-broad-v2-tail2-20261219"
    export = training_root / "colab"
    export.mkdir(exist_ok=True)
    archive = archive or export / "kol-phobert-colab-20261219.zip"
    archive.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        json.loads(x) for x in (dataset / "dataset.jsonl").read_text(encoding="utf8").splitlines()
    ]
    segmented = segment_texts([r["text"] for r in rows], training_root / "cache")
    assert len(segmented) == len(rows)
    enriched = [{**r, "segmented_text": s} for r, s in zip(rows, segmented)]
    config = json.loads((checkpoint / "config.json").read_text(encoding="utf8"))
    for key in (
        "feature_cache",
        "prefix_cache",
        "previous_checkpoint",
        "base_directory",
        "dataset",
    ):
        config.pop(key, None)
    config["export_origin"] = "local-phobert-broad-v2-tail2-20261219"
    payload = {
        "dataset/dataset.jsonl": "".join(
            json.dumps(r, ensure_ascii=False) + "\n" for r in enriched
        ).encode(),
        "dataset/manifest.json": (dataset / "manifest.json").read_bytes(),
        "checkpoint/config.json": json.dumps(config, ensure_ascii=False, indent=2).encode(),
    }
    paths = {
        "base-model/" + n: training_root / "base-model" / n
        for n in ("config.json", "vocab.txt", "bpe.codes", "pytorch_model.bin")
    }
    paths.update(
        {
            "checkpoint/" + n: checkpoint / n
            for n in ("head.safetensors", "encoder-tail.safetensors", "normalization.npz")
        }
    )
    paths.update(
        {
            "source/kol/" + n: project / "projects/kol_content_intelligence/src/kol" / n
            for n in ("__init__.py", "phobert_train.py", "phobert_finetune.py", "phobert_colab.py")
        }
    )
    if experiment:
        if experiment not in (
            {"method": "frozen-v2-regularized-oof-head-v1"},
            {"method": "phobert-hierarchical-v1", "dev_only": True},
            {"method": "phobert-hierarchical-v1", "dev_only": True, "broad_frozen": True},
        ):
            raise ValueError("Unsupported bounded training experiment")
        payload["experiment.json"] = json.dumps(experiment).encode()
        if experiment["method"] == "phobert-hierarchical-v1":
            if hierarchy_dataset is None:
                raise ValueError("Hierarchical PhoBERT requires canonical detail labels")
            detail = json.loads((hierarchy_dataset / "manifest.json").read_text(encoding="utf8"))
            broad = json.loads((dataset / "manifest.json").read_text(encoding="utf8"))
            if detail["broad_dataset_digest"] != broad["dataset_digest"]:
                raise ValueError("Hierarchical dataset does not match broad dataset")
            for name in ("dataset.jsonl", "manifest.json", "taxonomy.json"):
                paths["dataset/hierarchy/" + name] = hierarchy_dataset / name
            paths["source/kol/phobert_hierarchy.py"] = (
                project / "projects/kol_content_intelligence/src/kol/phobert_hierarchy.py"
            )
        else:
            paths["source/kol/phobert_refit.py"] = (
                project / "projects/kol_content_intelligence/src/kol/phobert_refit.py"
            )
    hashes = {n: sha256(p) for n, p in paths.items()}
    hashes.update({n: hashlib.sha256(b).hexdigest() for n, b in payload.items()})
    bundle_digest = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    payload["bundle-manifest.json"] = json.dumps(
        {"version": "colab-full-v1", "bundle_digest": bundle_digest, "files": hashes}, indent=2
    ).encode()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for name, path in paths.items():
            z.write(path, name)
        for name, content in payload.items():
            z.writestr(name, content)
    notebook_path = project / "notebooks/phobert_colab.ipynb"
    if write_notebook:
        notebook_path.parent.mkdir(exist_ok=True)
        notebook_path.write_text(
            json.dumps(notebook(sha256(archive)), ensure_ascii=False, indent=2), encoding="utf8"
        )
    report = {
        "archive": str(archive),
        "size_bytes": archive.stat().st_size,
        "sha256": sha256(archive),
        "bundle_digest": bundle_digest,
        "notebook": str(notebook_path) if write_notebook else None,
        "rows": len(rows),
    }
    (archive.parent / "export.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument(
        "--training-root", type=Path, default=Path(os.environ["LOCALAPPDATA"]) / "kol-phobert"
    )
    args = parser.parse_args()
    print(json.dumps(build(args.project, args.training_root)))
