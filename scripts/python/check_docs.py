r"""Checks the documents against the code; writes the findings to logs\results_check_docs.txt.

Run from the project folder:  .venv\Scripts\python.exe scripts\python\check_docs.py
It changes nothing but that results file. Each finding says which document and line, and what
is wrong. A clean run ends with "No disagreements."; the last line is always DONE. The exit code
is 0 for a clean run and 1 for findings. Lifted from the earlier app's check_docs.py;
only the checks that fit this project are here.

What it checks (in CLAUDE.md, Handover.md, CHANGELOG.md and every page under docs except
docs/archive):
  1. Every file named in backticks (frontend/x.js, services/x.py, scripts/powershell/x.ps1 ...)
     exists. In a linked worktree (its .git is a file, not a folder) a missing file that git
     ignores is not a finding: private settings never reach a worktree. The main folder is
     still held to every name in full.
  2. Every file The City's page (frontend/city/home/index.html) loads by a <script src> or a
     <link href> exists, read the way her server serves it: /city/home/x is
     frontend/city/home/x and /city/bridge/x is frontend/city/x.
  3. Every name written as `name()` or as an ALL_CAPS constant is defined somewhere in the code.
  4. Broker work is read-only: no Python file holds an order-placing spelling (a call that
     places or cancels an order).
  5. No document uses ball, atom, electron, nucleus, molecule or orb (or their plurals) in plain
     text (the owner's words). Allowed inside backticks, a code block or double quotes.
  6. No document or script holds a stray control character (a tab, a form feed, a lone carriage
     return).
  7. Every relative link in a document points at a file that exists.
A line that says a thing was removed, renamed, or belongs to the earlier app is not held to
checks 1 and 3, and neither are the history documents (change list, changelog and
the audits), which name the earlier app's files.
"""

import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urljoin, urlsplit

CODE_DIRS = (
    "actions",
    "frontend",
    "llm",
    "market",
    "routes",
    "services",
    "settings_page",
    "sorter",
    "util",
    "voice",
    "whatsapp-baileys",
)
HISTORY_DOCS = (
    "change-list.md",
    "CHANGELOG.md",
)  # name files of the earlier app, or of an earlier layout, by design
CODE_SUFFIXES = (".py", ".js", ".html", ".css", ".ps1", ".bat")
SKIP_PARTS = {
    "__pycache__",
    ".git",
    "node_modules",
    ".venv",
    "vendor",
    "backup",
    "logs",
    ".ruff_cache",
    "archive",
}
TOP_DOCS = ("CLAUDE.md", "Handover.md", "CHANGELOG.md")
TOP_FOLDERS = (*CODE_DIRS, "scripts", "tests", "docs", "data", "conf", "config")
CONTROL_SUFFIXES = {".md", ".py", ".ps1", ".bat", ".js"}
CONTROL_NAMES = {0x09: "a tab", 0x0B: "a vertical tab", 0x0C: "a form feed"}

