r"""DRS Companion: fetch, check and set it up when its node is ticked (setup 1.0.14, R-INS-78).

Usage: python companion_setup.py --folder <install folder> [--unattended]

Run by install.ps1 after the setup is saved, and by open-settings.ps1 after Save, right after
re_tools.py. When the install's data\config.json has "drs-companion" in "nodes_on" (the person
saw Companion's notice on the setup page, in Settings or in the typed questions), it asks
Companion's GitHub page for its latest release (no fixed version), downloads that setup file, runs
it only when its size, and the SHA-256 GitHub publishes for it, match, runs it silently with its
Desktop icon ticked, and checks what it left. A Companion of the same or newer version (or any
Companion, when the page cannot be reached) is left untouched, even when ffmpeg or its shortcut
is missing: the words then say to run Companion's own setup file again. Removing the assistant
leaves Companion, as it leaves Python.
Nothing here ever stops Setup: it always exits 0 and says what happened.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

import personal_path  # beside this file

NODE_ID = "drs-companion"
NAME = "DRS Companion"
REPO = "rafiqkmateen/drs-companion"
RELEASE_PAGE = "https://github.com/" + REPO + "/releases"
LATEST_URL = "https://api.github.com/repos/" + REPO + "/releases/latest"
DOWNLOAD_BASE = RELEASE_PAGE + "/download/"  # the only place the setup file may come from
ASSET_NAME = re.compile(r"DRS_Companion_Setup_(\d+(?:\.\d+)*)\.exe")
APP_ID = "{B0C9BE18-2A02-4F57-9D67-F9EBA6131D2E}"
UNINSTALL_KEY = ("Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\" + APP_ID + "_is1")
MUTEX = "DRSCompanionRunning_B0C9BE18"
SHORTCUT_NAME = "DRS Companion.lnk"
START_MENU_GROUP = "DRS Companion"  # DefaultGroupName in Companion's own setup script
SETUP_ARGS = ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/MERGETASKS=desktopicon",
              "/INSTALLPYTHON")
SETUP_TIMEOUT = 45 * 60  # seconds; Companion's own downloads show no progress
USER_AGENT = "PersonalAssistantSetup/1.0"
TIMEOUT = 60  # seconds without data before the download gives up
CHUNK = 1024 * 1024
REG_PLACES = ("HKCU", "HKLM64", "HKLM32")

# The published notice, word for word (Companion's front page); shown wherever it is chosen.
NOTICE = {
    "title": "Read this before you choose DRS Companion",
    "must": ("You need DaVinci Resolve Studio 21.2 or newer, the paid version. With the free "
             "or an older version, Companion cannot be used."),
    "points": [
        "Windows 10 or 11, 64-bit (tried only on Windows 11), with Chrome or Edge.",
        "An RTX 5070 or better graphics card is recommended, not required. Tried on an "
        "RTX 5070 Ti (12 GB) and an RTX 4060 (8 GB); on the 4060, Resolve stopped with "
        "its graphics error 702.",
        "The setup file is not signed, so Windows may warn you.",
        "Resolve has sometimes crashed while closing after being used with Companion.",
        "If you use Companion to close Resolve and it is still open after 60 seconds, it is "
        "forced closed. Your project is saved first.",
        "Companion does not respond while Resolve plays a timeline. Pause to carry on.",
        "Tried with only one color file (LUT).",
        "Companion goes online to check for a newer version of itself. You can switch that off.",
    ],
}

TRY_AGAIN = "Open Settings, keep DRS Companion ticked and press Save to try again."
RERUN_OWN = ("Run Companion's own setup file again to fix it; it is on Companion's release "
             "page: " + RELEASE_PAGE)
OUTCOMES = ("not-wanted", "already", "already-no-ffmpeg", "already-no-shortcut", "installed",
            "installed-no-ffmpeg", "no-shortcut", "running", "bad-fingerprint",
            "download-failed", "setup-failed", "unattended")
MESSAGES = {
    "not-wanted": "",
    "already": "DRS Companion is already installed in this version or a newer one; it was left "
               "as it is.",
    "already-no-ffmpeg": "DRS Companion is already installed and was left as it is, but its "
                         "ffmpeg is missing, so Plan cuts spaces cuts evenly. " + RERUN_OWN,
    "already-no-shortcut": "DRS Companion is already installed and was left as it is, but it "
                           "has no Desktop or Start menu shortcut, so its card cannot open it. "
                           + RERUN_OWN,
    "installed": "DRS Companion is installed. Open it from its card or its Desktop icon.",
    "installed-no-ffmpeg": "DRS Companion is installed, but its ffmpeg download did not finish, "
                           "so Plan cuts spaces cuts evenly. " + RERUN_OWN,
    "no-shortcut": "DRS Companion is installed, but its Desktop icon was not made. " + RERUN_OWN,
    "running": "DRS Companion is open, so it was not updated. Close it first. " + TRY_AGAIN,
    "bad-fingerprint": "The DRS Companion download was not the published file, so it was "
                       "removed and not run. " + TRY_AGAIN,
    "download-failed": "DRS Companion could not be downloaded (no internet, or the download "
                       "stopped part way). " + TRY_AGAIN,
    "setup-failed": "Companion's setup did not finish. " + TRY_AGAIN,
    "unattended": "DRS Companion was not set up: open Settings and press Save.",
}


class CompanionError(Exception):
    """A download that cannot be used; .outcome is "bad-fingerprint" or "download-failed"."""

    def __init__(self, outcome):
        """Keep the outcome that ended the run."""
        super().__init__(outcome)
        self.outcome = outcome


def notice_text():
    """Return the notice as plain text: title, the must-have line, then each point."""
    lines = [NOTICE["title"], NOTICE["must"]] + ["- " + p for p in NOTICE["points"]]
    return "\n".join(lines)


def wanted(cfg):
    """Say True only when "drs-companion" is in the saved nodes_on list (the notice was shown)."""
    if not isinstance(cfg, dict):
        return False
    nodes = cfg.get("nodes_on")
    return isinstance(nodes, list) and NODE_ID in nodes


def version_tuple(text):
    """Return "0.4.16" as (0, 4, 16); None when it is not a version."""
    if not isinstance(text, str) or not re.fullmatch(r"\d+(\.\d+)*", text.strip()):
        return None
    return tuple(int(p) for p in text.strip().split("."))


def _read_reg(where, key):
    """Return the values under one Uninstall key, or None."""
    import winreg
    hive = winreg.HKEY_CURRENT_USER if where == "HKCU" else winreg.HKEY_LOCAL_MACHINE
    view = {"HKLM64": winreg.KEY_WOW64_64KEY, "HKLM32": winreg.KEY_WOW64_32KEY}.get(where, 0)
    try:
        with winreg.OpenKey(hive, key, 0, winreg.KEY_READ | view) as k:
            out = {}
            for name in ("DisplayVersion", "InstallLocation"):
                try:
                    out[name] = winreg.QueryValueEx(k, name)[0]
                except OSError:
                    pass
            return out
    except OSError:
        return None


def installed(read_reg=None):
    """Return {"version", "location"} of an installed Companion (per user first), or None."""
    read_reg = read_reg or _read_reg
    for where in REG_PLACES:
        values = read_reg(where, UNINSTALL_KEY)
        if values:
            return {"version": values.get("DisplayVersion"),
                    "location": values.get("InstallLocation") or ""}
    return None


def is_current(found, version):
    """Say True when the installed Companion is that version (the latest release) or newer."""
    have = version_tuple((found or {}).get("version"))
    return have is not None and have >= (version_tuple(version) or (0,))


def _open_mutex(name):
    if os.name != "nt":
        return False
    import ctypes
    handle = ctypes.windll.kernel32.OpenMutexW(0x00100000, False, name)  # SYNCHRONIZE
    if handle:
        ctypes.windll.kernel32.CloseHandle(handle)
        return True
    return False


def companion_running(open_mutex=None):
    """Say True while Companion runs (it holds its own mutex)."""
    return bool((open_mutex or _open_mutex)(MUTEX))


def _windows_folders():
    r"""Load util\windows_folders.py, only when asked: Setup's first page runs without it."""
    return personal_path.load_util("assistant_windows_folders", "windows_folders.py")


