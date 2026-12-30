"""Which Node.js is installed and which newer one winget offers.

Node.js is checked against winget's own record of what is installed and available (the
same command used by hand on 22-OCT-26). Nothing is installed here.
"""

import re
import subprocess

from services import patch_versions

NODE_CHECK_TIMEOUT_SECONDS = 15
WINGET_CHECK_TIMEOUT_SECONDS = 30


def check_node():
    """{"installed", "available" (None if already current or unknown), "detail"}."""
    try:
        installed = (
            subprocess.run(
                ["node", "--version"],
                capture_output=True,
                text=True,
                timeout=NODE_CHECK_TIMEOUT_SECONDS,
            )
            .stdout.strip()
            .lstrip("v")
        )
    except Exception as e:
        return {
            "installed": None,
            "available": None,
            "detail": f"could not run node --version ({type(e).__name__})",
        }
    try:
        out = subprocess.run(
            ["winget", "list", "--name", "Node.js", "--disable-interactivity"],
            capture_output=True,
            text=True,
            # winget writes UTF-8; the locale code page cannot decode every language's table
            encoding="utf-8",
            errors="replace",
            timeout=WINGET_CHECK_TIMEOUT_SECONDS,
        ).stdout
    except Exception as e:
        return {
            "installed": installed,
            "available": None,
            "detail": f"winget check failed ({type(e).__name__})",
        }
    return {"installed": installed, "available": parse_winget_list(out, installed), "detail": ""}


_WINGET_VERSION = re.compile(r"v?\d+(?:\.\d+){1,3}")


def _trailing_versions(line):
    """Give the Version and Available words of one table row: the versions nearest its end (at most
    two)."""
    run = []
    for word in reversed(line.split()):
        if _WINGET_VERSION.fullmatch(word):
            run.insert(0, word.lstrip("v"))
        elif run:
            break
    return run[-2:]


def parse_winget_list(text, installed):
    """The newer Node.js version winget's `list` table offers, or None (already current, or not
    readable).

    Only rows under the dashed rule are read, so a spinner, progress bar, notice or header in any
    language is skipped. A version is a whole word of digits and dots, so a column winget cut short
    with "..." is never one. Only the run of versions at the end of a row (before Source) is read,
    so a Name holding a version shifts nothing. With several Node.js rows, the row whose version is
    the one installed is read; failing that, the one row with Node.js's own winget id; failing
    that, the only row, unless its version is not the one running (a stale row). The Available
    column counts only when it is later."""
    rows = []
    under_rule = False
    for line in (text or "").splitlines():
        if re.match(r"^-{5,}$", line.strip()):
            under_rule = True
            continue
        if not under_rule:
            continue
        versions = _trailing_versions(line)
        if versions:
            rows.append((line, versions))
    want = patch_versions.parse_version(installed)
    chosen = [
        r for r in rows if want is not None and patch_versions.parse_version(r[1][0]) == want
    ][:1]
    if not chosen:
        chosen = [r for r in rows if "openjs.node" in r[0].lower()]
    if len(chosen) != 1:
        chosen = rows
    if len(chosen) != 1:
        return None  # several Node.js rows and nothing says which is installed: not ours to guess
    versions = chosen[0][1]
    if len(rows) == 1 and want is not None and patch_versions.parse_version(versions[0]) != want:
        return None  # the only row is a stale record of some other Node.js, not the one running
    if len(versions) < 2:
        return None
    now = want if want is not None else patch_versions.parse_version(versions[0])
    offered = patch_versions.parse_version(versions[1])
    return versions[1] if now is not None and offered is not None and offered > now else None
