r"""The leak guard: reads what is about to be saved or pushed for words and files that must not go.

Git runs it through the hooks in the tracked folder `scripts/githooks` (a fresh clone has them; one
command points the repository there: `python scripts/python/leak_guard.py install`).
  pre-commit   leak_guard.py pre-commit             the staged copy of each file
  commit-msg   leak_guard.py commit-msg <file>      the message and the author
  pre-push     leak_guard.py pre-push <remote> <url>  every commit about to leave

What it looks for, in the staged copy and not the disk copy:
  1. Words from a blocked-words file kept OUTSIDE every project (one literal per line, or
     `re:` and a pattern; `#` starts a comment). Its path is `LEAK_GUARD_BLOCKLIST`, else
     `.assistant_guard_blocklist.txt` in the user's home folder. The guard never creates it.
  2. A personal path (a drive and `Users` and a name, or a home folder), in any form: one
     slash, doubled slashes, forward slashes, URL-encoded. Generic names and placeholders pass.
  3. Forbidden files: `.env`, databases, key files, the user's own folder, WhatsApp sign-in.
  4. Pictures not on the reviewed list (`LEAK_GUARD_PICTURES`, one repository path per line).
  5. A commit author or committer who is not a GitHub no-reply address.
Text is read as UTF-8 or UTF-16 (with or without a byte-order mark). The one credit line
"Designed and directed by Rafiq, built with Claude" is allowed even when the name is blocked.

Words kept on purpose are in `leak_guard_allow.txt` beside this file: one line per file and word,
`<path or glob> <fingerprint>`. The fingerprint (`fingerprint` below) stands in for the matched
text, so the file never spells a blocked word. A line of a file passes only if every match on it
is allowed there, or lies inside one that is. A commit message is never allowed anything.

It WARNS until separation step 18, then blocks (`MODE` below; `LEAK_GUARD_MODE` overrides it).
A fault in the guard itself never stops a commit while it only warns, and always does after.
A finding names the file and line, never the blocked word. At most `SHOWN` findings print.
"""

import hashlib
import os
import re
import subprocess
import sys
from fnmatch import fnmatchcase
from pathlib import Path
from urllib.parse import unquote

MODE = "warn"  # step 18 changes this one word to "block"
SHOWN = 10  # findings printed; the rest are counted
BIGGEST = 2_000_000  # bytes read from one file
ALLOWLIST = Path(__file__).with_name("leak_guard_allow.txt")  # words kept on purpose, by file
CREDIT = re.compile(r"designed and directed by rafiq, built with claude", re.IGNORECASE)
NO_REPLY = re.compile(r"(?:\d+\+)?[\w.-]+@users\.noreply\.github\.com", re.IGNORECASE)
GENERIC = {
    "public", "default", "all users", "user", "username", "you", "your", "yourname", "name",
    "example", "me", "someone", "test", "default user", "shared",
}  # fmt: skip
WIN_PATH = re.compile(r"[a-z]:\\users\\([a-z0-9._ -]+)", re.IGNORECASE)
# The Users and home folder names are exact; the name after them may be any case.
MAC_PATH = re.compile(r"(?<![\w])\\Users\\([A-Za-z0-9._-]+)")
LINUX_PATH = re.compile(r"(?<![\w])\\home\\([A-Za-z0-9._-]+)")
PICTURE_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".svg", ".avif", ".tif", ".tiff",
    ".mp4", ".webm", ".mov",
}  # fmt: skip
FORBIDDEN_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".pem", ".key", ".pfx", ".p12"}
FORBIDDEN_NAMES = {
    "key-store.json", "personal.json", "live-data.json", "token.json", "credentials.json",
}  # fmt: skip
FORBIDDEN_FOLDERS = {"user_data", "auth_state", "khadijah data"}
ZERO = "0" * 40


def mode():
    """Return "warn" or "block": the environment's word if it is one of them, else `MODE`."""
    word = os.environ.get("LEAK_GUARD_MODE", MODE).strip().lower()
    return word if word in ("warn", "block") else MODE


def blocklist_path():
    """Return where the blocked-words file is expected (it lives outside every project)."""
    given = os.environ.get("LEAK_GUARD_BLOCKLIST")
    return Path(given) if given else Path.home() / ".assistant_guard_blocklist.txt"


