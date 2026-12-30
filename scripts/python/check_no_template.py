"""Starter check: refuse any line that matches the original starter project.

Only SHA-256 codes of the starter's lines are used, kept outside the project (see the test plan,
section 5). A line is a match when it is 30 or more characters, or when it belongs to a run of
three or more matching lines in a row. Shorter lines are ordinary code and are ignored.

A few long lines are the one standard way to load a Windows part, so any two programs that use
that part share them. They are named in ``ALLOWED_LINES`` and are not flagged on their own;
they still count toward a run of three, so a copied block that holds one is still caught.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from scan_secrets import saved_files

LONG_LINE = 30
RUN_LENGTH = 3
DEFAULT_CODES = Path.home() / "khadijah-checks" / "starter-fingerprints.json"
SKIPPED_FOLDERS = ("frontend/vendor/",)
# Exact lines (spacing collapsed) that are boilerplate, not a copy: each is the only way to
# write that import, checked 2026-11-13 to stand alone (no matching line next to it).
ALLOWED_LINES = {
    "using System.Runtime.InteropServices;": "the standard C# import for calling Windows parts",
    "Add-Type -AssemblyName System.Windows.Forms": "the standard PowerShell load of Windows Forms",
}


def normalise(line: str) -> str:
    """Collapse all runs of spacing to one space, as the codes were made."""
    return " ".join(line.split())


def fingerprint(line: str) -> str:
    """Return the SHA-256 code of a line, ignoring spacing."""
    return hashlib.sha256(normalise(line).encode("utf-8")).hexdigest()


def load_codes(path: Path) -> dict:
    """Load the codes file: ``{"min_len": n, "codes": {code: [...]}}``."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return {"min_len": data.get("min_len", 15), "codes": set(data["codes"])}


def find_matches(path: Path, codes: dict) -> list[int]:
    """Return the line numbers in one file that match the starter by the rule above."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, OSError):
        return []
    substantive = []
    for number, line in enumerate(lines, start=1):
        text = normalise(line)
        if len(text) >= codes["min_len"]:
            substantive.append((number, text, fingerprint(line) in codes["codes"]))
    flagged = {
        number
        for number, text, hit in substantive
        if hit and len(text) >= LONG_LINE and text not in ALLOWED_LINES
    }
    run = []
    for entry in substantive + [(0, "", False)]:
        if entry[2]:
            run.append(entry[0])
            continue
        if len(run) >= RUN_LENGTH:
            flagged.update(run)
        run = []
    return sorted(flagged)


def main(argv: list[str]) -> int:
    """Check the project; return 0 when no line matches, 1 when some do, 2 if it cannot check."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codes", type=Path, default=DEFAULT_CODES)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args(argv)
    if not args.codes.is_file():
        print(f"starter check: cannot run, the codes file is missing: {args.codes}")
        return 2
    codes = load_codes(args.codes)
    total = 0
    for path in saved_files(args.root):
        rel = path.relative_to(args.root).as_posix()
        if rel.startswith(SKIPPED_FOLDERS):
            continue
        for number in find_matches(path, codes):
            print(f"{rel}:{number} matches the starter")
            total += 1
    print(f"starter check: {total} matching line(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
