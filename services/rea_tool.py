"""Reverse Engineer for programs and apps: run the real tool (REA with Ghidra) on one file and report what it found.

What this does and does not do: it never runs, opens or installs the program it reads. It calls the real tool's own
command line (`rea analyze`, `rea inspect-pe-imports`, `rea decompile`), one command at a time, each a short-lived
process that is stopped with its children when it finishes or runs too long. One read at a time. A path must be inside
the folders in ALLOWED_ROOTS. The full report is saved as a file in the reports folder (R-REV-07 to R-REV-11,
Developer Guide 13.18). A website address still goes through services/rea.py.
A name is looked for among the shortcuts, then program files, then the projects folder. An app
made of scripts (no built program) is read as text by services/rea_source.py (CL-347)."""

import contextlib
import ctypes
import glob
import hashlib
import json
import logging
import os
import re
import subprocess
import threading
import time

import settings
from util.action_marks import without_action_marks, without_equals_runs

log = logging.getLogger("assistant.rea_tool")

HOME = os.path.expanduser("~")
ALLOWED_ROOTS = tuple(
    root
    for root in (HOME, os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"))
    if root
)
SEARCH_ROOTS = tuple(
    os.path.join(HOME, sub) for sub in ("Downloads", "Desktop", "tools", "Documents", r"AppData\Local\Programs")
) + tuple(root for root in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")) if root)


def _shell_folder(csidl, fallback):
    """A folder as Windows reports it (it may be redirected, for example into OneDrive)."""
    try:
        buffer = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buffer) == 0:
            return buffer.value or fallback
    except (AttributeError, OSError, ValueError, TypeError):
        pass
    return fallback


def _env_path(name, *parts):
    base = os.environ.get(name)
    return os.path.join(base, *parts) if base else None


_START_MENU = ("Microsoft", "Windows", "Start Menu", "Programs")
DESKTOP = _shell_folder(0x0010, os.path.join(HOME, "Desktop"))
DOCUMENTS = _shell_folder(0x0005, os.path.join(HOME, "Documents"))
PUBLIC_DESKTOP = _shell_folder(0x0019, _env_path("PUBLIC", "Desktop"))
SHORTCUT_DIRS = tuple(dict.fromkeys(
    folder for folder in (
        DESKTOP, PUBLIC_DESKTOP, _shell_folder(0x0002, _env_path("APPDATA", *_START_MENU)),
        _shell_folder(0x0017, _env_path("ProgramData", *_START_MENU)),
    ) if folder
))  # fmt: skip
PROJECT_ROOTS = (os.path.join(HOME, "projects"),)
LOOSE_DIRS = tuple(p for p in (DESKTOP, DOCUMENTS, PUBLIC_DESKTOP) if p)  # loose scripts sit here
INTERPRETERS = {
    "python", "pythonw", "python3", "py", "pyw", "powershell", "pwsh", "cmd", "node", "wscript",
    "cscript",
}  # fmt: skip
SHORTCUTS_PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$sh = New-Object -ComObject WScript.Shell
$out = foreach ($d in ($env:ASSISTANT_REA_LNK_DIRS -split '\|')) {
  if ($d -and (Test-Path -LiteralPath $d)) {
    foreach ($i in (Get-ChildItem -LiteralPath $d -Recurse -Force -Filter *.lnk)) {
      $s = $sh.CreateShortcut($i.FullName)
      [pscustomobject]@{ name = $i.BaseName; path = $i.FullName; target = [string]$s.TargetPath;
        args = [string]$s.Arguments; workdir = [string]$s.WorkingDirectory }
    }
  }
}
if ($null -eq $out) { '[]' } else { ConvertTo-Json -InputObject @($out) -Compress }
"""
REPORTS_DIR = None  # a folder named here wins over settings.REA_REPORTS_DIR, read at each save
PROGRAM_EXTENSIONS = (".exe", ".dll", ".sys", ".apk", ".asar", ".jar", ".msi", ".so")
PE_EXTENSIONS = (".exe", ".dll", ".sys")
NO_SITE_ENDS = (".pdf", ".lnk", ".docx", ".xlsx", ".pptx", ".txt")  # files; no site ends so
SKIP_DIRS = {"node_modules", ".git", ".venv", "$recycle.bin", "windowsapps", "__pycache__"}
MAX_DEPTH, MAX_VISITED = 4, 30000
FIRST_DOWNLOAD_SECONDS = 240
# The tool and its own add-ons, locked to exact versions by package-lock.json (installed with `npm ci`).
LOCKED_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rea-tool")


def locked_dirs():
    """Where rea-tool is looked for, in order: the rea-tool in your tools folder when it is there, then the
    program's own LOCKED_DIR."""
    found = []
    try:
        from util import personal

        program = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        tools = personal.tools_folder(program)
        if tools and os.path.isdir(os.path.join(tools, "rea-tool")):
            found.append(os.path.join(tools, "rea-tool"))
    except Exception as exc:  # noqa: BLE001  your tools folder is unreadable: the program's copy still works
        log.warning("rea-tool in your tools folder was not looked at: %s", exc)
    return [*found, LOCKED_DIR]


_clock = time.monotonic  # one read's steps share one time limit (tests replace this)

read_lock = threading.Lock()

# What a request names (R-NDX-15). An address is its site's name, its port, and all that follows a
# "/", "?" or "#"; the whole word has to be one. With http:// in front any name will do.
ASK_WHICH = "Which site or program do you want me to read?"
END_MARKS = ".,!?;:"
# A letter of any language, a digit, "-" or "_". One set each, so a long word is judged at once.
_LETTER = r"[^\x00-,./:-@\[-^`{-\x7f]"
_PLAIN_LETTER = r"[^\x00-,./:-@\[-`{-\x7f]"  # the last two parts have no "_": "my_notes.txt"
_FULL_ADDRESS = re.compile(
    rf"https?://(?:{_LETTER}+(?:\.{_LETTER}+)*\.?|\[[0-9a-f:.]+\])(?::\d+)?(?:[/?#].*)?$", re.I
)
_SHORT_ADDRESS = re.compile(  # digits only at the end are a version ("3.10"), or 192.168.1.5
    rf"(?!-)(?:(?:{_LETTER}+\.)*{_PLAIN_LETTER}+\.(?!\d+(?:[:/?#]|$)){_PLAIN_LETTER}+"
    r"|\d{1,3}(?:\.\d{1,3}){3})(?::\d+)?(?:[/?#]\S*)?$",
    re.I,
)
# Looks like an address, but is none she can open: another kind, an e-mail address or a sign-in,
# and "localhost" with nothing that says whether http or https is meant.
_NO_PAGE = re.compile(
    r"(?![a-z]:)[^\s/?#]*://|[^\s/?#\\@]+@[^\s/?#\\]+\.|localhost(?:[:/?#]|$)", re.I
)
# With more words after it a name without a dot is a part of one: "https://my site.example".
_CUT_SHORT = re.compile(r"https?://(?!localhost\b)[^./?#\[]*(?:[/?#]|$)", re.I)
_SITE_IN_PY = re.compile(r"\.(?:com|org|net|gov|edu)\.py$", re.I)  # .py is also a country
_WORD_DOT = re.compile(r"\s+dot\s+", re.I)
_WORD_SLASH = re.compile(r"\s+slash\s+", re.I)
_POLITE = re.compile(r"^please(?:[\s,]+|$)|[\s,]+(?:for\s+me|please|now)$", re.I)
_WRAPS = ('""', "''", "()", "[]", "{}", "<>", "“”", "‘’", "«»")
# The one end mark that is kept in a sentence: "https://a.example/Name_Inc." may have it itself.
_OWN_FULL_STOP = re.compile(r"https?://[^\s/?#]+/[^\s?#]*[^\s?#)\]}>\"'”’»]\.$", re.I)


def neutral(text):
    """Text read from a target with action tags, "===" markers and code fences made harmless (it stays data)."""
    return without_action_marks(without_equals_runs(str(text)).replace("```", "'''"))


def plain_line(text, limit=300):
    """One line of text read from a target, safe to put in a report or a note: one line, no action tags, capped."""
    if text is None:
        return ""
    return neutral(" ".join(str(text).split()))[:limit]


def reset_for_tests():
    """Free the one-read lock, so one test never leaves another blocked."""
    with contextlib.suppress(RuntimeError):
        read_lock.release()


def _is_file_name(text):
    """Tell whether a text is the file name or path of a program or a script."""
    from services import rea_source  # noqa: PLC0415 (rea_source imports this module)

    if re.search(r"[?#]", text):
        return False
    script = rea_source.is_code_file(text) and "/" not in text and not _SITE_IN_PY.search(text)
    document = "/" not in text and text.lower().endswith(NO_SITE_ENDS)
    return script or document or text.lower().endswith(PROGRAM_EXTENSIONS)


def classify_target(text, site_only=False):
    """"web" for a website address, "program" for a name or a path, and "ask" for neither.

    A mark at the end decides nothing: "ghelper.exe?" is a program, "example.com." is not. A name
    ending in .so may be a file or a site; site_only takes it for a site."""
    text = (text or "").strip().rstrip(END_MARKS)
    if _FULL_ADDRESS.match(text):
        return "web"
    if not text or _NO_PAGE.match(text):
        return "ask"
    is_file = _is_file_name(text) and not (site_only and text.lower().endswith(".so"))
    return "web" if _SHORT_ADDRESS.match(text) and not is_file else "program"


def _named(kind, text, said):
    """(kind, the address to open or the name to look for). `said` is the text as it was given."""
    if kind == "web":
        return kind, text if re.match("https?://", text, re.I) else "https://" + text
    if kind == "program" and not _is_file_name(text):
        text = said.strip().rstrip(".,?;:")  # "Yahoo!" may be the name itself
        text = re.sub(r"[\s,]+please[.!?]*$", "", text, flags=re.I)
    return kind, text


def typed_target(text):
    """What was typed alone, on the card: ("web", address), ("program", name) or ("ask", ...).

    An address is taken as it stands; only a mark right after its name or port is dropped."""
    kind, bare = classify_target(text), text.strip().rstrip(END_MARKS)
    as_typed = kind == "web" and re.search(r"[/?#]", bare.split("://", 1)[-1])
    return _named(kind, text.strip() if as_typed else bare, text)


def _unwrapped(text):
    """Text from a sentence without its end marks, the quotes or brackets round it and "please".

    A closing bracket that has its opening one inside the text stays."""
    before = None
    while text != before:
        before = text
        text = _POLITE.sub("", text.strip())
        if not _OWN_FULL_STOP.match(text):
            text = text.rstrip(END_MARKS)
        for opening, closing in _WRAPS:
            if text.startswith(opening) and (text.endswith(closing) or closing not in text[1:]):
                text = text[1:]
            opened = 0 if opening == closing else text.count(opening)
            if text.endswith(closing) and text.count(closing) > opened:
                text = text[:-1]
    return text


def spoken_target(text, site_only=False):
    """What a sentence names after its command, spoken or typed; the answer is as typed_target's.

    Of several words an address in full is the one that counts, or the first word that is no
    program when only a site can be meant (site_only)."""
    said = _WORD_SLASH.sub("/", _WORD_DOT.sub(".", text.strip()))
    named = _unwrapped(said)
    if " " in named:
        words = [word for word in map(_unwrapped, named.split()) if word]
        found = [w for w in words if "://" in w
                 or (site_only and classify_target(w, site_only) != "program")]
        named = found[0] if found else named
        if found and _CUT_SHORT.match(named):
            return "ask", named
    return _named(classify_target(named, site_only), named, said)


def inside_allowed(path):
    real = os.path.realpath(path).lower()
    return any(real.startswith(os.path.realpath(root).lower() + os.sep) for root in ALLOWED_ROOTS)


def _norm(name):
    """A name for matching: lower case, a trailing .exe dropped, spaces, - and _ alike."""
    text = str(name or "").strip().lower().removesuffix(".exe")
    return re.sub(r"[\s_-]+", " ", text).strip()


def read_shortcuts():
    """Every shortcut (.lnk) under SHORTCUT_DIRS: [{name, path, target, args, workdir}].

    The only step that asks Windows: a short PowerShell script reads each shortcut. The folders
    go in through an environment variable, never into the script. [] when it cannot be asked."""
    folders = [folder for folder in SHORTCUT_DIRS if folder]
    if not folders:
        return []
    try:
        run = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", SHORTCUTS_PS],
            capture_output=True, text=True, encoding="utf-8-sig", errors="replace", timeout=60,
            creationflags=subprocess.CREATE_NO_WINDOW,
            env={**os.environ, "ASSISTANT_REA_LNK_DIRS": "|".join(folders)},
        )  # fmt: skip
        data = json.loads(run.stdout.strip() or "[]")
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        log.info("The shortcuts could not be read: %s", plain_line(exc, 200))
        return []
    rows = data if isinstance(data, list) else [data]
    keys = ("name", "path", "target", "args", "workdir")
    return [{k: str(row.get(k) or "") for k in keys} for row in rows if isinstance(row, dict)]


