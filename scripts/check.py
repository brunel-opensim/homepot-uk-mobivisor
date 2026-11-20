"""Run the same repository checks locally and in GitHub Actions."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    commands = (
        ("actionlint",),
        (sys.executable, "-m", "black", "--check", "scripts", "src", "tests"),
        (sys.executable, "-m", "flake8", "scripts", "src", "tests"),
        (sys.executable, "-m", "isort", "--check-only", "scripts", "src", "tests"),
        (sys.executable, "-m", "mypy", "scripts", "src", "tests"),
    )
    for command in commands:
        try:
            result = subprocess.run(command, cwd=ROOT, check=False)
        except FileNotFoundError:
            print(f"Required tool missing: {command[0]}", file=sys.stderr)
            return 1
        if result.returncode:
            return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
