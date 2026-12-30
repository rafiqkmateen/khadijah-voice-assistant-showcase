"""What the patch check keeps and says: the saved results and the update notice.

Every check and every update is appended to PATCH_CHECK_HISTORY (capped). The notice is
the one short line she says about an update, and its detail for the screen; it waits in a
file until a page has shown it.
"""

import logging
import os
from datetime import datetime

import settings
from util.jsonfile import read_json, write_json
from util.logutil import warn_once

log = logging.getLogger("assistant.patch_check")

# routes/ws.py NARRATE_MAX_CHARS: a longer line would be cut off in her voice
SPOKEN_MAX_CHARS = 160


def append_history(result):
    history = read_json(settings.PATCH_CHECK_HISTORY, [])
    if not isinstance(history, list):
        history = []
    history.append(result)
    del history[: -settings.PATCH_CHECK_HISTORY_MAX]
    write_json(settings.PATCH_CHECK_HISTORY, history)


def build_notice(python_result, node_result):
    """What she tells him: {"spoken" (at most 160 characters), "detail" (for the screen)}, or None
    when nothing happened."""
    spoken, detail = [], []
    if python_result:
        updated, blocked = python_result.get("updated") or [], python_result.get("blocked") or []
        if python_result.get("rollback_failed"):
            spoken.append(
                "A security update failed and I could not put everything back. Please look at it."
            )
            detail.append(
                "The update failed and the saved package list could not be restored. See "
                "data\\patch-snapshots."
            )
        elif python_result.get("rolled_back"):
            spoken.append("A security update failed its tests, so I put everything back.")
            detail.append(
                f"Put back after a failed check. {python_result.get('detail') or ''}".strip()
            )
        elif updated:
            word = "update" if len(updated) == 1 else "updates"
            spoken.append(f"I installed {len(updated)} security {word}. All tests passed.")
            detail += [f"{u['name']} {u['old']} -> {u['new']}" for u in updated]
            if python_result.get("detail"):
                detail.append(python_result["detail"])
        if blocked:
            word = "fix" if len(blocked) == 1 else "fixes"
            spoken.append(f"I could not install {len(blocked)} security {word} safely.")
            detail += [f"{b['name']}: {b['reason']}" for b in blocked]
        if python_result.get("detail") and not (
            updated or blocked or python_result.get("rolled_back")
        ):
            spoken.append(python_result["detail"])
            detail.append(python_result["detail"])
    if node_result:
        version = node_result.get("available")
        if node_result.get("handed_off"):
            spoken.append(
                f"A helper is installing Node.js {version}. I will be off for about a minute."
            )
            detail.append(
                f"Node.js {node_result.get('installed')} -> {version} is being installed by "
                "a helper. The assistant is off for about a minute."
            )
        elif node_result.get("installed_now"):
            spoken.append(f"Node.js {version} is installed and I am back.")
            detail.append(
                f"Node.js {node_result.get('installed')} -> {version}. The assistant was "
                "started again."
            )
        elif node_result.get("rollback_failed"):
            spoken.append(
                "The Node.js update broke the WhatsApp bridge and I could not put the "
                "earlier one back. Please look at it."
            )
            detail.append(
                f"Node.js {version} broke the bridge ({node_result.get('reason')}) and "
                f"{node_result.get('installed')} could not be put back."
            )
        elif node_result.get("rolled_back"):
            spoken.append(
                "The Node.js update broke the WhatsApp bridge, so I put the earlier version back."
            )
            detail.append(
                f"Node.js {version} put back to {node_result.get('installed')}: "
                f"{node_result.get('reason')}."
            )
        elif node_result.get("blocked"):
            spoken.append(
                f"Node.js {version} is available, but something here needs an older one, so "
                "I did not install it."
            )
            detail.append(
                f"Node.js {node_result.get('installed')} -> {version} not installed: "
                f"{node_result['reason']}."
            )
        else:
            spoken.append("The Node.js update did not finish.")
            detail.append(f"Node.js {version}: {node_result.get('reason') or 'unknown'}.")
    if not spoken:
        return None
    line = " ".join(spoken)
    if len(line) > SPOKEN_MAX_CHARS:
        line = "I have security update news. It is on the screen."
    return {"spoken": line, "detail": "\n".join(detail)}


def record_update(python_result, node_result):
    """Keep what was updated in the saved results, beside the checks."""
    try:
        append_history(
            {
                "checked_at": datetime.now().isoformat(timespec="seconds"),
                "python_update": python_result,
                "node_update": node_result,
            }
        )
    except Exception as e:
        warn_once(log, "writing the update record", e)


def save_notice(notice):
    write_json(
        settings.PATCH_NOTICE, {**notice, "at": datetime.now().isoformat(timespec="seconds")}
    )


def pending_notice():
    """The notice no page has shown yet, or None."""
    notice = read_json(settings.PATCH_NOTICE, None)
    return notice if isinstance(notice, dict) and notice.get("spoken") else None


def clear_notice():
    try:
        os.remove(settings.PATCH_NOTICE)
    except FileNotFoundError:
        pass