def _follow(shortcut):
    """Where one shortcut leads, as a lead dict for read_program, or None when it leads nowhere."""
    from services import rea_source  # noqa: PLC0415 (rea_source imports this module)

    target = rea_source.expand_env(shortcut.get("target") or "").strip().strip('"')
    if not target:
        return None
    via = shortcut.get("name") or None
    workdir = rea_source.expand_env(shortcut.get("workdir") or "").strip().strip('"')
    if os.path.isabs(target) and os.path.isdir(target):
        return {"kind": "folder", "path": os.path.abspath(target), "via": via}
    if os.path.splitext(os.path.basename(target))[0].lower() in INTERPRETERS:
        return _follow_interpreter(target, shortcut.get("args") or "", workdir, via)
    if not (os.path.isabs(target) and os.path.isfile(target)):
        return None
    kind = "script" if rea_source.is_code_file(target) else "program"
    return {"kind": kind, "path": os.path.abspath(target), "via": via}


def _follow_interpreter(target, args, workdir, via):
    """A shortcut to python, powershell, cmd, node and so on leads to the script it is handed.

    `-m package` is looked for in the working folder (else the target's folder), and so is a
    script given without a full path. With no script at all, the interpreter is the program."""
    from services import rea_source  # noqa: PLC0415 (rea_source imports this module)

    words = rea_source.split_command(rea_source.expand_env(args))
    bases = [b for b in (workdir, os.path.dirname(target)) if b and os.path.isabs(b)]
    for i, word in enumerate(words):
        if word == "-m" and i + 1 < len(words):
            for base in bases:
                entry = rea_source.module_entry(base, words[i + 1])
                if entry:
                    return {
                        "kind": "module", "path": entry, "base": os.path.abspath(base),
                        "module": words[i + 1], "via": via,
                    }  # fmt: skip
            return None
        if rea_source.is_code_file(word):
            paths = [word] if os.path.isabs(word) else [os.path.join(b, word) for b in bases]
            for path in paths:
                if os.path.isfile(path):
                    return {"kind": "script", "path": os.path.abspath(path), "via": via}
            return None
    if os.path.isabs(target) and os.path.isfile(target):
        return {"kind": "program", "path": target, "via": via}
    return None


