"""Run with py -3.12 scripts/setup_nvidia.py from a private terminal."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"


def setup(root, check_key):
    if sys.version_info[:2] != (3, 12):
        raise SystemExit(
            "Use Python 3.12. On Windows run py -3.12 scripts/setup_nvidia.py"
        )
    env = os.environ.copy()
    for name in (
        "NVIDIA_API_KEY",
        "PILOT_MASTER_FILE",
        "PILOT_VAULT",
        "PYTHONPATH",
        "PYTHONHOME",
    ):
        env.pop(name, None)
    env.update(
        LLM_PROVIDER="mock",
        DRY_RUN="true",
        AUTOMATION_ENABLED="false",
        NVIDIA_API_KEY="",
    )
    folder = root / ".venv"
    python = folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

    def run(*command):
        subprocess.run(command, cwd=root, env=env, check=True)

    if not python.is_file():
        if folder.exists():
            raise SystemExit(
                "Existing .venv is incomplete or for another OS. Left unchanged."
            )
        run(sys.executable, "-m", "venv", folder)
    run(python, "-c", "import sys; sys.exit(sys.version_info[:2] != (3, 12))")
    run(python, "-m", "pip", "install", "--only-binary=:all:", "-r", "requirements.txt")
    run(python, "-m", "pip", "check")
    run(python, "-m", "app.probe")
    if check_key:
        run(python, "-m", "app.probe", "--check-key")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Install dependencies and check local settings. No provider requests."
    )
    parser.add_argument(
        "--check-key",
        action="store_true",
        help="Prompt privately for a local format check only.",
    )
    try:
        setup(BACKEND, parser.parse_args().check_key)
    except subprocess.CalledProcessError as error:
        raise SystemExit(
            "Setup stopped. Review the preceding error. Do not share credentials."
        ) from error
