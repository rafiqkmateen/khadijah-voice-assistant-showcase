"""Whether the Claude Usage card may offer Restart Claude (template-gaps.md rows 4 and 10).

The button shows only when Claude's desktop app is installed for this Windows user (the owner's
word of 2026-11-25: "if the app is installed then a restart if it is web only then no restart")
and there is a restart script to run, the installed Restart Claude tool's or the app's own copy.
Only files and folders are looked at; nothing is started.
"""

import os

from services import claude_restart

APP_PACKAGE = claude_restart.APP_PACKAGE  # the publisher part of the desktop app's package name


def claude_app_installed(local_app_data=None):
    """Say whether the Store app's own folder, or the older installer's claude.exe, is present."""
    base = local_app_data if local_app_data is not None else os.environ.get("LOCALAPPDATA", "")
    if not base:
        return False
    store = os.path.join(base, "Packages", f"Claude_{APP_PACKAGE}")
    older = os.path.join(base, "AnthropicClaude", "claude.exe")
    return os.path.isdir(store) or os.path.isfile(older)


def restart_offered(local_app_data=None):
    """Say whether the card shows its Restart Claude button: the app and a script are there."""
    return claude_app_installed(local_app_data) and claude_restart.script_here(local_app_data)