def _flatten(text):
    """Return text with every path form brought to one: decoded, one backslash, no slashes."""
    for _ in range(2):
        text = unquote(text)
    text = text.replace("/", "\\")
    return re.sub(r"\\{2,}", r"\\", text)


def compile_blocklist(lines, bad=None):
    """Return the blocked-words patterns from file lines; literals are matched in any path form.

    A `re:` line that is not a valid pattern is skipped and its line number added to `bad`.
    """
    patterns = []
    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith("re:"):
            try:
                patterns.append(re.compile(line[3:], re.IGNORECASE))
            except re.error:
                if bad is not None:
                    bad.append(number)
                continue
        else:
            patterns.append(re.compile(re.escape(_flatten(line)), re.IGNORECASE))
    return patterns


def load_blocklist(path, bad=None):
    """Return the patterns in the blocked-words file, or None when it is not there."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except OSError:
        return None
    return compile_blocklist(text.splitlines(), bad)


def fingerprint(text):
    """Return the SHA-256 that stands for matched text: any path form and any case give one."""
    return hashlib.sha256(_flatten(text).lower().encode("utf-8")).hexdigest()


def load_allow(path, bad=None):
    """Return the (path or glob, fingerprint) pairs in an allow file; a missing file has none.

    A line of any other shape is skipped and its line number added to `bad`.
    """
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except OSError:
        return []
    entries = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.rsplit(None, 1)
        if len(parts) == 2 and re.fullmatch(r"[0-9a-f]{64}", parts[1]):
            entries.append((parts[0], parts[1]))
        elif bad is not None:
            bad.append(number)
    return entries


def _allowed_in(path, allow):
    """Return the fingerprints allowed in one repository path."""
    path = path.replace("\\", "/")
    return {mark for where, mark in allow if fnmatchcase(path, where)}


def load_pictures(path):
    """Return the reviewed picture paths (forward slashes, lower case) in a list file."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except OSError:
        return None
    return {
        ln.strip().replace("\\", "/").lower()
        for ln in text.splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    }


def decode(data):
    """Return the text of a file's bytes (UTF-16 with or without a mark, else UTF-8), or None."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    if len(data) >= 4 and b"\x00" in data:
        even, odd = data[0::2].count(0), data[1::2].count(0)
        half = len(data) // 2
        if odd > half * 0.3 and even < half * 0.1:
            return data.decode("utf-16-le", errors="replace")
        if even > half * 0.3 and odd < half * 0.1:
            return data.decode("utf-16-be", errors="replace")
        return None  # binary
    return data.decode("utf-8-sig", errors="replace")


def _personal_paths(flat):
    """Return the match of every personal path in a flattened line."""
    return [
        match
        for pattern in (WIN_PATH, MAC_PATH, LINUX_PATH)
        for match in pattern.finditer(flat)
        if match.group(1).strip().lower() not in GENERIC
    ]


def line_matches(line, blocklist):
    """Return every match on a line as (entry number, or 0 for a path; text; view; start; end).

    The line is read as written (view "raw") and flattened (view "flat"). A word found as often
    in both is the same word, so only its flat matches are returned.
    """
    line = CREDIT.sub(" ", line)
    flat = _flatten(line)
    hits = [(0, m.group(0), "flat", *m.span()) for m in _personal_paths(flat)]
    for index, pattern in enumerate(blocklist or [], 1):
        in_flat = [(index, m.group(0), "flat", *m.span()) for m in pattern.finditer(flat)]
        in_raw = [(index, m.group(0), "raw", *m.span()) for m in pattern.finditer(line)]
        hits += in_flat
        flat_marks = [fingerprint(hit[1]) for hit in in_flat]
        raw_marks = [fingerprint(hit[1]) for hit in in_raw]
        for hit, mark in zip(in_raw, raw_marks):
            if raw_marks.count(mark) > flat_marks.count(mark):
                hits.append(hit)
    return hits


def _not_allowed(hits, allowed):
    """Return the entry numbers of the matches that are neither allowed nor inside one that is."""
    if not allowed:
        return [hit[0] for hit in hits]
    passed = [hit for hit in hits if fingerprint(hit[1]) in allowed]
    return [
        entry
        for entry, _, view, start, end in hits
        if not any(view == v and s <= start and end <= e for _, _, v, s, e in passed)
    ]


def scan_text(label, text, blocklist, allowed=frozenset()):
    """Return the findings in text: at most one blocked word and one personal path per line.

    `allowed` holds the fingerprints of the texts that are kept on purpose where this text is.
    """
    findings = []
    for number, line in enumerate(text.splitlines(), 1):
        left = _not_allowed(line_matches(line, blocklist), allowed)
        words = [entry for entry in left if entry]
        if words:
            findings.append(f"{label}:{number} holds a blocked word (blocklist entry {words[0]})")
        if 0 in left:
            findings.append(f"{label}:{number} holds a personal path")
    return findings


def scan_bytes(label, data, blocklist, allowed=frozenset()):
    """Return the findings in a file's bytes; a binary file has none."""
    text = decode(data[:BIGGEST])
    return [] if text is None else scan_text(label, text, blocklist, allowed)


