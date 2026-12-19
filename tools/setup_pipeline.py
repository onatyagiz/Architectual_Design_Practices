"""Make the pipeline runnable and print the program that runs it.

Creates `.venv` in the repository when it is missing, installs the pipeline
with its readers and tests into it when anything is missing, and prints the
full path of the `survey2scene` program on the last line. It changes nothing
when everything is already there, so it is safe to run before every job.

    python3 tools/setup_pipeline.py
"""

from __future__ import annotations

import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV = ROOT / ".venv"
WINDOWS = sys.platform == "win32"
BIN = VENV / ("Scripts" if WINDOWS else "bin")
PYTHON = BIN / ("python.exe" if WINDOWS else "python")
PROGRAM = BIN / ("survey2scene.exe" if WINDOWS else "survey2scene")
# one module from the pipeline, from each of its dependencies and from each extra
NEEDED = "survey2scene, ezdxf, numpy, scipy, shapely, yaml, jsonschema, pdfplumber, pypdfium2, openpyxl, PIL, trimesh, pytest"


def ready() -> bool:
    if not PYTHON.exists() or not PROGRAM.exists():
        return False
    return subprocess.run([str(PYTHON), "-c", f"import {NEEDED}"], capture_output=True).returncode == 0


def main() -> int:
    if sys.version_info < (3, 11) and not PYTHON.exists():
        print(f"Python 3.11 or later is needed to create .venv; this is {sys.version.split()[0]}.")
        return 1
    if not PYTHON.exists():
        print(f"Creating {VENV}")
        venv.create(VENV, with_pip=True)
    if not ready():
        print("Installing the pipeline into .venv")
        done = subprocess.run([str(PYTHON), "-m", "pip", "install", "--quiet", "--editable",
                               f"{ROOT / 'pipeline'}[read,test]"])
        if done.returncode or not ready():
            print("The pipeline could not be installed; the lines above say why.")
            return 1
    print(PROGRAM)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