PATH_RE = re.compile(
    r"`((?:"
    + "|".join(TOP_FOLDERS)
    + r")[\\/][\w./\\ -]*?\.(?:js|py|html|css|ps1|bat|md|json|txt))`"
)
CALL_RE = re.compile(r"`([A-Za-z_][A-Za-z0-9_]{4,})\(\)`")
CONST_RE = re.compile(
    r"`([A-Z](?![A-Z0-9_]*\d{6})[A-Z0-9_]{5,})`"
)  # not a file name such as DJI_2026..._D
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
CITY_PAGE = ("frontend", "city", "home", "index.html")
CITY_PAGE_ADDRESS = "/city/home/"
CITY_FOLDERS = (
    ("/city/home/", ("frontend", "city", "home")),
    ("/city/bridge/", ("frontend", "city")),
)  # her server's addresses (routes/city.py) and the folders they read
PAGE_LOAD_RE = re.compile(r"""<(?:script|link)\b[^>]*?\b(?:src|href)=["']([^"']+)["']""", re.I)
BANNED_RE = re.compile(
    r"(?<![.\w])(?:balls?|atoms?|electrons?|nucle(?:us|i)|molecules?|orbs?)\b", re.I
)
GONE_RE = re.compile(
    r"\b(?:removed|deleted|dropped|gone|no longer|renamed|used to|replaced by|retired|earlier app|"
    r"earlier app's|not lifted|left out|does not exist|not built|will be added|planned|not yet)\b",
    re.I,
)
FENCE_RE = re.compile(r"^\s*(?:(?:\d+[.)]|[-*+])\s+)?```")
ORDER_API_RES = [
    re.compile(
        r"(?<![A-Za-z0-9])(?:place|cancel|replace|modify|amend|submit|preview|create|delete|revoke|send)"
        r"_(?:\w+_)?(?:orders?|instructions?)(?![A-Za-z0-9])",
        re.I,
    ),
    re.compile(r"(?<![A-Za-z0-9])order_(?:instructions?|v\d+)(?![A-Za-z0-9])", re.I),
    re.compile(
        r"(?<![A-Za-z0-9])(?:place|cancel|replace|modify|amend|submit|preview)"
        r"(?:Stock|Option|Crypto|Futures|Algo|Event)?(?:Order|Instruction)s?(?![A-Za-z0-9])"
    ),
    re.compile(r"(?<![A-Za-z0-9])(?:Market|Limit|Stop|StopLimit|Bracket)Order\s*\("),
]


def _skipped(path, root):
    return bool(SKIP_PARTS & set(path.relative_to(root).parts))


def _documents(root):
    docs = [root / name for name in TOP_DOCS if (root / name).is_file()]
    docs += (
        sorted(p for p in (root / "docs").rglob("*.md") if not _skipped(p, root))
        if (root / "docs").is_dir()
        else []
    )
    return docs


def _code_files(root, suffixes=CODE_SUFFIXES):
    files = []
    for folder in CODE_DIRS:
        base = root / folder
        if base.is_dir():
            files += [
                p
                for p in base.rglob("*")
                if p.is_file() and p.suffix in suffixes and not _skipped(p, root)
            ]
    files += [p for p in root.glob("*.py")]
    return files


def _city_page_findings(root):
    """Return a finding for each file The City's page loads that has no file on disk."""
    page = root.joinpath(*CITY_PAGE)
    if not page.is_file():
        return []
    findings = []
    for ref in PAGE_LOAD_RE.findall(page.read_text(encoding="utf-8", errors="replace")):
        parts = urlsplit(urljoin(CITY_PAGE_ADDRESS, ref))
        if parts.scheme or parts.netloc:
            continue  # another site; her content policy decides, not this check
        folder, rel = None, ""
        for prefix, disk in CITY_FOLDERS:
            if parts.path.startswith(prefix):
                folder, rel = root.joinpath(*disk), parts.path[len(prefix) :]
                break
        if folder is None:
            findings.append(
                f"frontend/city/home/index.html: loads {parts.path}, outside The City's folder"
            )
        elif not rel or not folder.joinpath(*rel.split("/")).is_file():
            findings.append(
                f"frontend/city/home/index.html: loads {parts.path}, which has no file"
            )
    return findings


def _prose_lines(text):
    """(line number, line) for each line outside a fenced code block."""
    in_fence = False
    for number, line in enumerate(text.splitlines(), 1):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            yield number, line


def _plain(line):
    """Return the line without backticked code and without double-quoted words."""
    return re.sub(r'"[^"]*"', "", re.sub(r"`[^`]*`", "", line))


def _left_out_on_purpose(root, target):
    """Say whether `root` is a linked worktree and git ignores `target` there."""
    if not (root / ".git").is_file():
        return False
    # A commit hook sets GIT_DIR and GIT_INDEX_FILE; without them git finds the repository at root.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    try:
        done = subprocess.run(
            ["git", "check-ignore", "-q", "--", target], cwd=root, env=env, capture_output=True
        )
    except OSError:  # git cannot be run: the name stays a finding
        return False
    return done.returncode == 0