def _typed(path):
    """The lead for a full path the person gave: a folder of code, a script, a shortcut, a file."""
    from services import rea_source  # noqa: PLC0415 (rea_source imports this module)

    if os.path.isdir(path):
        return {"kind": "folder" if rea_source.has_code(path) else "program", "path": path}
    if path.lower().endswith(".lnk") and inside_allowed(path):
        here = os.path.normcase(path)
        stem = _norm(os.path.splitext(os.path.basename(path))[0])
        shortcuts = [s for s in read_shortcuts() if isinstance(s, dict)]
        match = [s for s in shortcuts if s.get("path") and os.path.normcase(s["path"]) == here]
        for shortcut in match or [s for s in shortcuts if _norm(s.get("name")) == stem]:
            lead = _follow(shortcut)
            if lead:
                return lead
        return {"note": "I could not tell where that shortcut leads. Give me the path of the file "
                "it opens."}  # fmt: skip
    if rea_source.is_code_file(path):
        return {"kind": "script", "path": path}
    return {"kind": "program", "path": path}


def _project_match(wanted):
    """(the projects folder with exactly that name, the nearest one); both must hold code."""
    from services import rea_source  # noqa: PLC0415 (rea_source imports this module)

    exact, near = None, []
    for root in PROJECT_ROOTS:
        try:
            names = sorted(os.listdir(root), key=str.lower)
        except OSError:
            continue
        for name in names:
            path = os.path.join(root, name)
            if _norm(name) == wanted:
                if exact is None and rea_source.has_code(path):
                    exact = path
            elif _norm(name).startswith(wanted):
                near.append(path)
    near.sort(key=lambda p: len(os.path.basename(p)))
    return exact, next((p for p in near if rea_source.has_code(p)), None)


