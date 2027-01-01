"""The Storage cleaner behind the Storage card.

Two steps, always. scan_sync() only LOOKS: it measures and returns a preview. clean_sync() deletes, and only the items the
page names by id from that same preview; the page never sends a path. Each item is checked again just before it is
deleted (still where the preview said, inside the folders that kind of item may live in, not a junction or link, not on a
protected path). Nothing here needs Administrator and nothing asks for it: whatever cannot be listed or removed without it
is simply not offered, and a locked or in-use file is left alone, never forced.

The routes are in routes/maintenance.py. The person's own rules (the app folders to offer, the paths to protect) are in
cleaner-rules.json (settings.CLEANER_RULES)."""

import json
import logging
import os
import re
import secrets
import shutil
import stat
import subprocess
import threading
import time
from datetime import datetime

import settings
from appstate import audit_cache
from appstate import cleaner as state
from services import cleaner_history
from util.fsutil import can_delete_now, changed_since, dir_stats, is_reparse, path_is_reparse, tree_deletable
from util.jsonfile import read_json
from util.logutil import warn_once

log = logging.getLogger("assistant.cleaner")

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
busy = threading.Lock()  # one scan or clean at a time

THUMB_RE = re.compile(r"^(thumbcache|iconcache)_.*\.db$", re.I)
URL_RE = re.compile(r"^[a-z][a-z0-9+.-]*://", re.I)
# Folder names cleaner-rules.json may never offer, whatever it says: they hold programs, profiles and data in use.
NEVER_NAMES = {
    "google",
    "microsoft",
    "packages",
    "programs",
    "python",
    "npm",
    "ms-playwright",
    "anthropicclaude",
    "claude",
    "package cache",
    "ssh",
    "temp",
    "nvidia",
    "nvidia corporation",
    "windowsapps",
    "onedrive",
    # Browser and mail profiles, password stores, keys and sign-ins: deleting them signs the person out or loses data.
    "mozilla",
    "bravesoftware",
    "opera software",
    "vivaldi",
    "chromium",
    "thunderbird",
    "bitwarden",
    "1password",
    "keepass",
    "keepassxc",
    "dashlane",
    "lastpass",
    "gnupg",
    "github cli",
    "code",
    "cursor",
    "discord",
    "slack",
    "signal",
    "telegram desktop",
    "zoom",
}
MODULES = (
    ("windows", "Windows junk", "Things Windows rebuilds or no longer needs. Nothing here needs Administrator."),
    (
        "apps",
        "App and developer caches",
        "Cache folders of apps and developer tools, as named in cleaner-rules.json.",
    ),
    ("shortcuts", "Broken shortcuts", "Desktop and Start Menu shortcuts of yours whose target no longer exists."),
)
PUBLIC_FIELDS = ("id", "module", "label", "where", "bytes", "files", "note", "select")


# ---------------------------------------------------------------- paths and rules
def _env(name):
    return os.environ.get(name) or ""


def _norm(path):
    return os.path.normcase(os.path.abspath(path))


def _inside(child, parent):
    """True when `child` is `parent` or lies under it."""
    c, p = _norm(child), _norm(parent)
    return c == p or c.startswith(p.rstrip("\\/") + os.sep)


def _real(path):
    """`path` with every junction and link on the way resolved (and short 8.3 names made long), or `path` itself."""
    try:
        return os.path.realpath(path)
    except (OSError, ValueError):
        return path


def _real_name(root, name):
    """The name Windows really gives `name` under `root` (an 8.3 short name or a link resolved), in lower case."""
    return os.path.basename(_real(os.path.join(root, name)).rstrip("\\/")).lower()


def _forms(path):
    """`path` as written and with links resolved, so a junction higher up cannot lead a deletion into a protected
    folder."""
    return (path, _real(path))


def _inside_any(child_forms, parent_forms):
    """True when any form of the child is or lies under any form of the parent (both from _forms)."""
    return any(_inside(c, p) for c in child_forms for p in parent_forms)


def _app_roots():
    return {"LOCALAPPDATA": _env("LOCALAPPDATA"), "APPDATA": _env("APPDATA"), "PROGRAMDATA": _env("ProgramData")}