def desktop_dir(known_folder=None):
    r"""Return the Desktop Windows reports (a moved one included), else ~\Desktop."""
    return _windows_folders().desktop_dir(known_folder)


def start_menu_path(known_folder=None):
    """Return Companion's Start menu shortcut under the Programs folder Windows reports."""
    return os.path.join(_windows_folders().programs_dir(known_folder), START_MENU_GROUP,
                        SHORTCUT_NAME)


def _secure_only(url):
    """Refuse an address that is not https."""
    if not url.lower().startswith("https://"):
        raise CompanionError("download-failed")


def _download(url, path):
    _secure_only(url)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as reply:
        _secure_only(reply.geturl())  # GitHub sends each download on to another address
        with open(path, "wb") as out:
            shutil.copyfileobj(reply, out, CHUNK)


def _get_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                   "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as reply:
        return json.load(reply)


def latest_release(get_json=None):
    """Return the latest release's setup file as {"version", "file", "url", "size", "sha256"}.

    "sha256" is GitHub's own published fingerprint of the file ("" when GitHub gives none).
    Raises CompanionError("download-failed") when the page cannot be read or holds no setup file
    that comes from Companion's own release downloads.
    """
    try:
        data = (get_json or _get_json)(LATEST_URL)
        best = None
        for asset in data.get("assets") or []:
            match = ASSET_NAME.fullmatch(str(asset.get("name") or ""))
            url = str(asset.get("browser_download_url") or "")
            size = asset.get("size")
            if not match or not url.startswith(DOWNLOAD_BASE):
                continue
            if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
                continue
            digest = str(asset.get("digest") or "")
            sha = digest[7:] if re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest) else ""
            found = {"version": match.group(1), "file": match.group(0), "url": url,
                     "size": size, "sha256": sha}
            if best is None or version_tuple(found["version"]) > version_tuple(best["version"]):
                best = found
    except Exception:  # boundary: any fault reading the page is a failed download
        raise CompanionError("download-failed") from None
    if best is None:
        raise CompanionError("download-failed")
    return best


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def _remove(path):
    if os.path.isdir(path):
        shutil.rmtree(path, ignore_errors=True)
    elif os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass


