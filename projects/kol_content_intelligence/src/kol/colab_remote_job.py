"""Credential-free worker uploaded to an owned Colab runtime by colab_training."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def write(path, value):
    temporary = path.with_name(path.name + ".writing")
    temporary.write_text(json.dumps(value, indent=2), encoding="utf-8")
    temporary.replace(path)


def unpack(archive, root):
    with zipfile.ZipFile(archive) as bundle:
        if sum(info.file_size for info in bundle.infolist()) > 1_100_000_000:
            raise ValueError("Bundle too large")
        for info in bundle.infolist():
            target = (root / info.filename).resolve()
            if not target.is_relative_to(root.resolve()) or info.filename.startswith("/"):
                raise ValueError("Unsafe archive path")
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("Archive symlink rejected")
        bundle.extractall(root)
    manifest = json.loads((root / "bundle-manifest.json").read_text())
    for name, expected in manifest["files"].items():
        target = (root / name).resolve()
        if not target.is_relative_to(root.resolve()) or digest(target) != expected:
            raise ValueError("Bundle checksum mismatch")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--bundle-sha", required=True)
    parser.add_argument("--epochs", type=int, required=True)
    parser.add_argument("--seconds", type=int, required=True)
    parser.add_argument("--transfer-test", action="store_true")
    args = parser.parse_args()
    root = args.root
    persist = root / "persist"
    persist.mkdir(exist_ok=True)
    state = root / "job-state.json"
    deadline = time.monotonic() + args.seconds

    def phase(name, **extra):
        write(state, {"phase": name, "pid": os.getpid(), "updated_at": time.time(), **extra})

    try:
        phase("verifying_bundle")
        if digest(root / "bundle.zip") != args.bundle_sha:
            raise ValueError("Archive checksum mismatch")
        if args.transfer_test:
            (persist / "artifact.bin").write_bytes(b"kol-colab-transfer-test-v1\n" * 1000)
            write(persist / "metrics.json", {"synthetic": True, "training_performed": False})
            write(persist / "status.json", {"state": "finished", "synthetic": True})
            phase("finished", synthetic=True)
            return
        unpack(root / "bundle.zip", root / "package")
        phase("installing_dependencies")
        with (root / "training.log").open("ab", buffering=0) as log:
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pip",
                    "install",
                    "--disable-pip-version-check",
                    "transformers==4.57.6",
                    "scikit-learn==1.7.2",
                    "safetensors==0.7.0",
                ],
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=min(900, max(1, deadline - time.monotonic())),
            )
            phase("training")
            environment = os.environ.copy()
            environment["PYTHONPATH"] = str(root / "package/source")
            environment["HF_HUB_OFFLINE"] = "1"
            environment["TOKENIZERS_PARALLELISM"] = "false"
            experiment_path = root / "package/experiment.json"
            module = "kol.phobert_colab"
            extra = ["--epochs", str(args.epochs)]
            if experiment_path.exists():
                experiment = json.loads(experiment_path.read_text())
                if experiment == {"method": "frozen-v2-regularized-oof-head-v1"}:
                    module = "kol.phobert_refit"
                    extra = []
                elif experiment not in (
                    {"method": "phobert-hierarchical-v1", "dev_only": True},
                    {"method": "phobert-hierarchical-v1", "dev_only": True, "broad_frozen": True},
                ):
                    raise ValueError("Unsupported training experiment")
            subprocess.run(
                [
                    sys.executable,
                    "-u",
                    "-m",
                    module,
                    "--bundle",
                    str(root / "package"),
                    "--output",
                    str(root / "output"),
                    "--persist",
                    str(persist),
                    *extra,
                ],
                env=environment,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=max(1, deadline - time.monotonic()),
            )
        if json.loads((persist / "status.json").read_text()).get("state") != "finished":
            raise ValueError("Trainer did not finish")
        phase("finished")
    except BaseException as exc:
        phase("failed", error_type=type(exc).__name__)
        raise


if __name__ == "__main__":
    main()