def _locate(name):
    """(lead or None, other matches, the nearest other name or None) for a name or a full path.

    The order for a bare name: a shortcut with that name, a program file with that name, a
    folder with that name in PROJECT_ROOTS that holds code. A lead is a dict: its "kind" is
    "program", "folder", "script" or "module", and "path" is what it leads to."""
    name = (name or "").strip().strip('"')
    if os.path.isabs(name) and (os.path.isfile(name) or os.path.isdir(name)):
        return _typed(os.path.abspath(name)), 0, None
    wanted = _norm(name)
    if not wanted:
        return None, 0, None
    shortcuts = [s for s in read_shortcuts() if isinstance(s, dict)]
    for shortcut in shortcuts:
        if _norm(shortcut.get("name")) == wanted:
            lead = _follow(shortcut)
            if lead:
                return lead, 0, None
    path, others, near_file = _program_search(wanted)
    if path:
        return {"kind": "program", "path": path}, others, None
    folder, near_folder = _project_match(wanted)
    if folder:
        return {"kind": "folder", "path": folder}, 0, None
    near_names = sorted(
        (str(s.get("name")) for s in shortcuts if (s.get("target") or "").strip()
         and _norm(s.get("name")) != wanted and _norm(s.get("name")).startswith(wanted)),
        key=len,
    )  # fmt: skip
    nearest = near_names[0] if near_names else (near_file or near_folder)
    return None, 0, (os.path.basename(nearest) if nearest else None)


