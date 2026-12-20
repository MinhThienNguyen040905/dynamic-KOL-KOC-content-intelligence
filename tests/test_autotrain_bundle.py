import importlib.util
import json
from pathlib import Path

import pytest


@pytest.mark.parametrize("refit", [False, True])
def test_bundle_builder_supports_new_dataset_without_overwriting_notebook(
    tmp_path, monkeypatch, refit
):
    from kol import phobert_train

    script = Path(__file__).resolve().parents[1] / "scripts/build-colab-bundle.py"
    spec = importlib.util.spec_from_file_location("builder_for_test", script)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    project = tmp_path / "project"
    training = tmp_path / "training"
    dataset = tmp_path / "new-dataset"
    dataset.mkdir()
    (dataset / "dataset.jsonl").write_text(
        "\n".join(json.dumps({"text": f"sample {i}"}) for i in range(3))
    )
    (dataset / "manifest.json").write_text(
        json.dumps({"dataset_digest": "synthetic", "labels": ["a"], "taxonomy_checksum": "draft"})
    )
    base = training / "base-model"
    checkpoint = training / "checkpoints/phobert-broad-v2-tail2-20261219"
    source = project / "projects/kol_content_intelligence/src/kol"
    for directory in (base, checkpoint, source, project / "notebooks"):
        directory.mkdir(parents=True)
    for name in ("config.json", "vocab.txt", "bpe.codes", "pytorch_model.bin"):
        (base / name).write_bytes(b"synthetic")
    (checkpoint / "config.json").write_text(json.dumps({"base_directory": "private-local-path"}))
    for name in ("head.safetensors", "encoder-tail.safetensors", "normalization.npz"):
        (checkpoint / name).write_bytes(b"synthetic")
    for name in ("__init__.py", "phobert_train.py", "phobert_finetune.py", "phobert_colab.py"):
        (source / name).write_text("# synthetic")
    (source / "phobert_refit.py").write_text("# synthetic refit")
    notebook = project / "notebooks/phobert_colab.ipynb"
    notebook.write_text("existing notebook")
    monkeypatch.setattr(
        phobert_train, "segment_texts", lambda texts, cache: ["segmented"] * len(texts)
    )
    archive = tmp_path / "new-bundle/training.zip"
    report = builder.build(
        project,
        training,
        dataset=dataset,
        archive=archive,
        write_notebook=False,
        experiment={"method": "frozen-v2-regularized-oof-head-v1"} if refit else None,
    )
    assert report["rows"] == 3 and report["notebook"] is None
    assert notebook.read_text() == "existing notebook"
    import zipfile

    with zipfile.ZipFile(archive) as z:
        config = json.loads(z.read("checkpoint/config.json"))
        assert "base_directory" not in config
        assert len(z.read("dataset/dataset.jsonl").splitlines()) == 3
        assert ("experiment.json" in z.namelist()) == refit
        assert ("source/kol/phobert_refit.py" in z.namelist()) == refit
    if refit:
        from kol.colab_training import digest, inspect_bundle

        assert inspect_bundle(archive, digest(archive))["bundle_digest"] == report["bundle_digest"]
