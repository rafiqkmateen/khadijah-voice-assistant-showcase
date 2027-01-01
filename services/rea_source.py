"""Reverse Engineer for plain-code apps: read a script app's own code files as text (CL-347).

An app made of scripts (Python, PowerShell, batch, JavaScript or VBScript files) has no built
program for the real tool to read, so this module reads its code files as text and writes the
report. It never runs or loads anything it reads: Python files are parsed with `ast` only.
Only code files are read (never settings, keys or data files), inside the allowed folders, never
through a link out of the app's folder, with caps on depth, file count and file size
(R-REV-12 to R-REV-14). It shares the one-read lock and the reports folder of services/rea_tool.py.
"""

import ast
import logging
import os
import re
import sys
import time
import warnings
from collections import Counter

from services import rea_tool

log = logging.getLogger("assistant.rea_source")

CODE_EXTENSIONS = (".py", ".pyw", ".ps1", ".psm1", ".bat", ".cmd", ".js", ".mjs", ".vbs")
LAUNCHER_EXTENSIONS = (".bat", ".cmd")
SKIP_DIRS = {
    "venv", "node_modules", "__pycache__", "backup", "backups", "logs", "data", "auth_state",
    "site-packages", "$recycle.bin",
}  # fmt: skip
START_NAMES = ("__main__.py", "main.py", "app.py", "server.py")
MAX_DEPTH, MAX_FILES, MAX_BYTES = 6, 400, 1024 * 1024
MAX_SEEN = 30000  # folder entries looked at in one app, so a huge folder cannot stall a read
MAX_LISTED, QUOTED_LINES = 60, 40
FOLDER_NOTE = "That is a folder, not a program file."
LOOSE_NOTE = (
    "That folder holds many different things, not one app. "
    "Give me the app's own folder or its start file."
)

_LANGUAGES = {
    ".py": "Python", ".pyw": "Python", ".ps1": "PowerShell", ".psm1": "PowerShell",
    ".bat": "Windows batch", ".cmd": "Windows batch", ".js": "JavaScript", ".mjs": "JavaScript",
    ".vbs": "VBScript",
}  # fmt: skip
_COMMENT_MARKS = {
    "Python": ("#",), "PowerShell": ("<#", "#"), "Windows batch": ("@rem ", "rem ", "::"),
    "JavaScript": ("/**", "/*", "//", "*"), "VBScript": ("'", "rem "),
}  # fmt: skip
_SECRET_WORD = re.compile(
    r"pass(?:word|wd|phrase)|\bpwd\b|secret|token|api[_-]?key|private[_-]?key|access[_-]?key"
    r"|(?:\bkey|_key)\b|credential|\bauth\b",
    re.I,
)
_QUOTED = re.compile(r"""(['"]).*?\1""")
_SECRET_FLAG = re.compile(
    r"(?i)(--?[\w-]*(?:pass(?:word|wd|phrase)?|pwd|secret|token|key|credential|auth)[\w-]*)"
    r"(\s+|=)(\"[^\"]*\"|'[^']*'|[^\s\"']+)"
)
_KEY_SHAPES = (  # the shapes the package's own secret scan knows, whatever the name beside them
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{22,})"),
    re.compile(r"\btvly-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bGOCSPX-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\b[sr]k_live_[0-9A-Za-z]{16,}"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"Bearer\s+[A-Za-z0-9._~+/-]{20,}=*"),
)
_NOT_THE_APP = {"pip", "venv", "ensurepip"}  # modules a launcher runs to set up, not the app
_START_WORD = re.compile(r"(?i)(?:^|[\W_])(?:start|launch|run)")
_PY_MODULE = re.compile(
    r"(?i)(?:^|[\s\"'\\/])"
    # python, py or pythonw itself, or a batch variable that holds it (%PY%, %PYW%, !PYTHON!)
    r"(?:py(?:thon)?w?(?:3[\d.]*)?(?:\.exe)?|%\w*py\w*%|!\w*py\w*!)[\"']?\s+(?:[-/]\S+\s+)*?"
    r"-m\s+([A-Za-z_][\w.]*)"
)
_TOKEN = re.compile(r'"([^"]*)"|(\S+)')
_ENV_NAME = re.compile(r"%([^%\s]+)%")