def builtin_protected():
    """Folders the cleaner never deletes, whatever a rule says: this install (its tools and data folders included), the
    notes folder, the saved tasks folder (while Tasks is unticked too) and the person's own library
    folders. These are protected, never read or assumed to hold anything."""
    home = os.path.expanduser("~")
    paths = [settings.PROJECT_ROOT, settings.LIVE_DATA_ROOT, settings.DATA_DIR, settings.NOTES_DIR, settings.HOME_MEDIA_DIR]
    paths += [os.path.join(home, n) for n in ("Documents", "Downloads", "Desktop", "Pictures", "Videos", "Music")]
    if settings.TASKS_SAVED_DIR:
        paths.append(settings.TASKS_SAVED_DIR)
    return paths


def resolve_is_running():
    """True when DaVinci Resolve is a running process. If that cannot be asked, true: nothing is offered unsafely."""
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq Resolve.exe", "/NH"],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=NO_WINDOW,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return True
    return "resolve.exe" in out.lower()


def _resolve_cache_rule(warnings):
    """The CacheClip folder the rules file names under "resolve_cache", or ''. Only a folder called CacheClip counts."""
    raw = read_json(settings.CLEANER_RULES, None)
    path = str((raw or {}).get("resolve_cache") or "").strip() if isinstance(raw, dict) else ""
    if not path:
        return ""
    path = os.path.expandvars(path)
    if os.path.basename(os.path.normpath(path)).lower() != "cacheclip":
        warnings.append("cleaner-rules.json: ignored resolve_cache (the folder must be called CacheClip).")
        return ""
    return path


def load_rules(warnings):
    """(protect paths, app folders) from cleaner-rules.json. An entry that is not valid is ignored with a warning."""
    raw = read_json(settings.CLEANER_RULES, None)
    if not isinstance(raw, dict):
        warnings.append("cleaner-rules.json is missing or unreadable, so no app folders are offered.")
        raw = {}
    protect = []
    for p in raw.get("protect") or []:
        if isinstance(p, str) and p.strip():
            protect.append(os.path.expandvars(p.strip()))
        else:
            warnings.append(f"cleaner-rules.json: ignored a protect entry that is not a path ({p!r}).")
    roots = _app_roots()
    folders = []
    for entry in raw.get("app_folders") or []:
        root = str(entry.get("root", "")).upper() if isinstance(entry, dict) else ""
        name = str(entry.get("name", "")).strip() if isinstance(entry, dict) else ""
        why = str(entry.get("why", "")) if isinstance(entry, dict) else ""
        if not roots.get(root):
            warnings.append(
                f"cleaner-rules.json: ignored '{name}' (root must be LOCALAPPDATA, APPDATA or PROGRAMDATA)."
            )
        elif not name or name in (".", "..") or re.search(r'[\\/:*?"<>|]', name):
            warnings.append(f"cleaner-rules.json: ignored '{name}' (a folder name, not a path).")
        elif name.lower() in NEVER_NAMES or _real_name(roots[root], name) in NEVER_NAMES:
            warnings.append(f"cleaner-rules.json: ignored '{name}' (the cleaner never touches that folder).")
        elif name.endswith((".", " ")) or os.path.dirname(_norm(os.path.join(roots[root], name))) != _norm(roots[root]):
            # Windows drops trailing dots and spaces: "Google." opens Google, and "..." opens the root folder itself.
            warnings.append(f"cleaner-rules.json: ignored '{name}' (Windows would read it as a different folder).")
        else:
            folders.append((root, name, why, os.path.join(roots[root], name)))
    return protect, folders


def _screenshots_dir():
    return os.path.join(os.path.expanduser("~"), "Pictures", "Screenshots")


def protecting_path(path, kind, protect):
    """The protected path that stops `path` being deleted, or ''. The person's own list blocks in both directions. The built-in
    list blocks anything that would destroy a protected folder, and anything inside one except shortcuts (kind "lnk"),
    which live on the Desktop on purpose. A shortcut gets that exception only when, with every link on the way
    resolved, it is still inside one of the shortcut folders, so a Desktop link into Documents cannot reach it."""
    here = _forms(path)
    if kind == "lnk" and not any(_inside(_real(path), _real(d)) for d in _shortcut_dirs()):
        kind = "file"  # reached through a link: the built-in protections apply in full
    for p in protect:
        there = _forms(p)
        if _inside_any(here, there) or _inside_any(there, here):
            return p
    for p in builtin_protected():
        there = _forms(p)
        if _inside_any(there, here):
            return p
        if kind == "contents" and _norm(path) == _norm(_screenshots_dir()):
            continue
        if kind != "lnk" and _inside_any(here, there):
            return p
    return ""


