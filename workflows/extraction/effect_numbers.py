"""Shared access to the engine's existing effect-number checks."""

from functools import lru_cache
from pathlib import Path
import runpy
from types import SimpleNamespace


@lru_cache(maxsize=1)
def number_checks():
    """Load the standalone validator without creating files in the engine tree."""
    path = (Path(__file__).resolve().parents[2] / "engine/src/nbs_ruralscan"
            / "schema_tools/check_numbers.py")
    # Register previews require a clean checkout; run_path avoids __pycache__.
    return SimpleNamespace(**runpy.run_path(str(path)))