def forbidden_name(path):
    """Return why a repository path may never be saved, or None."""
    parts = [p.lower() for p in re.split(r"[\\/]+", path) if p]
    if not parts:
        return None
    name = parts[-1]
    example = name in (".env.example", ".env.sample")
    if name == ".env" or (name.startswith(".env.") and not example):
        return "an environment file"
    if Path(name).suffix in FORBIDDEN_SUFFIXES:
        return "a database or key file"
    if name in FORBIDDEN_NAMES:
        return "a key or personal settings file"
    if any(part in FORBIDDEN_FOLDERS for part in parts[:-1]):
        return "a private data folder"
    return None


def email_ok(email):
    """Return True when the address is a GitHub no-reply one."""
    return bool(NO_REPLY.fullmatch(email.strip()))


def _git(repo, *args):
    """Return the bytes git prints for `args` in `repo`; raise if git fails."""
    done = subprocess.run(["git", *args], cwd=str(repo), capture_output=True)
    if done.returncode != 0:
        raise RuntimeError(done.stderr.decode("utf-8", "replace").strip()[:200] or "git failed")
    return done.stdout


def _names(raw):
    return [p.decode("utf-8", "replace") for p in raw.split(b"\0") if p]


def _file_findings(path, data, blocklist, pictures, noted, allow=()):
    """Return the findings for one file path and its bytes."""
    found = []
    why = forbidden_name(path)
    if why:
        found.append(f"{path} is forbidden: {why}")
    if Path(path).suffix.lower() in PICTURE_SUFFIXES:
        if pictures is None:
            if not noted:
                noted.append(True)
                found.append("no reviewed pictures list is set (LEAK_GUARD_PICTURES): not checked")
        elif path.replace("\\", "/").lower() not in pictures:
            found.append(f"{path} is a picture that is not on the reviewed list")
        return found
    return found + scan_bytes(path, data, blocklist, _allowed_in(path, allow))


def check_staged(repo, blocklist, pictures=None, allow=()):
    """Return the findings in the staged copy of each file about to be committed."""
    names = _names(_git(repo, "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"))
    found, noted = [], []
    for path in names:
        data = _git(repo, "show", ":" + path)
        found += _file_findings(path, data, blocklist, pictures, noted, allow)
    return found


def check_message(text, blocklist):
    """Return the findings in a commit message (the allow file never counts here)."""
    found = scan_text("message", text, blocklist)
    return [f.replace("message:", "commit message line ") for f in found]


def check_identity(repo):
    """Return a finding for the author or committer if not a GitHub no-reply address."""
    found = []
    for var, who in (("GIT_AUTHOR_IDENT", "author"), ("GIT_COMMITTER_IDENT", "committer")):
        ident = _git(repo, "var", var).decode("utf-8", "replace")
        match = re.search(r"<([^>]*)>", ident)
        if not email_ok(match.group(1) if match else ""):
            found.append(f"the commit {who} address is not a GitHub no-reply one")
    return found


def check_push(repo, ref_lines, blocklist, pictures=None, allow=()):
    """Return the findings in every commit the push would send."""
    found = []
    for line in ref_lines:
        parts = line.split()
        if len(parts) < 4 or parts[1] == ZERO:
            continue
        local, remote = parts[1], parts[3]
        span = ["--not", "--remotes"] if remote == ZERO else [f"^{remote}"]
        shas = _git(repo, "rev-list", local, *span).decode().split()
        for sha in shas:
            found += _commit_findings(repo, sha, blocklist, pictures, allow)
    return found