# ---- Small helpers ----


def hide_secret(line):
    """A line with its value hidden when it names a password, key, token or secret.

    A value after a flag that names one (`--token abc`) and anything shaped like a known key
    (whatever its name) are hidden too."""
    for shape in _KEY_SHAPES:
        line = shape.sub("[hidden]", line)
    line = _SECRET_FLAG.sub(lambda m: m.group(1) + m.group(2) + "[hidden]", line)
    if not _SECRET_WORD.search(line):
        return line
    for mark in ("=", ":"):
        at = line.find(mark)
        if at >= 0 and line[at + 1:].strip():
            return line[: at + 1] + " [hidden]"
    return _QUOTED.sub("[hidden]", line)


def expand_env(text):
    """Text with %NAME% replaced by that environment variable (left as it is when unset)."""
    return _ENV_NAME.sub(lambda m: os.environ.get(m.group(1), m.group(0)), text or "")


def split_command(text):
    """The words of a Windows command line; a quoted part with spaces stays one word."""
    return [quoted if quoted else bare for quoted, bare in _TOKEN.findall(text or "")]


def is_code_file(path):
    """Tell whether a path names a code file this read may open."""
    return os.path.splitext(str(path))[1].lower() in CODE_EXTENSIONS


def _key(path):
    return os.path.normcase(os.path.realpath(path)).rstrip("\\/")


def _within(path, folder_key):
    """Tell whether a path really lies inside a folder (links and junctions resolved)."""
    return _key(path).startswith(folder_key + os.sep)


def _skip_dir(name):
    return name.startswith(".") or name.lower() in SKIP_DIRS


def _loose_folders():
    """Folders where loose scripts sit: a script there is read alone, never with its folder."""
    home = rea_tool.HOME
    places = [home, *(os.path.join(home, sub) for sub in ("Desktop", "Documents", "Downloads"))]
    places += list(rea_tool.LOOSE_DIRS) + list(rea_tool.PROJECT_ROOTS)
    places += list(rea_tool.SEARCH_ROOTS) + list(rea_tool.ALLOWED_ROOTS)
    return {_key(place) for place in places if place}


def is_loose(folder):
    """Tell whether a folder is a gathering place (home, Desktop, a drive root and so on)."""
    real = os.path.realpath(folder)
    if not os.path.splitdrive(real)[1].strip("\\/"):
        return True
    return _key(real) in _loose_folders() or not rea_tool.inside_allowed(real)


def _read_text(path, limit=MAX_BYTES):
    """The text of a file, at most `limit` bytes of it, or None when it cannot be opened."""
    try:
        with open(path, "rb") as handle:
            data = handle.read(limit)
    except OSError:
        return None
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    return data.decode("utf-8-sig", errors="replace")


# ---- Finding the code files ----


def _walk(app, stop_at=None):
    """(code files, a deeper folder was left out, the walk stopped early) for one app folder."""
    app_key = _key(app)
    allowed = rea_tool.inside_allowed
    found, deep, seen = [], False, 0
    stack = [(app, 0)]
    while stack:
        folder, depth = stack.pop()
        try:
            with os.scandir(folder) as listed:
                entries = sorted(listed, key=lambda e: e.name.lower())
        except OSError:
            continue
        subfolders = []
        for entry in entries:
            seen += 1
            if seen > MAX_SEEN:
                return found, deep, True
            try:
                is_dir = entry.is_dir()
                check = is_dir or entry.is_symlink()  # a folder may be a junction
            except OSError:
                continue
            if check and not (_within(entry.path, app_key) and allowed(entry.path)):
                continue
            if is_dir:
                if _skip_dir(entry.name):
                    continue
                if depth >= MAX_DEPTH:
                    deep = True
                    continue
                subfolders.append((entry.path, depth + 1))
            elif is_code_file(entry.name):
                found.append(entry.path)
                if stop_at and len(found) >= stop_at:
                    return found, deep, True
        stack.extend(reversed(subfolders))
    return found, deep, False