def run(root):
    """Return the findings (a list of text lines) for the project at `root`; [] when all agree."""
    root = Path(root)
    findings = []
    code = {p: p.read_text(encoding="utf-8", errors="replace") for p in _code_files(root)}
    all_code = "\n".join(code.values())

    findings += _city_page_findings(root)  # 2. every file The City's page loads exists

    for doc in _documents(root):  # 1, 3, 5, 7 on each document
        rel = doc.relative_to(root).as_posix()
        text = doc.read_text(encoding="utf-8", errors="replace")
        history = doc.name in HISTORY_DOCS or doc.name.startswith("audit-")
        for number, line in enumerate(text.splitlines(), 1):
            if not history and not GONE_RE.search(line):
                for match in PATH_RE.finditer(line):
                    target = match.group(1).replace("\\", "/")
                    if "<" in target or "*" in target or target.startswith(("logs/", "data/")):
                        continue
                    if not (root / target).exists() and not _left_out_on_purpose(root, target):
                        findings.append(
                            f"{rel} line {number}: names `{target}`, which does not exist"
                        )
                for name in CALL_RE.findall(line):
                    if not re.search(rf"\b{re.escape(name)}\b", all_code):
                        findings.append(
                            f"{rel} line {number}: names `{name}()`, not defined in the code"
                        )
                for name in CONST_RE.findall(line):
                    if not re.search(rf"\b{re.escape(name)}\b", all_code):
                        findings.append(
                            f"{rel} line {number}: names `{name}`, not defined in the code"
                        )
            for target in LINK_RE.findall(re.sub(r"`[^`]*`", "", line)):
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                path = target.split("#")[0]
                if path and not (doc.parent / path).exists():
                    findings.append(f"{rel} line {number}: links to {path}, which does not exist")
        for number, line in _prose_lines(text):
            for word in BANNED_RE.findall(_plain(line)):
                findings.append(f"{rel} line {number}: uses the word '{word}'")

    for path, body in code.items():  # 4. broker work is read-only
        if path.suffix != ".py":
            continue
        for number, line in enumerate(body.splitlines(), 1):
            for rx in ORDER_API_RES:
                hit = rx.search(line)
                if hit:
                    rel = path.relative_to(root).as_posix()
                    findings.append(
                        f"{rel} line {number}: '{hit.group(0)}' places orders (read-only rule)"
                    )
                    break

    scripts = [p for p in (root / "scripts").rglob("*") if p.is_file() and not _skipped(p, root)]
    for path in [
        *_documents(root),
        *_code_files(root, tuple(CONTROL_SUFFIXES)),
        *scripts,
    ]:  # 6. control characters
        if path.suffix not in CONTROL_SUFFIXES:
            continue
        data = path.read_bytes()
        for number, line in enumerate(data.split(b"\n"), 1):
            if line.endswith(b"\r"):
                line = line[:-1]
            for byte in line:
                if byte in CONTROL_NAMES or (byte == 0x0D):
                    kind = CONTROL_NAMES.get(byte, "a carriage return that does not end a line")
                    findings.append(
                        f"{path.relative_to(root).as_posix()} line {number}: holds {kind}"
                    )
                    break
    return findings


def main(argv):
    """Run from the project folder, write the results file, print and return the exit code."""
    root = Path(__file__).resolve().parents[2]
    findings = run(root)
    lines = findings or ["No disagreements."]
    (root / "logs").mkdir(exist_ok=True)
    (root / "logs" / "results_check_docs.txt").write_text(
        "\n".join([*lines, "DONE"]) + "\n", encoding="utf-8"
    )
    print("\n".join(lines))
    print("DONE")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
