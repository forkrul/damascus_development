"""Ensure skills/assay/scripts is importable regardless of unittest invocation style."""

import pathlib
import sys

SCRIPTS_DIR = str(pathlib.Path(__file__).resolve().parent.parent / "skills" / "assay" / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