def find_program(name):
    """Find what a name or a full path means: (path, other matches, the nearest name or None).

    Only a full path is taken as it is: a bare name is never looked up in the folder her server
    runs from. A name with no exact match gives no path, only the nearest shortcut, program file
    or projects folder that starts with it, so she asks before reading it."""
    lead, others, nearest = _locate(name)
    return (lead or {}).get("path"), others, nearest


def _program_search(wanted):
    """Today's search of SEARCH_ROOTS for a program file: (path, other matches, nearest path)."""
    exact, near, visited = [], [], 0
    for root in SEARCH_ROOTS:
        if not os.path.isdir(root):
            continue
        base_depth = root.rstrip("\\/").count(os.sep)
        for folder, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
            if folder.count(os.sep) - base_depth >= MAX_DEPTH:
                dirs[:] = []
            for file in files:
                visited += 1
                stem, ext = os.path.splitext(file)
                if ext.lower() not in PROGRAM_EXTENSIONS:
                    continue
                if _norm(stem) == wanted:
                    exact.append(os.path.join(folder, file))
                elif _norm(stem).startswith(wanted):
                    near.append(os.path.join(folder, file))
            if visited > MAX_VISITED:
                break
    if exact:
        found = sorted(exact, key=len)
        return found[0], len(found) - 1, None
    return None, 0, (sorted(near, key=len)[0] if near else None)


def _installed_command():
    """The command for the pinned version already on this computer, or None."""
    pattern = os.path.expandvars(r"%LOCALAPPDATA%\npm-cache\_npx\*\node_modules\rea-agents")
    locked = [os.path.join(d, "node_modules", "rea-agents") for d in locked_dirs()]
    for folder in [*locked, *glob.glob(pattern)]:
        try:
            with open(os.path.join(folder, "package.json"), encoding="utf-8") as handle:
                if json.load(handle).get("version") != settings.REA_TOOL_VERSION:
                    continue
        except (OSError, ValueError):
            continue
        script = os.path.join(folder, "scripts", "rea.mjs")
        if os.path.isfile(script):
            return ["node", script]
    return None