def contents_folders():
    """(label, folder, note) for the Windows folders whose contents are offered. Only places an ordinary account may
    clear: the all-users error-report and Start Menu folders are left out because they need Administrator."""
    local = _env("LOCALAPPDATA")
    shots = ("Screenshots", _screenshots_dir(), "Your Windows screenshots. Everything in the folder goes; the folder stays.")
    if not local:
        return [shots]
    return [
        (
            "Error reports (your account)",
            os.path.join(local, "Microsoft", "Windows", "WER"),
            "Windows error-report files.",
        ),
        ("Shader cache", os.path.join(local, "D3DSCache"), "The graphics driver's shader cache; it rebuilds it."),
        (
            "Internet cache",
            os.path.join(local, "Microsoft", "Windows", "INetCache"),
            "Cached web files of Windows apps; rebuilt as needed.",
        ),
        shots,
    ]


def _shortcut_dirs():
    home = os.path.expanduser("~")
    dirs = [os.path.join(home, "Desktop")]
    if _env("APPDATA"):
        dirs.append(os.path.join(_env("APPDATA"), "Microsoft", "Windows", "Start Menu", "Programs"))
    return dirs


def disk_space():
    du = shutil.disk_usage((_env("SystemDrive") or "C:") + "\\")
    return {"total": du.total, "used": du.used, "free": du.free}


# ---------------------------------------------------------------- Windows calls
def recycle_info():
    """(bytes, items) in the Recycle Bin of every drive, or (0, 0) when it cannot be asked."""
    try:
        import ctypes

        class _Info(ctypes.Structure):
            # Natural alignment (24 bytes): Windows 11 answers E_INVALIDARG to the packed 20 byte layout.
            _fields_ = [("cbSize", ctypes.c_uint32), ("size", ctypes.c_int64), ("items", ctypes.c_int64)]

        info = _Info()
        info.cbSize = ctypes.sizeof(info)
        if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info)) != 0:
            return 0, 0
        return int(info.size), int(info.items)
    except (AttributeError, OSError, ImportError):
        return 0, 0


def empty_recycle():
    """Empty the Recycle Bin through Windows itself, with no confirmation box, progress window or sound (flags 1+2+4)."""
    try:
        import ctypes

        return ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 7) == 0
    except (AttributeError, OSError, ImportError):
        return False


SHORTCUT_PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$sh = New-Object -ComObject WScript.Shell
$found = @()
foreach ($d in ($env:ASSISTANT_LNK_DIRS -split '\|')) {
  if ($d -and (Test-Path -LiteralPath $d)) { $found += Get-ChildItem -LiteralPath $d -Recurse -Force -Filter *.lnk }
}
foreach ($f in ($env:ASSISTANT_LNK_FILES -split '\|')) {
  if ($f -and (Test-Path -LiteralPath $f)) { $found += Get-Item -LiteralPath $f -Force }
}
$out = foreach ($i in $found) { [pscustomobject]@{ Path = $i.FullName; Target = [string]$sh.CreateShortcut($i.FullName).TargetPath } }
if ($null -eq $out) { '[]' } else { ConvertTo-Json -InputObject @($out) -Compress }
"""


RECYCLE_PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$names = foreach ($i in (New-Object -ComObject Shell.Application).Namespace(0xA).Items()) { [string]$i.Name }
if ($null -eq $names) { '[]' } else { ConvertTo-Json -InputObject @($names | Select-Object -First 8) -Compress }
"""


def _ps_json(script, what, env=None, timeout=90):
    """Run a short PowerShell script that prints JSON. The parsed value, or None when PowerShell could not be asked."""
    try:
        run = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            encoding="utf-8-sig",
            errors="replace",
            timeout=timeout,
            creationflags=NO_WINDOW,
            env={**os.environ, **(env or {})},
        )
        return json.loads(run.stdout.strip() or "[]")
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        warn_once(log, what, e)
        return None


def read_shortcuts(dirs=(), files=()):
    """[{Path, Target}] for every .lnk under `dirs` and for each of `files`, or None when PowerShell could not be asked."""
    data = _ps_json(
        SHORTCUT_PS, "reading shortcuts", {"ASSISTANT_LNK_DIRS": "|".join(dirs), "ASSISTANT_LNK_FILES": "|".join(files)}
    )
    if data is None:
        return None
    return data if isinstance(data, list) else [data]


