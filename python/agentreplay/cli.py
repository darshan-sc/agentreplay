"""Launcher for the AgentReplay Go CLI bundled in the Python package."""

from __future__ import annotations

import os
import subprocess
import sys
from importlib.resources import files


def binary_path() -> os.PathLike[str]:
    name = "agentreplay.exe" if os.name == "nt" else "agentreplay"
    return files("agentreplay").joinpath("bin", name)


def main() -> None:
    binary = binary_path()
    if not binary.is_file():
        raise SystemExit(
            "AgentReplay CLI binary is missing from this installation. "
            "Install an official platform wheel instead of a source distribution."
        )

    result = subprocess.run([os.fspath(binary), *sys.argv[1:]], check=False)
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