def has_code(folder):
    """Tell whether a folder inside the allowed folders holds at least one code file."""
    if not os.path.isdir(folder) or not rea_tool.inside_allowed(folder):
        return False
    return bool(_walk(folder, stop_at=1)[0])


def module_entry(base, module):
    """The file `python -m module` starts when run from `base`, or None."""
    parts = module.split(".")
    if not all(part.isidentifier() for part in parts):
        return None
    path = os.path.join(base, *parts)
    for candidate in (os.path.join(path, "__main__.py"), path + ".py"):
        if os.path.isfile(candidate) and _within(candidate, _key(base)):
            return os.path.abspath(candidate)
    return None


def _code_lines(text, language):
    """The lines of a script that are not comments (for a batch file, not REM or echo)."""
    for line in text.splitlines()[:400]:
        bare = line.strip().lower().lstrip("@")
        if language == "Windows batch" and bare.startswith(("rem ", "::", "echo")):
            continue
        yield line


def launcher_module(path, text=None):
    """The Python module a .bat or .cmd start file hands to Python with -m, or None.

    The first `-m` whose module is in the start file's folder; pip, venv and ensurepip (set-up
    steps) and modules that are not there are passed over."""
    text = _read_text(path) if text is None else text
    folder = os.path.dirname(os.path.abspath(path))
    for line in _code_lines(text or "", "Windows batch"):
        for found in _PY_MODULE.finditer(line):
            module = found.group(1).rstrip(".")
            if module.split(".")[0].lower() in _NOT_THE_APP:
                continue
            if module_entry(folder, module):
                return module
    return None


def launcher_script(path, text=None):
    """A code file in another folder that a .bat or .cmd start file starts, or None."""
    text = _read_text(path) if text is None else text
    folder = os.path.dirname(os.path.abspath(path))
    folder_key, own = _key(folder), _key(path)
    for line in _code_lines(text or "", "Windows batch"):
        line = expand_env(re.sub(r"(?i)%~dp0\\?", lambda _m: folder + os.sep, line))
        for word in split_command(line):
            if not is_code_file(word):
                continue
            candidate = word if os.path.isabs(word) else os.path.join(folder, word)
            candidate = os.path.abspath(candidate)
            if not os.path.isfile(candidate) or _key(candidate) == own:
                continue
            if not _within(candidate, folder_key) and rea_tool.inside_allowed(candidate):
                return candidate
    return None


def pick_start(folder):
    """A folder app's start file, or None when there is none.

    A .bat or .cmd at its top whose `-m` package is there, else one named start, launch or run,
    else any; with none of those, __main__.py, main.py, app.py, server.py."""
    try:
        names = sorted(os.listdir(folder), key=str.lower)
    except OSError:
        return None
    folder_key = _key(folder)
    files = [
        n for n in names
        if os.path.isfile(os.path.join(folder, n)) and _within(os.path.join(folder, n), folder_key)
    ]  # fmt: skip
    launchers = [os.path.join(folder, n) for n in files if n.lower().endswith(LAUNCHER_EXTENSIONS)]
    for path in launchers:
        if launcher_module(path):
            return path
    for path in launchers:
        if _START_WORD.search(os.path.splitext(os.path.basename(path))[0]):
            return path
    if launchers:
        return launchers[0]
    lowered = {n.lower(): n for n in files}
    for wanted in START_NAMES:
        if wanted in lowered:
            return os.path.join(folder, lowered[wanted])
    return None


