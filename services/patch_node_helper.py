"""The Node.js helper (CL-062): the update runs outside her server.

The Node.js installer stops her, so her server only hands the job over. The helper
(scripts/python/node_update_helper.py) stops her, installs, keeps a notice and always
starts her again.
"""

import logging
import os
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import datetime

import settings
from services import patch_node, patch_notice

log = logging.getLogger("assistant.patch_check")

NODE_HELPER_LOCK_STALE_SECONDS = 1800  # a lock older than this was left by a helper that died
NODE_DOWN_WAIT_SECONDS = 60
HELPER_SCRIPT = os.path.join(settings.PROJECT_ROOT, "scripts", "python", "node_update_helper.py")


def _lock_busy():
    """True when a helper started less than NODE_HELPER_LOCK_STALE_SECONDS ago has not finished."""
    try:
        return (
            time.time() - os.path.getmtime(settings.PATCH_NODE_LOCK)
            < NODE_HELPER_LOCK_STALE_SECONDS
        )
    except OSError:
        return False


def _take_lock():
    os.makedirs(os.path.dirname(settings.PATCH_NODE_LOCK), exist_ok=True)
    with open(settings.PATCH_NODE_LOCK, "w", encoding="utf-8") as f:
        f.write(datetime.now().isoformat(timespec="seconds"))


def _drop_lock():
    try:
        os.remove(settings.PATCH_NODE_LOCK)
    except OSError:
        pass


def spawn_node_helper(node):
    """Start the helper as its own process with no console of hers: the stop signal that ends her
    cannot reach it. True when it started. Tests replace this: a real call stops her server.

    CL-125: her STOP ends every process in her tree, and a detached child is still in it. So the
    helper is started through `cmd /c start`, as the restart's waiting program is: cmd ends at once
    and the helper is no longer a descendant of her server or its window."""
    exe = sys.executable
    if exe.lower().endswith("python.exe"):  # no console window for the helper
        pyw = exe[:-10] + "pythonw.exe"
        exe = pyw if os.path.isfile(pyw) else exe
    try:
        subprocess.Popen(
            [
                "cmd",
                "/c",
                "start",
                "",
                exe,
                HELPER_SCRIPT,
                "--installed",
                str(node.get("installed")),
                "--available",
                str(node.get("available")),
            ],
            cwd=settings.PROJECT_ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
    except OSError:
        return False
    return True


def hand_off_node_update(node):
    """What `update_everything` does for Node.js: a dependent that forbids the version is reported
    at once (nothing is stopped); otherwise the install goes to the helper. {"installed",
    "available", "handed_off", "installed_now", "blocked", "reason"}."""
    out = {**patch_node.judge_node_update(node), "handed_off": False}
    if out["reason"]:
        return out
    if _lock_busy():
        out["reason"] = "a Node.js update is already running"
        return out
    _take_lock()
    if not spawn_node_helper(node):
        _drop_lock()
        out["reason"] = "the helper could not start"
        return out
    out["handed_off"] = True
    return out


def stop_her():
    """Stop her cleanly, as the page's STOP button does. She may already be down: that is not an
    error."""
    request = urllib.request.Request(
        f"http://127.0.0.1:{settings.SERVER_PORT}/api/kill", data=b"", method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=10):
            pass
    except (OSError, ValueError):
        pass


def port_open(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def wait_until_down(seconds=NODE_DOWN_WAIT_SECONDS):
    """Wait until neither her server nor the WhatsApp bridge answers. False when the time ran out
    first."""
    ports = (settings.SERVER_PORT, settings.WA_SIDECAR_PORT)
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if not any(port_open(p) for p in ports):
            return True
        time.sleep(1)
    return False


def start_her():
    """Start her again as a double-click on the start script does. Tests replace this."""
    from services import killswitch

    script = killswitch.start_script()
    if script:
        os.startfile(script)


def run_node_helper(installed, available):
    """The helper's whole job: stop her, install Node.js (checking the bridge, putting the earlier
    version back if needed), keep a notice for the next page, and ALWAYS start her again, whatever
    happened."""
    node = {"installed": installed, "available": available, "detail": ""}
    result = None
    try:
        stop_her()
        wait_until_down()
        result = patch_node.apply_node_update(node)
        patch_notice.record_update(None, result)
        notice = patch_notice.build_notice(None, result)
        if notice:
            patch_notice.save_notice(notice)
    except Exception as e:
        # the helper has no one to tell: keep a notice, and still start her below
        log.warning("node update helper failed", exc_info=True)
        patch_notice.save_notice(
            {
                "spoken": "The Node.js update hit a problem. Please look at it.",
                "detail": (
                    f"Node.js {installed} -> {available}: the update helper failed "
                    f"({type(e).__name__})."
                ),
            }
        )
    finally:
        _drop_lock()
        start_her()
    return result