def _commit_findings(repo, sha, blocklist, pictures, allow=()):
    """Return the findings for one outgoing commit: message, addresses, files."""
    short = sha[:8]
    shown = _git(repo, "log", "-1", "--format=%ae%x00%ce%x00%B", sha).decode("utf-8", "replace")
    author, committer, message = shown.split("\0", 2)
    found = [f"commit {short}: {f}" for f in check_message(message, blocklist)]
    for who, email in (("author", author), ("committer", committer)):
        if not email_ok(email):
            found.append(f"commit {short}: the {who} address is not a GitHub no-reply one")
    changed = _git(
        repo, "diff-tree", "--root", "-r", "--no-commit-id", "--name-only",
        "--diff-filter=ACMR", "-z", sha,
    )  # fmt: skip
    noted = []
    for path in _names(changed):
        data = _git(repo, "show", f"{sha}:{path}")
        got = _file_findings(path, data, blocklist, pictures, noted, allow)
        found += [f"commit {short}: {f}" for f in got]
    return found


def install(repo):
    """Point the repository at the tracked hooks folder (the one change this command makes)."""
    _git(repo, "config", "core.hooksPath", "scripts/githooks")


def _report(findings, what):
    """Print the findings (a count and the first few) and return the exit code for the mode."""
    if not findings:
        return 0
    blocking = mode() == "block"
    head = f"The {what} was refused:" if blocking else f"Leak guard warning ({what}):"
    print(f"{head} {len(findings)} finding(s)", file=sys.stderr)
    for finding in findings[:SHOWN]:
        print(f"  {finding}", file=sys.stderr)
    if len(findings) > SHOWN:
        print(f"  ... and {len(findings) - SHOWN} more", file=sys.stderr)
    if not blocking:
        print("  (warning only until the leak guard is switched to block)", file=sys.stderr)
    return 1 if blocking else 0


def _words():
    """Return (patterns, notes): the blocked words, and a warning if the file is missing."""
    bad = []
    words = load_blocklist(blocklist_path(), bad)
    if words is None:
        return [], ["no blocked-words file found: only paths, files and addresses are checked"]
    return words, [f"blocked-words file line {n} is not a valid pattern: skipped" for n in bad]


def _allowed():
    """Return (entries, notes): the allow file, and a note for each line that is not valid."""
    bad = []
    entries = load_allow(ALLOWLIST, bad)
    return entries, [f"allow file line {n} is not valid: skipped" for n in bad]


def _pictures():
    given = os.environ.get("LEAK_GUARD_PICTURES")
    return load_pictures(given) if given else None


def _run(argv, repo, stdin):
    """Return (findings, what) for the named check."""
    words, notes = _words()
    allow, allow_notes = _allowed()
    notes = notes + allow_notes
    pictures = _pictures()
    command = argv[0] if argv else ""
    if command == "pre-commit":
        return notes + check_staged(repo, words, pictures, allow), "commit"
    if command == "commit-msg":
        message = Path(argv[1]).read_text(encoding="utf-8", errors="replace")
        lines = [ln for ln in message.splitlines() if not ln.startswith("#")]
        return check_message("\n".join(lines), words) + check_identity(repo), "commit"
    if command == "pre-push":
        refs = [ln for ln in stdin if ln.strip()]
        return notes + check_push(repo, refs, words, pictures, allow), "push"
    raise ValueError("usage: leak_guard.py pre-commit | commit-msg <file> | pre-push | install")


def main(argv, repo=None, stdin=None):
    """Run the named check and return the exit code; a fault in the guard is reported."""
    try:
        if not repo:
            top = _git(Path.cwd(), "rev-parse", "--show-toplevel")
            repo = top.decode().strip()
        repo = Path(repo)
        if argv[:1] == ["install"]:
            install(repo)
            print(f"Pointed {repo} at its scripts/githooks folder")
            return 0
        lines = stdin if stdin is not None else sys.stdin.read().splitlines()
        findings, what = _run(argv, repo, lines)
        return _report(findings, what)
    except Exception as err:  # noqa: BLE001 - the guard must report its own fault, never crash a commit
        print(f"Leak guard could not run: {err}", file=sys.stderr)
        return 1 if mode() == "block" else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