# ---- What to read ----


def _plan(lead):
    """What one lead asks to read: a dict, or a plain note when it cannot be read."""
    kind, path, via = lead["kind"], lead["path"], lead.get("via")
    plan = {"via": via, "app": None, "start": None, "entry": None, "module": None, "then": None}
    if kind == "folder":
        if is_loose(path):
            return LOOSE_NOTE
        plan["app"], plan["start"] = path, pick_start(path)
        if plan["start"] and plan["start"].lower().endswith(LAUNCHER_EXTENSIONS):
            module = launcher_module(plan["start"])
            if module:
                plan["module"], plan["entry"] = module, module_entry(path, module)
        plan["name"] = via or os.path.basename(path.rstrip("\\/"))
        return plan
    if kind == "module":
        base = lead["base"]
        plan["module"], plan["entry"] = lead["module"], path
        if not is_loose(base):
            plan["app"] = base
        else:
            top = os.path.join(base, lead["module"].split(".")[0])
            plan["app"] = top if os.path.isdir(top) and _within(path, _key(top)) else None
        plan["name"] = via or lead["module"]
        return plan
    plan["start"] = path
    folder = os.path.dirname(os.path.abspath(path))
    if path.lower().endswith(LAUNCHER_EXTENSIONS):
        module = launcher_module(path)
        if module:
            plan["module"] = module
            if not is_loose(folder):
                plan["app"], plan["entry"] = folder, module_entry(folder, module)
        else:
            plan["then"] = launcher_script(path)
            if plan["then"]:
                folder = os.path.dirname(plan["then"])
    if plan["app"] is None and not plan["module"] and not is_loose(folder):
        plan["app"] = folder
    shown = plan["app"] or path
    plan["name"] = via or os.path.basename(shown.rstrip("\\/"))
    return plan


def _gather(plan):
    """(files to read, notes about what a cap left out) for one plan."""
    notes, singles = [], [p for p in (plan["start"], plan["entry"], plan["then"]) if p]
    singles = [p for p in singles if is_code_file(p) and rea_tool.inside_allowed(p)]
    walked, deep, stopped = [], False, False
    if plan["app"]:
        walked, deep, stopped = _walk(plan["app"])
    files, keys, big, more = [], set(), 0, 0
    for path in singles + sorted(walked, key=lambda p: _sort_key(p, plan["app"])):
        if _key(path) in keys:
            continue
        keys.add(_key(path))
        if len(files) >= MAX_FILES:
            more += 1
        elif _size(path) > MAX_BYTES:
            big += 1
        else:
            files.append(path)
    if big:
        many = big != 1
        notes.append(
            f"{big} code file{'s' if many else ''} over 1 MB {'were' if many else 'was'} left out."
        )
    if more:
        notes.append(
            f"Only {MAX_FILES} code files were read; {more:,} more were left out by that limit."
        )
    if stopped:
        notes.append("The app's folder is very large, so some of it was left out.")
    if deep:
        notes.append(f"Folders more than {MAX_DEPTH} levels deep were left out.")
    return files, notes


def _size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return MAX_BYTES + 1


def _is_test(rel):
    parts = rel.lower().split("/")
    name = parts[-1]
    stem = os.path.splitext(name)[0]
    return (
        any(p in ("tests", "test", "__tests__", "spec") for p in parts[:-1])
        or name.startswith("test_") or stem.endswith("_test") or ".test." in name
        or ".spec." in name
    )  # fmt: skip


def _rel(path, app):
    """A file's path relative to the app folder with forward slashes, else its file name."""
    if app and _within(path, _key(app)):
        return os.path.relpath(path, app).replace("\\", "/")
    return os.path.basename(path)


def _sort_key(path, app):
    rel = _rel(path, app)
    return _is_test(rel), rel.lower()


# ---- Reading one file ----