def fetch_checked(tmp_dir, release, fetch=None):
    """Download the release's setup into tmp_dir; return its path once size and SHA-256 match.

    The size and SHA-256 are the ones GitHub publishes for that file (the SHA-256 is checked
    whenever GitHub gives one). Raises CompanionError("download-failed" or "bad-fingerprint");
    the file is removed then.
    """
    if not release["url"].startswith(DOWNLOAD_BASE):
        raise CompanionError("download-failed")
    path = os.path.join(tmp_dir, release["file"])
    try:
        (fetch or _download)(release["url"], path)
    except Exception:  # boundary: any fault of the download is a failed download
        _remove(path)
        raise CompanionError("download-failed") from None
    if not os.path.isfile(path):
        raise CompanionError("download-failed")
    if (os.path.getsize(path) != release["size"]
            or (release["sha256"] and _sha256(path).lower() != release["sha256"].lower())):
        _remove(path)
        raise CompanionError("bad-fingerprint")
    return path


def _run(cmd, timeout):
    return subprocess.run(cmd, timeout=timeout, check=False).returncode


def run_setup(exe, log_path, run=None, timeout=SETUP_TIMEOUT):
    """Run Companion's setup silently with its log; return its exit code."""
    cmd = [exe, *SETUP_ARGS, f"/LOG={log_path}"]
    return (run or _run)(cmd, timeout)