def launcher_command():
    """The command that starts the real tool: node and its script, from the locked install first, else the npx cache."""
    for _ in range(2):
        command = _installed_command()
        if command:
            return command
        _first_download()
    command = _installed_command()
    if command:
        return command
    raise OSError("The real Reverse Engineer tool is not installed.")


def _first_download():
    """Install the pinned version once: from the lock file when there is one, else from npm's cache.

    On a timeout the whole tree (cmd, npx and npm's own children) is stopped, and the note is plain words."""
    lock = next((d for d in locked_dirs()
                 if os.path.isfile(os.path.join(d, "package-lock.json"))), None)
    if lock:
        command = ["cmd.exe", "/d", "/c", "npm", "ci", "--no-audit", "--no-fund", "--prefix", lock]
    else:
        command = ["cmd.exe", "/d", "/c", "npx", "-y", f"rea-agents@{settings.REA_TOOL_VERSION}", "--help"]
    proc = subprocess.Popen(
        command,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )  # fmt: skip
    try:
        proc.communicate(timeout=FIRST_DOWNLOAD_SECONDS)
    except subprocess.TimeoutExpired:
        taskkill_tree(proc.pid)
        with contextlib.suppress(Exception):
            proc.kill()
        raise OSError("The tool's first download took too long and was stopped.") from None


def taskkill_tree(pid):
    subprocess.run(
        ["taskkill", "/PID", str(pid), "/T", "/F"],
        capture_output=True, check=False, creationflags=subprocess.CREATE_NO_WINDOW,
    )  # fmt: skip


def run_tool(args, timeout=None):
    """Run one command of the real tool and return (True, its JSON answer) or (False, a short plain note)."""
    timeout = timeout or settings.REA_TOOL_TIMEOUT_SECONDS
    try:
        command = launcher_command() + list(args) + ["--format", "json"]
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    env = dict(os.environ, GHIDRA_INSTALL_DIR=settings.REA_GHIDRA_DIR, JAVA_HOME=settings.REA_JAVA_HOME)
    try:
        proc = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, env=env,
            text=True, encoding="utf-8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW,
        )  # fmt: skip
    except OSError as exc:
        return False, f"The tool could not start: {plain_line(exc.strerror or exc, 200)}."
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        taskkill_tree(proc.pid)
        with contextlib.suppress(Exception):
            proc.kill()
        return False, "The tool took too long and was stopped."
    try:
        parsed = json.loads(out)
    except ValueError:
        parsed = None
    if not isinstance(parsed, dict):
        if proc.returncode != 0:
            last = (err or "").strip().splitlines()[-1:] or [""]
            log.info("Reverse Engineer tool stopped with exit code %s: %s", proc.returncode, plain_line(last[0]))
            return False, f"The tool stopped with an error (exit code {proc.returncode}) and gave no answer I could read."
        return False, "The tool gave an answer I could not read."
    if proc.returncode != 0 or _answer_is_an_error(parsed):
        return False, plain_line(parsed.get("message") or parsed.get("error") or "The tool reported an error.")
    return True, parsed


def _answer_is_an_error(parsed):
    """Tell whether an answer that came with exit code 0 still says it failed (the tool's own error shapes)."""
    return (
        bool(parsed.get("error"))
        or parsed.get("ok") is False
        or str(parsed.get("status") or "").lower() in ("error", "failed")
    )


def _normalized(answer):
    return (answer or {}).get("normalized_result")


def _imports_section(answer):
    rows = _normalized(answer)
    rows = rows.get("imports") if isinstance(rows, dict) else None
    lines = []
    for dll in (rows if isinstance(rows, list) else [])[:40]:
        dll = dll if isinstance(dll, dict) else {"name": dll}
        functions = dll.get("functions") if isinstance(dll.get("functions"), list) else []
        names = [plain_line(f.get("name") if isinstance(f, dict) else f, 120) for f in functions]
        names = [n for n in names if n]
        shown = ", ".join(names[:8]) + (f", and {len(names) - 8} more" if len(names) > 8 else "")
        lines.append(f"- **{plain_line(dll.get('name'), 120)}** ({len(names)}): {shown}")
    return lines or ["- None listed."]