def _describe(text, language, tree):
    """A file's first docstring line, else its first comment line, else ""."""
    if tree is not None:
        doc = ast.get_docstring(tree)
        if doc and doc.strip():
            return doc.strip().splitlines()[0]
    marks = _COMMENT_MARKS.get(language, ())
    for line in text.splitlines()[:200]:
        bare = line.strip()
        lowered = bare.lower()
        if not bare or bare.startswith("#!") or re.match(r"#.*coding[:=]", lowered):
            continue
        for mark in marks:
            if lowered.startswith(mark):
                rest = bare[len(mark):].strip().strip("*/#>").strip()
                if rest:
                    return rest
                break
    return ""


def _parse(text):
    """The `ast` tree of Python text, or None when it will not parse. Never runs it."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return ast.parse(text)
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            return None


def _imports(tree):
    """Top-level names a Python file imports (relative imports left out)."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
            names.add(node.module.split(".")[0])
    return names


def _read_file(path, app):
    """What the report needs from one code file."""
    text = _read_text(path) or ""
    ext = os.path.splitext(path)[1].lower()
    language = _LANGUAGES.get(ext, "")
    tree = _parse(text) if language == "Python" else None
    return {
        "path": path, "rel": _rel(path, app), "language": language,
        "lines": len(text.splitlines()), "python": language == "Python",
        "about": _describe(text, language, tree), "imports": _imports(tree) if tree else set(),
    }  # fmt: skip


def _quote(path):
    """The first lines of a file as a fenced block, values hidden and nothing able to escape."""
    text = _read_text(path) or ""
    lines = [rea_tool.neutral(hide_secret(line))[:300] for line in text.splitlines()]
    return ["```", *lines[:QUOTED_LINES], "```"]


# ---- The report ----


def _kind(plan, read):
    """The app's kind in plain words, for example "Python app"."""
    if plan["module"]:
        return "Python app"
    start_language = _LANGUAGES.get(os.path.splitext(plan["start"] or "")[1].lower())
    if start_language and start_language != "Windows batch":
        return f"{start_language} app"
    counts = Counter(f["language"] for f in read if f["language"])
    others = [lang for lang, _n in counts.most_common() if lang != "Windows batch"]
    return f"{(others or ['Windows batch'])[0]} app"


def _how_it_starts(plan):
    steps = []
    if plan["via"]:
        steps.append(f'the shortcut "{rea_tool.plain_line(plan["via"], 120)}"')
    if plan["start"]:
        steps.append(rea_tool.plain_line(os.path.basename(plan["start"]), 120))
    if plan["module"]:
        steps.append(f"the Python package {rea_tool.plain_line(plan['module'], 120)}")
    elif plan["then"]:
        steps.append(rea_tool.plain_line(_rel(plan["then"], plan["app"]), 120))
    if not steps:
        return "no start file was found"
    return ", which starts ".join(steps)


def outside_imports(read):
    """Imported names that are neither Python's own library nor the app's own files."""
    own = set()
    for f in read:
        if f["python"]:
            parts = f["rel"].split("/")
            own.update(parts[:-1])
            own.add(os.path.splitext(parts[-1])[0])
    # what only the tests import is not something the app itself relies on
    used = set().union(*(f["imports"] for f in read if f["python"] and not _is_test(f["rel"])))
    standard = set(sys.stdlib_module_names) | {"__main__"}
    return sorted((n for n in used - own - standard if n), key=str.lower)