def recycle_names():
    """The names of the first few things in the Recycle Bin, so the preview can say what it holds. [] when not available."""
    data = _ps_json(RECYCLE_PS, "listing the Recycle Bin", timeout=30)
    if data is None:
        return []
    return [str(n)[:60] for n in (data if isinstance(data, list) else [data])]


def _fixed_drive(drive):
    """True for a local fixed disk. A missing file is only trusted there: a removable, network, optical or RAM drive can
    be present and still not show everything."""
    try:
        import ctypes

        return ctypes.windll.kernel32.GetDriveTypeW(drive + "\\") == 3  # DRIVE_FIXED
    except (AttributeError, OSError):
        return False


def _is_broken(target):
    """True only when the shortcut's target is a file path on a fixed local drive and Windows says the file or one of its
    folders is not there. A blank target (Store apps, special folders), a URL, a network path, a drive that is not a fixed
    disk or is absent right now, and any other answer (access denied, a bad path) is never judged broken."""
    t = os.path.expandvars((target or "").strip())
    if not t or URL_RE.match(t) or t.startswith("\\\\"):
        return False
    drive = os.path.splitdrive(t)[0]
    if not drive or not _fixed_drive(drive):
        return False
    try:
        os.stat(t)
    except (FileNotFoundError, NotADirectoryError):
        return True
    except OSError:
        return False
    return False


# ---------------------------------------------------------------- scanning (read-only)
class Scan:
    def __init__(self):
        self.started = time.time()
        self.items = {}
        self.warnings = []
        self._n = 0

    def deadline(self, seconds):
        return min(time.time() + seconds, self.started + settings.CLEANER_SCAN_SECONDS)

    def add(self, module, kind, label, where, nbytes, files, note="", select=True, **private):
        self._n += 1
        iid = f"{module[0]}{self._n}"
        self.items[iid] = {
            "id": iid,
            "module": module,
            "kind": kind,
            "label": label,
            "where": where,
            "bytes": int(nbytes),
            "files": int(files),
            "note": note,
            "select": select,
            **private,
        }


def offer_folder(scan, module, kind, label, folder, note, protect, **extra):
    """Offer `folder` (as `kind`) when it exists, is not a link, is not protected and holds something."""
    if not os.path.isdir(folder) or path_is_reparse(folder):
        return
    hit = protecting_path(folder, kind, protect)
    if hit:
        scan.warnings.append(f"{label}: skipped, it is protected ({hit}).")
        return
    nbytes, files, _newest, partial = dir_stats(folder, scan.deadline(20))
    if not files:
        return
    scan.add(
        module,
        kind,
        label,
        folder,
        nbytes,
        files,
        note + (" Partial: time limit." if partial else ""),
        path=folder,
        **extra,
    )


def _scan_recycle(scan):
    nbytes, count = recycle_info()
    if not count:
        return
    names = recycle_names()
    holds = ""
    if names:
        holds = " Holds: " + ", ".join(names) + (f" and {count - len(names)} more." if count > len(names) else ".")
    scan.add(
        "windows",
        "recycle",
        "Recycle Bin",
        "all drives",
        nbytes,
        count,
        "Permanently removes everything in it (" + str(count) + " items)." + holds,
        select=False,
    )


def _scan_crash_dumps(scan, protect, local):
    crash = os.path.join(local, "CrashDumps") if local else ""
    if not (crash and os.path.isdir(crash) and not path_is_reparse(crash)):
        return
    found = []
    with os.scandir(crash) as it:
        for e in it:
            try:
                if e.is_file(follow_symlinks=False) and not is_reparse(e):
                    found.append((e.stat(follow_symlinks=False), e.path, e.name))
            except OSError:  # a dump removed while the folder is being read must not end the whole Windows scan
                continue
    for st, path, name in sorted(found, key=lambda f: f[0].st_mtime, reverse=True):
        if protecting_path(path, "file", protect):
            continue
        when = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d")
        scan.add(
            "windows",
            "file",
            name,
            crash,
            st.st_size,
            1,
            f"Crash dump from {when}. It is the evidence if that program keeps crashing.",
            select=False,
            path=path,
        )


