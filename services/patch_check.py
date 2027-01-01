"""The weekly security patch check, and the on-demand run ("check for patches").

actions/execute.py's PATCHCHECK action runs it on demand. Node.js is read by
patch_node_version.py. Python packages are checked here with pip-audit against the public
vulnerability databases (PyPI Advisory DB / OSV); no API key is needed. Every run's result
is appended to PATCH_CHECK_HISTORY whether or not anything was found. A run that finds
something also sends the owner one WhatsApp message, as the morning briefing does, so it
reaches them with no page open, and hands each fix to the part that installs it:
patch_python.py or patch_node_helper.py.
"""

import asyncio
import json
import logging
import re
import secrets
import subprocess
import sys
import threading
from datetime import datetime, timedelta

import settings
from services import patch_node_helper, patch_node_version, patch_notice, patch_python
from util.jsonfile import read_json, write_json
from util.logutil import warn_once

log = logging.getLogger("assistant.patch_check")

PIP_AUDIT_TIMEOUT_SECONDS = 120
# one update at a time, whether the weekly check or a spoken one started it
_update_lock = threading.Lock()


def check_python():
    """{"ok", "findings": [{"name", "installed", "fix"}], "detail"}. Needs pip-audit
    (requirements.txt)."""
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pip_audit", "--format", "json"],
            capture_output=True,
            text=True,
            timeout=PIP_AUDIT_TIMEOUT_SECONDS,
        )
    except FileNotFoundError:
        return {
            "ok": False,
            "findings": [],
            "detail": "pip-audit is not installed (pip install pip-audit)",
        }
    except Exception as e:
        return {
            "ok": False,
            "findings": [],
            "detail": f"pip-audit failed to run ({type(e).__name__})",
        }
    # pip-audit always prints JSON when it runs; empty output means it did not run
    if not (proc.stdout or "").strip():
        if "No module named" in (proc.stderr or ""):
            return {
                "ok": False,
                "findings": [],
                "detail": "pip-audit is not installed (pip install pip-audit)",
            }
        return {"ok": False, "findings": [], "detail": "pip-audit gave no output"}
    try:
        data = json.loads(proc.stdout)
    except ValueError:
        return {
            "ok": False,
            "findings": [],
            "detail": "pip-audit gave output that was not valid JSON",
        }
    findings = []
    for dep in data.get("dependencies", []):
        vulns = dep.get("vulns") or []
        if not vulns:
            continue
        fixes = sorted({v for vv in vulns for v in (vv.get("fix_versions") or [])})
        # each hole's own fixed versions, for patch_python.choose_target
        by_vuln = [list(vv.get("fix_versions") or []) for vv in vulns]
        findings.append(
            {
                "name": dep.get("name", "?"),
                "installed": dep.get("version", "?"),
                "fix": ", ".join(fixes) or "no fix published yet",
                "fixes_by_vuln": by_vuln,
            }
        )
    return {"ok": True, "findings": findings, "detail": ""}


def needs_attention(result):
    node = result.get("node") or {}
    py = result.get("python") or {}
    node_outdated = bool(node.get("available")) and node.get("available") != node.get("installed")
    return node_outdated or bool(py.get("findings"))


def format_summary(result):
    lines = []
    node = result.get("node") or {}
    if node.get("installed") and node.get("available") and node["available"] != node["installed"]:
        lines.append(
            f"Node.js: {node['installed']} installed, {node['available']} available -- "
            "update recommended."
        )
    elif node.get("installed"):
        lines.append(f"Node.js: {node['installed']} -- up to date.")
    else:
        lines.append(f"Node.js: could not check ({node.get('detail') or 'unknown error'}).")
    py = result.get("python") or {}
    if py.get("ok"):
        findings = py.get("findings") or []
        if findings:
            lines.append("Python packages needing a security update:")
            lines += [f"- {f['name']} {f['installed']} -> fix in {f['fix']}" for f in findings]
        else:
            lines.append("Python packages: no known security issues.")
    else:
        lines.append(f"Python packages: could not check ({py.get('detail') or 'unknown error'}).")
    return "\n".join(lines)


def run_check():
    """Runs both checks, appends to history, and returns the combined result. Safe to call from a
    thread."""
    result = {
        "checked_at": datetime.now().isoformat(timespec="seconds"),
        "node": patch_node_version.check_node(),
        "python": check_python(),
    }
    try:
        patch_notice.append_history(result)
    except Exception as e:  # history is a convenience log, never a reason to fail the check itself
        warn_once(log, "writing patch-check history", e)
    return result


