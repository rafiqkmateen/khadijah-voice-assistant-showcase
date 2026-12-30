"""Which Node.js versions the WhatsApp bridge and its packages accept (their `engines`).

The ranges are read by npm's own `semver`, through the local node; nothing is downloaded.
"""

import json
import logging
import os
import shutil
import subprocess

import settings
from services import patch_versions

log = logging.getLogger("assistant.patch_check")

NODE_SEMVER_TIMEOUT_SECONDS = 30
RANGE_CHECK_NAME = "Node.js range check"
_ANY_VERSION = ("", "*", "x", "X", "latest")

# Runs under the local node: reads {"semver", "version", "ranges"} as JSON on stdin and
# prints one answer per range: true or false, or null for a range npm's reader cannot
# read. includePrerelease is on, the same as npm's own `engines` check
# (npm-install-checks), so a prerelease Node is judged the way npm would judge it.
SEMVER_SCRIPT = (
    "const d = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
    "const semver = require(d.semver);"
    "const opt = {includePrerelease: true};"
    "console.log(JSON.stringify(d.ranges.map(r => semver.validRange(r, opt) === null ? null"
    " : semver.satisfies(d.version, r, opt))));"
)


def bridge_folder():
    return os.path.join(settings.PROJECT_ROOT, "whatsapp-baileys")


def node_requirements(folder=None):
    """Every Node.js range the bridge and its installed packages state in `engines`: [(name,
    range)]. Tests replace this."""
    folder = folder or bridge_folder()
    if not os.path.isdir(folder):
        return []
    found = []

    def read(path, fallback):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            spec = (data.get("engines") or {}).get("node")
            if isinstance(spec, str):
                found.append((str(data.get("name") or fallback), spec))
        except (OSError, ValueError, AttributeError):
            pass  # a file this reader cannot use is not ours to judge

    read(os.path.join(folder, "package.json"), "the WhatsApp bridge")
    modules = os.path.join(folder, "node_modules")
    if os.path.isdir(modules):
        for entry in sorted(os.listdir(modules)):
            inside = os.path.join(modules, entry)
            if entry.startswith("@") and os.path.isdir(inside):
                for sub in sorted(os.listdir(inside)):
                    read(os.path.join(inside, sub, "package.json"), f"{entry}/{sub}")
            else:
                read(os.path.join(inside, "package.json"), entry)
    return found


def _semver_folder():
    """Find the `semver` package to read ranges with: the bridge's own, else the copy npm ships
    beside node.

    semver is not a direct need of the bridge, so a later bridge install may not place it in the
    bridge's folder."""
    bridge = os.path.join(bridge_folder(), "node_modules", "semver")
    if os.path.isdir(bridge):
        return bridge
    node = shutil.which("node")
    if node:
        npm_own = os.path.join(
            os.path.dirname(node), "node_modules", "npm", "node_modules", "semver"
        )
        if os.path.isdir(npm_own):
            return npm_own
    return bridge


def _semver_version(version):
    """Give `version` as the three-part version npm's reader reads: "24.1" is 24.1.0, "24.1.0.0" is
    24.1.0."""
    parsed = patch_versions.parse_version(version)
    if parsed is None or len(parsed.release) == 3:
        return str(version)
    return ".".join(str(part) for part in (list(parsed.release) + [0, 0])[:3])


def semver_answers(version, specs):
    """Ask npm's own `semver` (_semver_folder) about each range, through the local node; nothing is
    downloaded.

    The answer is [True, False or None (range not readable)], or None when node or semver is
    missing or its answer cannot be read. Only true, false and null are answers: a number means
    something else answered."""
    semver = _semver_folder()
    try:
        proc = subprocess.run(
            ["node", "-e", SEMVER_SCRIPT],
            input=json.dumps({"semver": semver, "version": str(version), "ranges": list(specs)}),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=NODE_SEMVER_TIMEOUT_SECONDS,
        )
        answers = json.loads(proc.stdout or "") if proc.returncode == 0 else None
    except Exception:
        log.warning("the Node.js range reader could not run", exc_info=True)
        return None
    if (
        not isinstance(answers, list)
        or len(answers) != len(specs)
        or any(not (a is None or isinstance(a, bool)) for a in answers)
    ):
        log.warning(
            "the Node.js range reader gave no usable answer (node or semver missing): %s",
            (proc.stderr or "").strip()[-300:],
        )
        return None
    return answers


def range_verdicts(version, specs):
    """{spec: allowed} for every spec, or None when the reader is missing. A range npm's reader
    cannot read is allowed (R-SAF-32); a version that is not a version is not ours to judge."""
    specs = [(spec or "").strip() for spec in specs]
    needed = sorted({spec for spec in specs if spec not in _ANY_VERSION})
    if not needed or patch_versions.parse_version(version) is None:
        return {spec: True for spec in specs}
    answers = semver_answers(_semver_version(version), needed)
    if answers is None:
        return None
    verdicts = {spec: answer is not False for spec, answer in zip(needed, answers)}
    return {spec: verdicts.get(spec, True) for spec in specs}


def node_range_allows(version, spec):
    """True when `version` fits the npm `spec`, read by npm's own `semver`. A range it cannot read
    allows the version. With no reader (node or semver missing) the safe answer is False: the
    update is held back."""
    verdicts = range_verdicts(version, [spec])
    return bool(verdicts) and verdicts[(spec or "").strip()]


def node_conflicts(version, requirements):
    """{name: why} for each dependent whose `engines` range forbids `version`. `requirements` is
    [(name, range)]. With no reader (node or semver missing) the safe answer is one entry that
    holds the update back."""
    verdicts = range_verdicts(version, [spec for _, spec in requirements])
    if verdicts is None:
        why = (
            "the Node.js ranges could not be checked (node or semver missing), so the "
            "update is held back"
        )
        return {RANGE_CHECK_NAME: why}
    return {
        name: f"{name} needs Node.js {spec}, not {version}"
        for name, spec in requirements
        if not verdicts[(spec or "").strip()]
    }