def _scan_thumbnail_caches(scan, protect, local):
    explorer = os.path.join(local, "Microsoft", "Windows", "Explorer") if local else ""
    paths = []
    if explorer and os.path.isdir(explorer):
        paths += [os.path.join(explorer, n) for n in os.listdir(explorer) if THUMB_RE.match(n)]
    if local and os.path.isfile(os.path.join(local, "IconCache.db")):
        paths.append(os.path.join(local, "IconCache.db"))
    paths = [
        p
        for p in paths
        if os.path.isfile(p)
        and not path_is_reparse(p)
        and not protecting_path(p, "files", protect)
    ]
    if not paths:
        return
    scan.add(
        "windows",
        "files",
        "Thumbnail and icon caches",
        explorer or local,
        sum(os.path.getsize(p) for p in paths),
        len(paths),
        "Windows rebuilds them. Explorer keeps some open, so those are left alone.",
        paths=paths,
    )


def temp_check(path, protect, cutoff, deadline):
    """('', bytes) when this Temp item may be deleted now, else (why, 0). The one test both the scan and the clean use,
    so the preview offers exactly what the clean will delete: directly inside the Temp folder, still there, not a
    junction or link, not protected, nothing in it changed since `cutoff`, and Windows would let it be deleted right now
    (a file, or a folder and everything in it; a locked or in-use one is not). `bytes` is what deleting it frees. When
    `deadline` passes first, the answer is no. Never raises."""
    temp = _env("TEMP")
    try:
        if not temp or os.path.dirname(_norm(path)) != _norm(temp):
            return "not directly inside the Temp folder", 0
        st = os.lstat(path)
    except (OSError, ValueError):
        return "gone", 0
    if path_is_reparse(path):
        return "a junction or link", 0
    hit = protecting_path(path, "temp", protect)
    if hit:
        return f"protected ({hit})", 0
    if changed_since(path, cutoff, deadline):
        return "changed in the last 24 hours, in use, or could not be checked in time", 0
    if stat.S_ISDIR(st.st_mode):
        return tree_deletable(path, deadline)
    if not can_delete_now(path):
        return "locked, in use or not allowed", 0
    return "", st.st_size


def _scan_temp(scan, protect):
    temp = _env("TEMP")
    if not (temp and os.path.isdir(temp)):
        return
    cutoff = time.time() - settings.CLEANER_TEMP_MAX_AGE_SECONDS
    paths, total, partial = [], 0, False
    with os.scandir(temp) as it:
        for e in it:
            if time.time() > scan.deadline(30):
                partial = True
                break
            why, size = temp_check(e.path, protect, cutoff, scan.deadline(10))
            if not why:  # only what the clean can delete now is offered, so the size shown is what it frees
                paths.append(e.path)
                total += size
    if paths:
        scan.add(
            "windows",
            "temp",
            "Temp folder: items untouched for 24 hours",
            temp,
            total,
            len(paths),
            "Anything changed in the last 24 hours is kept; in-use items are left alone."
            + (" Partial: time limit." if partial else ""),
            paths=paths,
        )


def _scan_windows(scan, protect):
    local = _env("LOCALAPPDATA")
    _scan_recycle(scan)
    _scan_crash_dumps(scan, protect, local)
    for label, folder, note in contents_folders():
        ticked = label != "Screenshots"
        offer_folder(scan, "windows", "contents", label, folder, note, protect, select=ticked)
    _scan_thumbnail_caches(scan, protect, local)
    _scan_temp(scan, protect)


def _scan_apps(scan, protect, folders):
    for _root, name, why, folder in folders:
        note = why or "Listed in cleaner-rules.json."
        offer_folder(scan, "apps", "dir", name, folder, note, protect)
    cache = _resolve_cache_rule(scan.warnings)
    if not cache:
        return
    if resolve_is_running():
        scan.warnings.append("Resolve cache: not offered while Resolve is running. Close Resolve and scan again.")
        return
    offer_folder(
        scan,
        "apps",
        "resolve",
        "Resolve cache",
        cache,
        "DaVinci Resolve's render cache. Resolve rebuilds it; cached clips render again next time.",
        protect,
        select=False,
    )


def _scan_shortcuts(scan, protect):
    dirs = [d for d in _shortcut_dirs() if os.path.isdir(d)]
    rows = read_shortcuts(dirs=dirs)
    if rows is None:
        scan.warnings.append("Shortcuts could not be checked (PowerShell did not answer).")
        return
    for row in rows:
        path, target = str(row.get("Path") or ""), str(row.get("Target") or "")
        if path and _is_broken(target) and not protecting_path(path, "lnk", protect):
            scan.add(
                "shortcuts",
                "lnk",
                os.path.basename(path),
                os.path.dirname(path),
                0,
                1,
                "Points to " + target,
                path=path,
            )


