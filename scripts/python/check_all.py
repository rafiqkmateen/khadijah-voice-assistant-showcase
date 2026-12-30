"""The one check command: style, tests, requirements, features page, secrets, starter, load.

Runs every check even when one fails, then prints a summary. Exit code 0 only if all passed.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "python"
PY = sys.executable

CHECKS = [
    ("style", [PY, "-m", "ruff", "check", "."]),
    ("tests", [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider"]),
    ("requirements-to-tests", [PY, str(SCRIPTS / "check_requirements_tests.py")]),
    ("features page", [PY, str(SCRIPTS / "check_features.py")]),
    ("secret scan", [PY, str(SCRIPTS / "scan_secrets.py")]),
    ("starter check", [PY, str(SCRIPTS / "check_no_template.py")]),
    ("load test", [PY, str(SCRIPTS / "load_test.py")]),
]


def main(argv: list[str]) -> int:
    """Run all checks from the project folder and return 0 if every one passed."""
    results = []
    for name, command in CHECKS:
        print(f"== {name}")
        code = subprocess.run(command, cwd=ROOT).returncode
        results.append((name, code))
    print("\nSummary")
    for name, code in results:
        print(f"  {'PASS' if code == 0 else 'FAIL'}  {name}")
    return 0 if all(code == 0 for _, code in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
