"""Standalone entry point for autonomous training development, separate from Airflow."""

import runpy
import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "projects/kol_content_intelligence/src")
)
runpy.run_module("kol.autotrain", run_name="__main__")