def scan_sync():
    """The preview. Reads and measures; deletes nothing."""
    if not busy.acquire(blocking=False):
        return {"ok": False, "note": "A scan or clean is already running."}
    try:
        scan = Scan()
        protect, folders = load_rules(scan.warnings)
        runners = {
            "windows": lambda: _scan_windows(scan, protect),
            "apps": lambda: _scan_apps(scan, protect, folders),
            "shortcuts": lambda: _scan_shortcuts(scan, protect),
        }
        for module, title, _about in MODULES:
            try:
                runners[module]()
            except (OSError, ValueError) as e:
                warn_once(log, f"scanning {module}", e)
                scan.warnings.append(f"{title} could not be scanned ({type(e).__name__}).")
        state.scan_id, state.t, state.items = secrets.token_hex(8), time.time(), scan.items
        modules = []
        for mid, title, about in MODULES:
            items = [it for it in scan.items.values() if it["module"] == mid]
            modules.append(
                {
                    "id": mid,
                    "title": title,
                    "about": about,
                    "bytes": sum(it["bytes"] for it in items),
                    "items": [{k: it[k] for k in PUBLIC_FIELDS} for it in items],
                }
            )
        return {
            "ok": True,
            "scan": state.scan_id,
            "modules": modules,
            "warnings": scan.warnings,
            "rules_file": os.path.basename(settings.CLEANER_RULES),
            "disk": disk_space(),
        }
    finally:
        busy.release()


# ---------------------------------------------------------------- cleaning
def rmtree_left(path):
    failed = []
    shutil.rmtree(path, onexc=lambda _func, item, _exc: failed.append(item))
    return len(failed)


def _remove_path(path):
    """Remove a file or a folder tree. Returns (removed completely, bytes freed). Never forces a locked item."""
    try:
        if path_is_reparse(path):
            return False, 0
        if os.path.isdir(path):
            before = dir_stats(path, time.time() + 60)[0]
            rmtree_left(path)
            after = dir_stats(path, time.time() + 60)[0] if os.path.exists(path) else 0
            return not os.path.exists(path), max(0, before - after)
        size = os.lstat(path).st_size
        os.unlink(path)
        return True, size
    except OSError:
        return False, 0


def _clear_contents(folder):
    """Remove everything inside `folder`, keeping the folder. Returns (removed, left alone, bytes freed)."""
    removed = left = freed = 0
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return 0, 1, 0
    for e in entries:
        ok, size = _remove_path(e.path)
        freed += size
        removed, left = removed + ok, left + (not ok)
    return removed, left, freed


def refusal(item, protect, folders):
    """Why this item may not be deleted now, or ''. Item-level checks; paths inside an item are checked one by one."""
    kind, local = item["kind"], _env("LOCALAPPDATA")
    path = item.get("path", "")
    if kind == "recycle":
        return ""
    if kind == "dir":
        if _norm(path) not in {_norm(f[3]) for f in folders}:
            return "no longer listed in cleaner-rules.json"
    elif kind == "resolve":
        if resolve_is_running():
            return "Resolve is running"
        if _norm(path) != _norm(_resolve_cache_rule([])):
            return "no longer listed in cleaner-rules.json"
    elif kind == "contents":
        if _norm(path) not in {_norm(f) for _l, f, _n in contents_folders()}:
            return "not a folder the cleaner may clear"
    elif kind == "file":
        if not local or _norm(os.path.dirname(path)) != _norm(os.path.join(local, "CrashDumps")):
            return "not in the crash-dump folder"
    elif kind == "temp":
        if not _env("TEMP"):
            return "no Temp folder"
    elif kind == "lnk":
        if not path.lower().endswith(".lnk") or not any(_inside(path, d) for d in _shortcut_dirs()):
            return "not one of your shortcuts"
    elif kind != "files":
        return "unknown kind"
    if path:
        hit = protecting_path(path, kind, protect)
        if hit:
            return f"protected ({hit})"
    return ""


