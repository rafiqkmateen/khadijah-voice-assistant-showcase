"""Report card runs that your own tools add.

A tool's setup() names an account and the script its report card starts. The report route asks
here first: an added account runs that script, as `<script> <timeframe> --account <account>`, the
way the program's own portfolio scripts are run. The program's own accounts cannot be replaced.
"""

import os
import re
import sys
from collections import namedtuple

import settings
from market import runner

BUILT_IN = frozenset({"stock", "crypto", "ibkr", "all"})
NAME = re.compile(r"[a-z][a-z0-9_-]{0,39}\Z")
_Run = namedtuple("_Run", "script timeout_seconds uses_chrome needs_file")
_RUNS = {}


def add(account, script, timeout_seconds, uses_chrome=False, needs_file=None):
    """Register the script behind `account`.

    uses_chrome has the debug Chrome running, and held open, while the script runs; without it the
    script is not started. needs_file is a file of the person's own without which the card is not
    on the page. A built-in or odd name raises.
    """
    if not isinstance(account, str) or not NAME.match(account) or account in BUILT_IN:
        raise ValueError(f"not a name a tool can add: {account!r}")
    _RUNS[account] = _Run(script, timeout_seconds, uses_chrome, needs_file)


def script_for(account):
    """Return the script a tool added for `account`, or None."""
    added = _RUNS.get(account)
    return added.script if added else None


def missing_note(account):
    """Return "" or the note naming the needed file that is not there (used to hide the card)."""
    added = _RUNS.get(account)
    if not added or not added.needs_file or os.path.isfile(added.needs_file):
        return ""
    try:
        where = os.path.relpath(added.needs_file, settings.PROJECT_ROOT)
    except ValueError:  # another drive: the file name alone
        where = os.path.basename(added.needs_file)
    return f"This node is not set up: {where} is missing."


def run(timeframe, run, account):
    """Worker thread. Start the added script; returns what runner.run_market_script() does."""
    added = _RUNS[account]
    cmd = [sys.executable, added.script, timeframe, "--account", account]
    start = runner.run_script_with_browser if added.uses_chrome else runner.run_script
    return start(cmd, run, added.timeout_seconds)
