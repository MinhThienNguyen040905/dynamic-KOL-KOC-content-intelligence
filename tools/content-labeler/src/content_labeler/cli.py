import argparse
import json
from pathlib import Path

from content_labeler import __version__
from content_labeler.collectors import COLLECTORS
from content_labeler.config import Settings, load_sources
from content_labeler.providers import get_provider
from content_labeler.workflow import collect, demo, prepare_run, read_requests


def main():
    parser = argparse.ArgumentParser(
        description="Collect content and prepare assisted labeling runs"
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="Inspect setup without sending requests or showing keys")
    commands.add_parser("demo", help="Prepare six local synthetic examples; no API calls")
    collect_parser = commands.add_parser(
        "collect", help="Collect enabled sources and prepare a run"
    )
    collect_parser.add_argument("--sources", type=Path)
    prepare_parser = commands.add_parser("prepare", help="Import V2 JSONL into a new labeling run")
    prepare_parser.add_argument("--input", type=Path, required=True)
    commands.add_parser("label", help="Provider configuration status; labeling not implemented yet")
    args = parser.parse_args()
    settings = Settings.load()
    try:
        if args.command == "doctor":
            print(
                json.dumps(
                    {
                        "version": __version__,
                        "workspace": str(settings.tool_root),
                        "youtube_key_present": bool(settings.youtube_api_key),
                        "collector_status": {
                            name: "implemented" if name in COLLECTORS else "not_implemented"
                            for name in ("youtube", "tiktok", "facebook", "instagram")
                        },
                        "labeling_status": "not_implemented; no provider selected/adapter enabled",
                        "model_key_present": bool(settings.model_api_key),
                        "ui_status": "not_implemented; CLI available",
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return
        if args.command == "label":
            get_provider(settings)
            return
        if args.command == "demo":
            run, manifest = demo(settings)
        elif args.command == "prepare":
            run, manifest = prepare_run(settings, read_requests(args.input))
        else:
            source_file = args.sources or settings.tool_root / "config/sources.json"
            run, manifest = collect(settings, load_sources(source_file))
        print(json.dumps({"run_directory": str(run), **manifest}, ensure_ascii=False, indent=2))
        if manifest["status"] == "collection_failed":
            parser.exit(1)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Tool could not proceed: {exc}\n")


if __name__ == "__main__":
    main()