def delete_item(item, protect):
    """Delete one previewed item. Returns {removed, left, freed, note}."""
    kind = item["kind"]
    if kind == "recycle":
        before, count = recycle_info()
        ok = empty_recycle()
        after, left = recycle_info()
        return {
            "removed": count - left if ok else 0,
            "left": left if ok else count,
            "freed": max(0, before - after),
            "note": "" if ok else "Windows would not empty it.",
        }
    if kind in ("dir", "file", "lnk", "resolve"):
        if kind == "lnk":
            rows = read_shortcuts(files=[item["path"]])
            if not rows or not _is_broken(str(rows[0].get("Target") or "")):
                return {"removed": 0, "left": 1, "freed": 0, "note": "its target exists now, so it was kept"}
        ok, freed = _remove_path(item["path"])
        return {
            "removed": int(ok),
            "left": int(not ok),
            "freed": freed,
            "note": "" if ok else "in use or not allowed, left alone",
        }
    if kind == "contents":
        removed, left, freed = _clear_contents(item["path"])
        return {"removed": removed, "left": left, "freed": freed, "note": ""}
    # files (thumbnail caches) and temp: a list of paths, each checked on its own
    cutoff = time.time() - settings.CLEANER_TEMP_MAX_AGE_SECONDS
    local = _env("LOCALAPPDATA")
    removed = left = freed = kept = 0
    for p in item["paths"]:
        if kind == "temp":
            if temp_check(p, protect, cutoff, time.time() + 60)[0]:
                kept += 1  # changed, locked or protected since the preview: the same test the scan used
                continue
        else:
            ok_place = os.path.dirname(_norm(p)) in {
                _norm(os.path.join(local, "Microsoft", "Windows", "Explorer")),
                _norm(local),
            } and bool(THUMB_RE.match(os.path.basename(p)) or os.path.basename(p).lower() == "iconcache.db")
            if not ok_place or not os.path.lexists(p) or protecting_path(p, kind, protect):
                kept += 1
                continue
        ok, size = _remove_path(p)
        freed, removed, left = freed + size, removed + ok, left + (not ok)
    return {
        "removed": removed,
        "left": left + kept,
        "freed": freed,
        "note": "" if not kept else f"{kept} changed or protected, kept",
    }


def clean_sync(scan_id, ids):
    """Delete the previewed items named in `ids`. The preview is single-use: a second clean needs a new scan.
    What went is recorded as each item finishes (services/cleaner_history.py); a record that fails
    never stops or changes a clean."""
    record, answer = cleaner_history.CleanRecord(), {}
    if not busy.acquire(blocking=False):
        return {"ok": False, "note": "A scan or clean is already running."}
    try:
        if not scan_id or scan_id != state.scan_id or time.time() - state.t > settings.CLEANER_PREVIEW_SECONDS:
            return {"ok": False, "stale": True, "note": "That preview is out of date. Scan again."}
        items = state.items
        state.scan_id, state.items = "", {}
        wanted = list(dict.fromkeys(i for i in (ids if isinstance(ids, list) else []) if isinstance(i, str)))[:500]
        warnings = []
        protect, folders = load_rules(warnings)
        results, freed = [], 0
        for iid in wanted:
            item = items.get(iid)
            if item is None:
                results.append(
                    {"id": iid, "label": iid, "removed": 0, "left": 0, "freed": 0, "note": "not in the preview"}
                )
                continue
            why = refusal(item, protect, folders)
            if why:
                r = {"removed": 0, "left": 0, "freed": 0, "note": "refused: " + why}
            else:
                try:
                    r = delete_item(item, protect)
                except (OSError, AttributeError, subprocess.SubprocessError, ValueError) as e:
                    warn_once(log, f"cleaning {item['kind']}", e)
                    r = {"removed": 0, "left": 0, "freed": 0, "note": "failed: " + type(e).__name__}
                else:
                    record.add(item, r)
            freed += r["freed"]
            results.append({"id": iid, "label": item["label"], **r})
            print(
                f"  [Cleaner] {item['label']}: removed {r['removed']}, left alone {r['left']}, freed {r['freed']} bytes {r['note']}".rstrip(),
                flush=True,
            )
        audit_cache.t, audit_cache.data = 0.0, None
        answer = {"ok": True, "results": results, "freed": freed, "disk": disk_space()}
        return answer
    finally:
        saved = record.finish()  # also when the clean broke off partway
        if answer:
            answer["history_saved"] = saved
        busy.release()
