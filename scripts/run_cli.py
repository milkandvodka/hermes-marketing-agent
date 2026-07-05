"""Run the project CLI with the configured project Python interpreter."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    configured_path = Path(os.getenv("CWT_CONFIG_PATH", "config/project.json"))
    if not configured_path.is_absolute():
        configured_path = root / configured_path
    project = json.loads(configured_path.read_text(encoding="utf-8"))
    executable_value = project["paths"]["python_executables"].get(os.name)
    if not executable_value:
        raise RuntimeError(f"No Python executable is configured for os.name={os.name!r}")
    executable = Path(executable_value)
    if not executable.is_absolute():
        executable = root / executable
    if not executable.is_file():
        raise RuntimeError(f"Configured project Python executable was not found: {executable}")
    command = [str(executable), "-m", "cwt_marketing.cli", *sys.argv[1:]]
    return subprocess.run(command, cwd=root, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
