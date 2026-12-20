"""Training-only environment entry point; runtime does not need sklearn."""

import runpy
import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "projects/kol_content_intelligence/src")
)
runpy.run_module("kol.lexical_training", run_name="__main__")