def _shortcut_found(known_folder):
    return (os.path.isfile(os.path.join(desktop_dir(known_folder), SHORTCUT_NAME))
            or os.path.isfile(start_menu_path(known_folder)))


def _has_ffmpeg(found):
    location = (found or {}).get("location") or ""
    return bool(location) and os.path.isfile(os.path.join(location, "bin", "ffmpeg.exe"))


def _load_cfg(folder):
    try:
        with open(personal_path.settings_path(folder), encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def ensure_companion(folder, *, fetch=None, run=None, read_reg=None, open_mutex=None,
                     known_folder=None, tmp_root=None, say=print, latest=None):
    """Set Companion up when it is ticked; return one of OUTCOMES.

    A missing util/windows_folders.py raises here, before anything is fetched; main() says so.
    """
    if not wanted(_load_cfg(folder)):
        return "not-wanted"
    _windows_folders()  # a missing file stops here, not after Companion is installed

    def done(outcome, extra=""):
        say(MESSAGES[outcome] if not extra else extra)
        return outcome

    found = installed(read_reg)
    try:
        release = (latest or latest_release)()
    except CompanionError:
        release = None
    # a Companion already here is left alone, also when the release page cannot be read
    if found and (release is None or is_current(found, release["version"])):
        if not _shortcut_found(known_folder):
            return done("already-no-shortcut")
        if not _has_ffmpeg(found):
            return done("already-no-ffmpeg")
        return done("already")
    if release is None:
        return done("download-failed")
    if companion_running(open_mutex):
        return done("running")
    work = tempfile.mkdtemp(prefix="assistant-companion-", dir=tmp_root)
    try:
        say(f"Downloading {NAME} {release['version']} (about "
            f"{max(1, round(release['size'] / 1_000_000))} MB)...")
        try:
            exe = fetch_checked(work, release, fetch)
        except CompanionError as problem:
            return done(problem.outcome)
        say("Running Companion's setup. It also fetches ffmpeg (about 169 MB) if it is not "
            "there, and Python (about 33 MB) if none is found. This can take several minutes; "
            "nothing shows while it works.")
        log_path = os.path.join(folder, "data", "companion-setup.log")
        try:
            code = run_setup(exe, log_path, run)
        except (OSError, subprocess.SubprocessError) as problem:
            return done("setup-failed", f"Companion's setup could not run "
                        f"({type(problem).__name__}); its log is {log_path}. {TRY_AGAIN}")
        if code != 0:
            return done("setup-failed", f"Companion's setup stopped with code {code}; its log "
                        f"is {log_path} (companion-setup.log). {TRY_AGAIN}")
        found = installed(read_reg)
        if not is_current(found, release["version"]):
            return done("setup-failed", f"Companion's setup ended, but Companion "
                        f"{release['version']} is not installed; its log is {log_path}. "
                        f"{TRY_AGAIN}")
        if not os.path.isfile(os.path.join(desktop_dir(known_folder), SHORTCUT_NAME)):
            return done("no-shortcut")
        if not _has_ffmpeg(found):
            return done("installed-no-ffmpeg")
        return done("installed")
    finally:
        _remove(work)


def main(argv=None):
    """Command-line entry point; always 0, so Setup goes on."""
    try:
        parser = argparse.ArgumentParser(description="DRS Companion for the assistant.")
        parser.add_argument("--folder", required=True, help="the install folder")
        parser.add_argument("--unattended", action="store_true",
                            help="a silent run: fetch nothing, say how to finish it")
        args = parser.parse_args(argv)
        if not wanted(_load_cfg(args.folder)):
            return 0
        if args.unattended:
            print(MESSAGES["unattended"])
            return 0
        print("DRS Companion is ticked: setting it up.")
        ensure_companion(args.folder)
    except SystemExit:
        pass
    except Exception as problem:  # boundary: nothing here ever stops Setup
        print(f"DRS Companion was not set up ({type(problem).__name__}). " + TRY_AGAIN)
    return 0


if __name__ == "__main__":
    sys.exit(main())