def _build_report(path, size, digest, analyze, imports, entry, notes):
    overview = _normalized(analyze)
    overview = overview if isinstance(overview, dict) else {}
    lines = [
        f"**Target:** {plain_line(path, 500)}",  # whoever made the file chose its name
        f"**Read at:** {time.strftime('%Y-%m-%d %H%M')}",
        f"**Size:** {size:,} bytes",
        f"**SHA-256:** {digest}",
        "",
        "## Overview",
        f"- Functions found: {plain_line(overview.get('procedure_count', 'unknown'), 40)}",
        f"- Strings found: {plain_line(overview.get('string_count', 'unknown'), 40)}",
        f"- Sections: {plain_line(overview.get('segment_count', 'unknown'), 40)}",
    ]
    segments = overview.get("segments") if isinstance(overview.get("segments"), list) else []
    for seg in [seg for seg in segments if isinstance(seg, dict)][:12]:
        size = seg.get("length")
        size = f"{size:,} bytes" if isinstance(size, int) else "size unknown"
        lines.append(f"  - {plain_line(seg.get('name'), 120)}: {size}")
    if imports is not None:
        lines += ["", "## Imports (what it asks Windows for)", *_imports_section(imports)]
    if entry:
        text = entry if isinstance(entry, str) else json.dumps(entry, indent=1)
        code = [neutral(line) for line in text.strip().splitlines()[:80]]
        lines += ["", "## Start routine (decompiled)", "```", *code, "```"]
    lines += ["", "## What this read cannot show", (
        "This is a static read: the program was never run. It does not show what the program does at run time, "
        "files it unpacks later, or anything that depends on its inputs."
    )]
    if notes:
        lines += ["", "## Notes", *[f"- {plain_line(n)}" for n in notes]]
    return "\n".join(lines)


DECOMPILER_NOTE = (
    "Decompiling needs two free programs this computer does not have yet: Ghidra 12.1.4 and a "
    "Java 21 JDK, in the tools folder in your user folder. Setup downloads them when Reverse "
    "Engineer is ticked; open Settings and press Save to try again. The rest of this read "
    "works without them."
)


def _decompiler_here():
    """Tell whether the two free programs the decompile step needs are in their folders."""
    return os.path.isdir(settings.REA_GHIDRA_DIR) and os.path.isdir(settings.REA_JAVA_HOME)