def update_everything(result):
    """Apply what `result` (a run_check result) found, record it and keep the notice. None when
    automatic updating is off, nothing needs it, or another update is already running. Safe to call
    from a thread."""
    if not getattr(settings, "PATCH_AUTO_UPDATE", False) or not _update_lock.acquire(
        blocking=False
    ):
        return None
    try:
        python = result.get("python") or {}
        findings = python.get("findings") or [] if python.get("ok") else []
        node = result.get("node") or {}
        py_result = patch_python.apply_python_updates(findings) if findings else None
        node_result = None
        if node.get("available") and node["available"] != node.get("installed"):
            # never installed inside her server: the installer stops her (CL-062)
            node_result = patch_node_helper.hand_off_node_update(node)
        if py_result is None and node_result is None:
            return None
        patch_notice.record_update(py_result, node_result)
        notice = patch_notice.build_notice(py_result, node_result)
        if notice:
            patch_notice.save_notice(notice)
        return {"python": py_result, "node": node_result, "notice": notice}
    finally:
        _update_lock.release()


async def update_and_notify(result):
    """Update in a thread, then show the notice on the open page (it is also kept in a file for the
    next page)."""
    outcome = await asyncio.to_thread(update_everything, result)
    if outcome and outcome.get("notice"):
        from services.broadcast import broadcast

        await broadcast({"type": "patch_notice", **outcome["notice"]})
    return outcome


async def notify_owner(text, request_id=None):
    """Same delivery as the morning briefing: WhatsApp invite link first, else the configured
    number. None when there is nowhere to send it, else what send_outcome() says."""
    cfg = settings.config
    if not settings.PATCH_CHECK_NOTIFY or not cfg.get("whatsapp_enabled"):
        return
    invite = str(cfg.get("whatsapp_briefing_invite") or "").strip()
    number = re.sub(r"\D", "", str(cfg.get("whatsapp_briefing_number") or ""))
    if not invite and not number:
        return
    from services.briefing import send_outcome
    from services.whatsapp import post_send

    status, body = await post_send(
        f"*Security patch check*\n{text}",
        number=number,
        invite=invite or None,
        request_id=request_id,
    )
    return send_outcome(status, body)


def _keep_state(**changes):
    state = read_json(settings.PATCH_CHECK_STATE, {})
    state.update(changes)
    write_json(settings.PATCH_CHECK_STATE, state)


async def send_owed_warning():
    """A warning that surely did not go stays in the state file and is tried again (R727)."""
    owed = read_json(settings.PATCH_CHECK_STATE, {}).get("owed")
    if owed and await notify_owner(owed["text"], owed["id"]) is not False:
        _keep_state(owed=None)


async def patch_check_loop():
    """Runs run_check() once a week (PATCH_CHECK_INTERVAL_DAYS) and WhatsApps the owner only when
    something needs attention; a clean result is still logged to history, just not pushed anywhere.
    At her start it first puts back a Python install that a real stop cut off (CL-125)."""
    try:
        await asyncio.to_thread(patch_python.put_back_stopped_install)
    except Exception:
        log.warning("putting back a stopped install failed", exc_info=True)
    while True:
        try:
            if not getattr(settings, "PATCH_CHECK_ENABLED", True):
                await asyncio.sleep(3600)
                continue
            now = datetime.now()
            state = read_json(settings.PATCH_CHECK_STATE, {})
            last = state.get("last_check")
            due = (
                datetime.fromisoformat(last) + timedelta(days=settings.PATCH_CHECK_INTERVAL_DAYS)
                if last
                else now
            )
            if now >= due:
                result = await asyncio.to_thread(run_check)
                _keep_state(last_check=now.isoformat(timespec="seconds"))
                if needs_attention(result):
                    _keep_state(owed={"text": format_summary(result), "id": secrets.token_hex(8)})
                    await update_and_notify(result)
                due = now + timedelta(days=settings.PATCH_CHECK_INTERVAL_DAYS)
            await send_owed_warning()  # the hourly turn of this loop is the retry
            delay = max(60, min(3600, (due - now).total_seconds()))
        except Exception:
            log.warning("patch-check loop error; trying again in 30 minutes", exc_info=True)
            delay = 1800
        await asyncio.sleep(delay)
