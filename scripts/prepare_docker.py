"""Prepare repo-local Docker mounts without printing credentials or changing source data."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def set_env_defaults(values):
    path = ROOT / ".env"
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    for key, value in values.items():
        index = next((i for i, line in enumerate(lines) if line.startswith(key + "=")), None)
        entry = f"{key}={value}"
        if index is None:
            lines.append(entry)
        else:
            lines[index] = entry
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def prepare(drive_config=None, reuse_local_models=False, crawler_root=None):
    for target, example in (
        (".env", ".env.example"),
        (".env.stt", ".env.stt.example"),
        (".env.comments", ".env.comments.example"),
    ):
        if not (ROOT / target).exists():
            shutil.copyfile(ROOT / example, ROOT / target)
    for name in ("data/raw", "data/extractions", "data/taxonomy-runtime", ".local/drive-auth"):
        (ROOT / name).mkdir(parents=True, exist_ok=True)
    # Only allow the repository raw root to be translated to the shared container mount.
    mapping = {(ROOT / "data/raw").as_uri(): "file:///app/data/raw"}
    mapping_path = ROOT / ".local/media-paths.json"
    mapping_path.write_text(json.dumps(mapping, indent=2) + "\n", encoding="utf-8")
    values = {"MEDIA_PATH_MAP_SOURCE": "./.local/media-paths.json"}
    for directory in (".local/crawler-runtime", ".local/collector-auth"):
        (ROOT / directory).mkdir(parents=True, exist_ok=True)
    if crawler_root:
        package = Path(crawler_root).resolve() / "se363_crawler"
        if not (package / "__main__.py").is_file():
            raise ValueError("Crawler source package is missing")
        files = {}
        for source in sorted(package.rglob("*.py")):
            if not source.resolve().is_relative_to(package):
                raise ValueError("Crawler source escapes package root")
            files[source.relative_to(package).as_posix()] = hashlib.sha256(
                source.read_bytes()
            ).hexdigest()
        fingerprint = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
        destination = ROOT / ".local/crawler-snapshots" / fingerprint
        for relative in files:
            target = destination / "se363_crawler" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(package / relative, target)
        (destination / "manifest.json").write_text(
            json.dumps({"sha256": fingerprint, "files": files}, indent=2), encoding="utf-8"
        )
        values["CRAWLER_RUNTIME_DIR"] = "./" + destination.relative_to(ROOT).as_posix()
    if reuse_local_models:
        if not (ROOT / ".local/ollama-models/manifests").is_dir():
            raise ValueError("Local Ollama models are missing")
        values["OLLAMA_MODELS_DIR"] = "./.local/ollama-models"
    if drive_config:
        source = Path(drive_config).resolve()
        config = json.loads(source.read_text(encoding="utf-8"))
        token = Path(config["token_path"])
        if not token.is_absolute():
            token = source.parent.parent / token
        destination = ROOT / ".local/drive-auth"
        token_target = destination / "token.json"
        if token.resolve() != token_target.resolve():
            shutil.copyfile(token, token_target)
        # Only the fields consumed by DriveReader are needed inside the container.
        target = {
            "root_folder_id": config["root_folder_id"],
            "token_path": "/data/drive-auth/token.json",
        }
        (destination / "google-drive.json").write_text(
            json.dumps(target, indent=2) + "\n", encoding="utf-8"
        )
    set_env_defaults(values)
    print("Docker mounts prepared. Existing data, model bytes and source credentials preserved.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drive-config", type=Path)
    parser.add_argument("--reuse-local-models", action="store_true")
    parser.add_argument("--crawler-root", type=Path)
    args = parser.parse_args()
    prepare(args.drive_config, args.reuse_local_models, args.crawler_root)


if __name__ == "__main__":
    main()