def read_program(target, tool=None):
    """Read one program or app. Returns a result dict; never runs the program.

    A built program is read by the real tool. An app made of scripts is read as text by
    services/rea_source.py, which never calls the real tool."""
    tool = tool or run_tool
    lead, others, nearest = _locate(target)
    if lead is None and nearest:
        return {
            "ok": False,
            "note": f"I found no program called {plain_line(target)!r}. "
            f"The nearest is {plain_line(nearest, 120)}. "
            "Do you mean that one? Say its full name or give me the file's path.",
        }
    if lead is None:
        return {
            "ok": False,
            "note": f"I could not find a program called {plain_line(target)!r}. "
            "Give me the file's path.",
        }
    if lead.get("note"):
        return {"ok": False, "note": lead["note"]}
    path = lead["path"]
    if not inside_allowed(path):
        return {"ok": False, "note": "That file is outside the folders I am allowed to read."}
    if lead["kind"] != "program":
        from services import rea_source  # noqa: PLC0415 (rea_source imports this module)

        return rea_source.read_app(lead)
    if not os.path.isfile(path):
        return {"ok": False, "note": "That is a folder, not a program file."}
    if not read_lock.acquire(blocking=False):
        return {"ok": False, "note": "A program read is already running."}
    try:
        notes = []
        limit = settings.REA_TOOL_TIMEOUT_SECONDS
        ends = _clock() + limit  # all three steps share one limit, so a read never runs three limits long

        def step(args, what):
            left = int(ends - _clock())
            if left <= 0:
                return False, f"there was no time left in the {limit // 60}-minute limit for {what}"
            return tool(args, timeout=left)

        ok, analyze = tool(["analyze", path], timeout=limit)
        if not ok:
            return {"ok": False, "note": f"The tool could not read it: {analyze}"}
        imports = None
        if path.lower().endswith(PE_EXTENSIONS):
            ok, got = step(["inspect-pe-imports", path], "the import list")
            imports = got if ok else None
            if not ok:
                notes.append(f"The import list could not be read: {got}")
        ok, entry = step(["decompile", path, "--procedure", "entry"], "the start routine")
        entry_text = _normalized(entry) if ok else None
        if not ok:
            notes.append(f"The start routine could not be decompiled: {entry}")
            if not _decompiler_here():
                notes.append(DECOMPILER_NOTE)
        try:
            with open(path, "rb") as handle:
                digest = hashlib.sha256(handle.read()).hexdigest()
            size = os.path.getsize(path)
        except OSError as exc:
            return {"ok": False, "note": f"I could not open the file: {plain_line(exc.strerror or exc, 200)}."}
        try:
            report = _build_report(path, size, digest, analyze, imports, entry_text, notes)
        except (TypeError, ValueError, AttributeError, KeyError):
            log.exception("Program read of %s: the tool's answer had an unexpected shape", path)
            return {"ok": False, "note": "The tool's answer was not in the shape I expected, so no report was made."}
        saved = save_report(path, report)
    finally:
        read_lock.release()
    overview = _normalized(analyze)
    overview = overview if isinstance(overview, dict) else {}
    other = f" ({others} other file{'s' if others != 1 else ''} had a similar name)" if others else ""
    summary = (
        f"I read {plain_line(os.path.basename(path))}{other}: "
        f"{plain_line(overview.get('procedure_count', '?'), 20)} functions "
        f"and {plain_line(overview.get('string_count', '?'), 20)} strings. The full report is saved."
    )
    log.info("Program read of %s saved to %s", path, saved)
    return {
        "ok": True, "path": path, "summary_line": summary, "report_markdown": report, "report_file": saved,
    }  # fmt: skip


def web_summary(page_url, port=None, tool=None, targets=None):
    """The real tool's read of the scripts and routes of one open debug-Chrome tab, as a short dict.

    Used by the website read while its tab is still open. Never fails the caller: a problem comes back as
    {"ok": False, "note": ...}."""
    import urllib.request  # noqa: PLC0415 (only the website read needs it)

    tool = tool or run_tool
    port = port or 9322
    endpoint = f"http://127.0.0.1:{port}"
    try:
        if targets is None:
            with urllib.request.urlopen(f"{endpoint}/json/list", timeout=10) as reply:
                targets = json.load(reply)
        match = [t for t in targets if t.get("type") == "page" and t.get("url") == page_url]
        match = match or [t for t in targets if t.get("type") == "page" and t.get("url", "").startswith(page_url)]
        if not match:
            return {"ok": False, "note": "The page's tab could not be found for the script read."}
        ok, answer = tool(["analyze-web-bundle", endpoint, match[0]["id"], "--detail", "complete"], timeout=120)
    except (OSError, ValueError) as exc:
        return {"ok": False, "note": f"The script read could not start: {exc}"}
    if not ok:
        return {"ok": False, "note": f"The script read failed: {answer}"}
    inventory = ((_normalized(answer) or {}).get("route_inventory")) or {}
    stats = inventory.get("statistics") or {}
    routes = []
    for route in (inventory.get("routes") or [])[:15]:
        text = (route.get("path") or route.get("pattern") or route) if isinstance(route, dict) else route
        routes.append(plain_line(text, 100))
    sources = [s for s in (inventory.get("sources") or []) if isinstance(s, dict) and s.get("url")]
    return {
        "ok": True,
        "scripts": stats.get("sources_seen", 0),
        "routes": stats.get("route_patterns", 0),
        "script_urls": [plain_line(s["url"], 300) for s in sources][:10],
        "route_paths": routes,
    }


def save_report(path, report):
    """Save a report in the reports folder of the settings as they are now; return the file."""
    folder = REPORTS_DIR or settings.REA_REPORTS_DIR
    os.makedirs(folder, exist_ok=True)
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.splitext(os.path.basename(path))[0])
    target = os.path.join(folder, f"{stem}_{time.strftime('%Y%m%d_%H%M')}.md")
    with open(target, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(report)
    return target