def _start_section(plan, kept):
    """The start file's first lines (and the package it starts); only files the read kept."""
    kept = {_key(path) for path in kept}
    plan = dict(plan)
    for which in ("start", "entry"):
        if plan[which] and _key(plan[which]) not in kept:
            plan[which] = None
    lines = ["", "## Start file"]
    if plan["start"]:
        name = rea_tool.plain_line(_rel(plan["start"], plan["app"]), 200)
        lines += [f"The first lines of {name} (at most {QUOTED_LINES}):", *_quote(plan["start"])]
    if plan["entry"]:
        name = rea_tool.plain_line(_rel(plan["entry"], plan["app"]), 200)
        package = rea_tool.plain_line(plan["module"], 120)
        lines += [
            f"It starts the Python package {package}. The first lines of {name} "
            f"(at most {QUOTED_LINES}):",
            *_quote(plan["entry"]),
        ]  # fmt: skip
    if not plan["start"] and not plan["entry"]:
        lines.append(
            "No start file was found (a .bat or .cmd file at the top of the folder, "
            "__main__.py, main.py, app.py or server.py)."
        )
    return lines


def _report(plan, read, notes, kind):
    total = sum(f["lines"] for f in read)
    where = plan["app"] or plan["start"] or plan["entry"]
    lines = [
        f"**Target:** {rea_tool.plain_line(where, 500)}",
        f"**Read at:** {time.strftime('%Y-%m-%d %H%M')}",
        "",
        "## Overview",
        f"- Kind: {kind}",
        f"- How it starts: {_how_it_starts(plan)}",
        f"- Code files: {len(read):,}, with {total:,} lines in all",
        "",
        "## Main parts",
    ]
    for f in read[:MAX_LISTED]:
        about = rea_tool.plain_line(hide_secret(f["about"]), 160)
        count = f"{f['lines']:,} line{'s' if f['lines'] != 1 else ''}"
        lines.append(
            f"- {rea_tool.plain_line(f['rel'], 200)} ({count})" + (f": {about}" if about else "")
        )
    if len(read) > MAX_LISTED:
        lines.append(f"- And {len(read) - MAX_LISTED:,} more code files, not listed here.")
    if any(f["python"] for f in read):
        names = [rea_tool.plain_line(n, 80) for n in outside_imports(read)]
        lines += ["", "## What it relies on from outside"]
        lines += [f"- {n}" for n in names] or ["- Nothing beyond Python itself and the app."]
    lines += _start_section(plan, [f["path"] for f in read])
    lines += ["", "## What this read cannot show", (
        "The app was never run or loaded: its code files were read as text only. This does not "
        "show what it does when it runs, the settings or data it uses, or anything it downloads "
        "or makes later."
    )]  # fmt: skip
    if notes:
        lines += ["", "## Notes", *[f"- {rea_tool.plain_line(n)}" for n in notes]]
    return "\n".join(lines), total


def read_app(lead):
    """Read one plain-code app as text and save the report. Returns read_program's result dict.

    `lead` says what was found: {"kind": "folder" | "script" | "module", "path": the folder, the
    script or the package's start file, "via": the shortcut's name or None; for "module" also
    "module": the package and "base": the folder it is started from}. Nothing is ever run."""
    plan = _plan(lead)
    if isinstance(plan, str):
        return {"ok": False, "note": plan}
    if not rea_tool.read_lock.acquire(blocking=False):
        return {"ok": False, "note": "A program read is already running."}
    try:
        files, notes = _gather(plan)
        if not files:
            return {"ok": False, "note": "I found no code files there that I could read."}
        read = [_read_file(path, plan["app"]) for path in files]
        kind = _kind(plan, read)
        report, total = _report(plan, read, notes, kind)
        where = plan["app"] or plan["start"] or plan["entry"]
        saved = rea_tool.save_report(where, report)
    finally:
        rea_tool.read_lock.release()
    count = len(read)
    summary = (
        f"I read {rea_tool.plain_line(plan['name'], 120)} (a {kind}): {count:,} code "
        f"file{'s' if count != 1 else ''} and {total:,} line{'s' if total != 1 else ''}. "
        "The full report is saved."
    )
    log.info("Plain-code read of %s saved to %s", where, saved)
    return {
        "ok": True, "path": where, "summary_line": summary, "report_markdown": report,
        "report_file": saved,
    }  # fmt: skip
