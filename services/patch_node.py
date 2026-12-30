"""Install a newer Node.js safely: winget, the bridge check, and the put-back.

Run by the update helper (services/patch_node_helper.py), never inside her server: the
Node.js installer stops her (CL-062).
"""

import logging
import os
import subprocess

from services import patch_node_ranges, patch_node_version, patch_versions

log = logging.getLogger("assistant.patch_check")

WINGET_UPGRADE_TIMEOUT_SECONDS = 900
NODE_WINGET_ID = "OpenJS.NodeJS.LTS"  # winget's name for the Node.js that is installed here
NODE_BRIDGE_LOAD_TIMEOUT_SECONDS = 60


def _winget(*args):
    """Run one winget command: (exit code, its output)."""
    try:
        proc = subprocess.run(
            ["winget", *args],
            capture_output=True,
            text=True,
            timeout=WINGET_UPGRADE_TIMEOUT_SECONDS,
        )
    except Exception as e:
        return 1, f"winget could not run ({type(e).__name__})"
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


_ACCEPT = ("--accept-package-agreements", "--accept-source-agreements")


def winget_upgrade():
    """Ask winget to upgrade Node.js by its exact id, the same id the put-back uses."""
    return _winget(
        "upgrade", "--id", NODE_WINGET_ID, "--exact", "--disable-interactivity", *_ACCEPT
    )


def winget_install_version(version):
    """Ask winget to put an exact Node.js version back. Tests replace this."""
    return _winget(
        "install",
        "--id",
        NODE_WINGET_ID,
        "--version",
        str(version),
        "--force",
        "--disable-interactivity",
        *_ACCEPT,
    )


def winget_uninstall():
    """Ask winget to remove Node.js. Tests replace this."""
    return _winget("uninstall", "--id", NODE_WINGET_ID, "--disable-interactivity")


def bridge_loads():
    """Can the WhatsApp bridge's own library load under the Node.js that is installed now? (loaded,
    detail). Nothing connects: the library is only imported. With no bridge folder there is nothing
    to break. Tests replace this."""
    folder = patch_node_ranges.bridge_folder()
    if not os.path.isdir(folder):
        return True, ""
    try:
        proc = subprocess.run(
            [
                "node",
                "--input-type=module",
                "-e",
                "await import('@whiskeysockets/baileys'); console.log('loaded')",
            ],
            cwd=folder,
            capture_output=True,
            text=True,
            timeout=NODE_BRIDGE_LOAD_TIMEOUT_SECONDS,
        )
    except Exception as e:
        return False, f"the bridge check could not run ({type(e).__name__})"
    if proc.returncode == 0 and "loaded" in (proc.stdout or ""):
        return True, ""
    lines = [ln.strip() for ln in (proc.stderr or "").splitlines() if ln.strip()]
    return False, lines[-1] if lines else "the bridge's library would not load"


def judge_node_update(node):
    """Start the result of an update of `node`; its reason is set when it must not go ahead.

    It must not when a version cannot be read, or when a dependent's `engines` range forbids the
    new version (then "blocked" is True too)."""
    out = {
        "installed": node.get("installed"),
        "available": node.get("available"),
        "installed_now": False,
        "restart_needed": False,
        "blocked": False,
        "rolled_back": False,
        "rollback_failed": False,
        "reason": "",
    }
    if any(patch_versions.parse_version(out[key]) is None for key in ("installed", "available")):
        out["reason"] = "a version number could not be read"
        return out
    conflicts = patch_node_ranges.node_conflicts(
        out["available"], patch_node_ranges.node_requirements()
    )
    if conflicts:
        out["blocked"] = True
        out["reason"] = "; ".join(conflicts.values())
    return out


def apply_node_update(node):
    """Install the newer Node.js, whatever the major version (CL-061: update unless it breaks
    something that depends on it), never restart. Held back when a dependent's `engines` range
    forbids the new version. After the install the bridge's library is loaded under the new
    version; if it cannot load, the earlier version is put back by winget. {"installed",
    "available", "installed_now", "restart_needed", "blocked", "rolled_back", "rollback_failed",
    "reason"}."""
    out = judge_node_update(node)
    if out["reason"]:
        return out
    installed, available = out["installed"], out["available"]
    # what the put-back installs again if the earlier version will not go back on
    fallback = available
    try:  # CL-125: a failure or an error at any step after this puts the earlier version back
        code, _ = winget_upgrade()
        now = patch_node_version.check_node().get("installed")
        landed = patch_versions.parse_version(now)
        if code == 0 and landed is not None and landed > patch_versions.parse_version(available):
            # winget put on a newer version than the one checked: it is judged the same way,
            # not taken for a failure
            fallback = now
            newer_conflicts = patch_node_ranges.node_conflicts(
                now, patch_node_ranges.node_requirements()
            )
            if not newer_conflicts:
                out["available"] = available = now
        else:
            newer_conflicts = {}
        if newer_conflicts:
            out["reason"] = f"winget installed Node.js {now}, and " + "; ".join(
                newer_conflicts.values()
            )
        elif not (code == 0 and now == available):
            out["reason"] = "the install did not finish"
            if now == installed:  # nothing changed: nothing to put back
                return out
        else:
            loads, detail = bridge_loads()
            if loads:
                out["installed_now"] = out["restart_needed"] = True
                return out
            out["reason"] = detail or "the WhatsApp bridge could not load"
    except Exception as e:
        log.warning(
            "the Node.js update failed partway; putting the earlier version back", exc_info=True
        )
        out["reason"] = f"the update failed partway ({type(e).__name__})"
    if _put_back_node(installed, fallback):
        out["rolled_back"] = True
    else:
        out["rollback_failed"] = True
    return out


def _put_back_node(installed, newer):
    """Put the earlier Node.js back. The Node.js installer refuses an older version over a newer
    one (error 1603, seen in the real test of 2026-11-04), so the newer one is removed first. If
    the earlier one then cannot be installed, the newer one is installed again so the laptop is not
    left with no Node.js. True only when the earlier version is back."""
    winget_uninstall()
    code, _ = winget_install_version(installed)
    if code == 0 and patch_node_version.check_node().get("installed") == installed:
        return True
    # last resort: some Node.js is better than none (the bridge needs it)
    winget_install_version(newer)
    return False
