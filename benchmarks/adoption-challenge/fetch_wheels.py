"""Fetch the exact observed distribution versions for the current platform."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
lock = json.loads((ROOT / "requirements-lock.json").read_text())
for method, packages in lock.items():
    destination = ROOT / "wheelhouse" / method
    destination.mkdir(parents=True, exist_ok=True)
    if packages:
        subprocess.run([sys.executable, "-m", "pip", "download",
                        "--disable-pip-version-check", "--only-binary=:all:",
                        "--no-deps", "--dest", str(destination), *packages], check=True)
