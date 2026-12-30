r"""Check the plain Network Doctor demo video against the plan's finished-video test.

Purpose: run every machine check of the finished-video test written for the 2026-11-18 demo
video, name the checks only a person can do, and write one results file.
Owner: maintainer. Version 0.2.1 (0.2.0: the length range is 45 to 90 seconds, after his go to
shorten the wait, 2026-11-18; 0.1.0: first version, written before the video, 2026-11-18).

Run it::

    python scripts\python\check_netdoctor_demo.py DEMO_DIR

``DEMO_DIR`` is ``Claude finished work\network-doctor-demo``. It must hold
``Network-Doctor-demo-4K.mp4``, ``-1080p.mp4`` and ``-small.mp4``, ``speed-before.json`` and
``speed-after.json`` (copies of the program's saved speed file taken before and after the one
real take; a missing before file is written as ``{}``), ``chrome-before.txt`` and
``chrome-after.txt`` (the process numbers of his own Chrome), ``speed-log.txt`` (the saved speed
file before and after every real take), ``closing-card.txt`` (the text on the closing card),
``test-count.txt`` and ``test-run-output.txt`` (the day's ``go test -v`` output, recounted),
``raw-takes.txt`` (the raw take paths, one per line) and ``appdata`` (the program's folder
for the demo). Frames, one every 2 seconds, are cut into ``frames-4K``; a person looks at each.

``results-netdoctor-demo.json`` is written first with ``"finished": false`` and again at the end
with ``"finished": true``. A file that says false, or holds no checks, proves nothing. A check
that did not run is never a pass; a check that cannot run is a fail; a check that needs a
person is ``needs-a-person`` and never counts as passed.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from demo_files import probe, read_json

NAME = "Network-Doctor-demo"
SIZES = {"4K": (3840, 2160), "1080p": (1920, 1080)}
MIN_SECONDS, MAX_SECONDS = 45.0, 90.0
PASS, FAIL, PERSON = "pass", "fail", "needs-a-person"


def check_speed(demo: Path) -> tuple[str, str]:
    """Check 1: the saved speed file changed once, to a new measured reading."""
    before, after = read_json(demo / "speed-before.json"), read_json(demo / "speed-after.json")
    if before is None or after is None:
        return FAIL, "speed-before.json or speed-after.json is missing or damaged"
    if not after.get("at"):
        return FAIL, "no speed reading was saved by the real take"
    if before.get("at") == after.get("at"):
        return FAIL, "the saved speed time did not change: no new reading was made"
    seen = set()
    try:
        lines = (demo / "speed-log.txt").read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return FAIL, "speed-log.txt is missing: the readings across all takes cannot be counted"
    for line in lines:
        body = line.split(": ", 1)[-1].strip()
        if body.startswith("{"):
            try:
                seen.add(json.loads(body).get("at"))
            except ValueError:
                return FAIL, "speed-log.txt holds a damaged line"
    if seen != {after["at"]}:
        return FAIL, "readings across all takes are %r, not exactly one" % sorted(map(str, seen))
    rows = demo / "appdata" / "NetworkDoctor" / "weekly.csv"
    if rows.exists():
        return FAIL, "a weekly speed file exists: a second reading may have been made"
    return PASS, "saved speed time changed once, from %r to %r" % (before.get("at"), after["at"])


def check_chrome(demo: Path) -> tuple[str, str]:
    """Check 4: his own Chrome's main processes are the same before and after."""
    try:
        b = (demo / "chrome-before.txt").read_text(encoding="utf-8")
        a = (demo / "chrome-after.txt").read_text(encoding="utf-8")
    except OSError as err:
        return FAIL, "chrome list missing: %s" % err
    if not b.strip():
        return FAIL, "the before list is empty, so nothing was compared"
    return (
        (PASS, "his Chrome main processes are unchanged")
        if a == b
        else (FAIL, "his Chrome changed")
    )


def check_no_audio(demo: Path) -> tuple[str, str]:
    """Check 5: no file has an audio stream."""
    bad = []
    for tag in ("4K", "1080p", "small"):
        f = demo / ("%s-%s.mp4" % (NAME, tag))
        if not f.exists():
            return FAIL, "%s is missing" % f.name
        if any(s["codec_type"] == "audio" for s in probe(f)["streams"]):
            bad.append(f.name)
    for raw in raw_takes(demo):
        loud = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", raw, "-af", "volumedetect", "-vn", "-f", "null", "-"],
            capture_output=True,
            text=True,
        ).stderr
        for ln in loud.splitlines():
            if "max_volume:" in ln and float(ln.split("max_volume:")[1].split("dB")[0]) > -60:
                bad.append(Path(raw).name + " (not silent)")
    return (FAIL, "audio found in " + ", ".join(bad)) if bad else (PASS, "no sound anywhere")


def check_no_fix(demo: Path) -> tuple[str, str]:
    """Check 6: the program's folder holds no fix log and no saved fix."""
    base = demo / "appdata" / "NetworkDoctor"
    if not base.exists():
        return FAIL, "the program's demo folder is missing, so nothing was looked at"
    found = [n for n in ("fix-log.txt", "fix-saved.json") if (base / n).exists()]
    if found:
        return FAIL, "fix files found: " + ", ".join(found)
    return PASS, "no fix was applied"


def check_cards(demo: Path) -> tuple[str, str]:
    """Check 7, the part a machine can do: the closing card shows the day's test count."""
    try:
        count = (demo / "test-count.txt").read_text(encoding="utf-8").strip()
        card = (demo / "closing-card.txt").read_text(encoding="utf-8")
    except OSError as err:
        return FAIL, "card or count file missing: %s" % err
    if not count.isdigit():
        return FAIL, "test-count.txt does not hold a number"
    try:
        run = demo / "test-run-output.txt"
        lines = run.read_text(encoding="utf-8", errors="replace").splitlines()
        age = datetime.now().timestamp() - run.stat().st_mtime
    except OSError as err:
        return FAIL, "the test run of the day is missing: %s" % err
    passed = sum(1 for ln in lines if ln.startswith("--- PASS"))
    failed = sum(1 for ln in lines if ln.startswith("--- FAIL"))
    if failed or passed != int(count):
        return FAIL, "the run shows %d passed, %d failed; the card says %s" % (
            passed,
            failed,
            count,
        )
    if age > 86400:
        return FAIL, "the test run is more than a day old"
    if count not in card:
        return FAIL, "the closing card does not show the count %s" % count
    return PASS, "the closing card shows %s tests, recounted from the run of the day" % count


def check_files(demo: Path) -> tuple[str, str]:
    """Check 8: three files, the right sizes, 45 to 90 seconds, nothing but video."""
    notes = []
    for tag in ("4K", "1080p", "small"):
        f = demo / ("%s-%s.mp4" % (NAME, tag))
        if not f.exists():
            return FAIL, "%s is missing" % f.name
        info = probe(f)
        vid = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
        if vid is None:
            return FAIL, "%s has no video" % f.name
        secs = float(info["format"]["duration"])
        if not MIN_SECONDS <= secs <= MAX_SECONDS:
            return FAIL, "%s is %.1f seconds, not %d to %d" % (
                f.name,
                secs,
                MIN_SECONDS,
                MAX_SECONDS,
            )
        want = SIZES.get(tag)
        if want and (vid["width"], vid["height"]) != want:
            return FAIL, "%s is %dx%d, not %dx%d" % (f.name, vid["width"], vid["height"], *want)
        notes.append("%s %dx%d %.0fs" % (tag, vid["width"], vid["height"], secs))
    return PASS, "; ".join(notes)


def cut_frames(demo: Path) -> tuple[str, str]:
    """Check 3, the machine part: cut one frame every 2 seconds for a person to look at."""
    video = demo / ("%s-4K.mp4" % NAME)
    out = demo / "frames-4K"
    out.mkdir(exist_ok=True)
    for old in out.glob("*.png"):
        old.unlink()
    run = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(video),
            "-vf",
            "fps=1/2,scale=1920:-1",
            str(out / "f%03d.png"),
        ],
        capture_output=True,
        text=True,
    )
    n = len(list(out.glob("*.png")))
    if run.returncode or not n:
        return FAIL, "frames could not be cut: %s" % run.stderr[:200]
    return PERSON, "%d frames cut in %s; a person looks at every one" % (n, out)


def raw_takes(demo: Path) -> list[str]:
    """Return the raw take paths listed, one per line, in raw-takes.txt."""
    try:
        text = (demo / "raw-takes.txt").read_text(encoding="utf-8-sig")
    except OSError:
        return []
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def cut_raw_frames(demo: Path) -> tuple[str, str]:
    """Check 3 on the raw takes: one frame every 2 seconds of each, for a person to look at."""
    raws = raw_takes(demo)
    if not raws:
        return FAIL, "raw-takes.txt is missing or empty, so the raw takes were not looked at"
    total = 0
    for i, raw in enumerate(raws, 1):
        out = demo / ("frames-raw-%d" % i)
        out.mkdir(exist_ok=True)
        for old in out.glob("*.png"):
            old.unlink()
        run = subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                raw,
                "-vf",
                "fps=1/2,scale=1280:-1",
                str(out / "r%03d.png"),
            ],
            capture_output=True,
            text=True,
        )
        n = len(list(out.glob("*.png")))
        if run.returncode or not n:
            return FAIL, "frames of %s could not be cut: %s" % (raw, run.stderr[:150])
        total += n
    return PERSON, "%d raw frames cut in %d folders; a person looks at every one" % (
        total,
        len(raws),
    )


CHECKS = [
    ("1 one new speed reading", check_speed),
    ("3 frames cut for looking", cut_frames),
    ("3 raw take frames cut for looking", cut_raw_frames),
    ("4 his Chrome untouched", check_chrome),
    ("5 no sound", check_no_audio),
    ("6 no fix applied", check_no_fix),
    ("7 closing card count", check_cards),
    ("8 three files", check_files),
]
ONLY_A_PERSON = [
    "2 only the program is on screen (every frame looked at)",
    "3 no device list, device names, hardware addresses or Wi-Fi name (every frame, raw too;"
    " the DNS address may show, his word 2026-11-18)",
    "1 a second speed test the program makes by itself inside one click (when the download is"
    " far below the upload) cannot be seen by any machine check",
    "7 the opening card wording, and the captions",
    "9 nothing uploaded, pushed or posted (said by the one who ran it)",
]


def main(argv: list[str]) -> int:
    """Run the checks, write the results file, and return 0 only when no check failed."""
    if len(argv) != 2:
        print(__doc__)
        return 2
    demo = Path(argv[1])
    target = demo / "results-netdoctor-demo.json"
    results: dict = {
        "finished": False,
        "when": datetime.now().isoformat(timespec="seconds"),
        "checks": [],
        "only_a_person": ONLY_A_PERSON,
    }
    target.write_text(json.dumps(results, indent=2), encoding="utf-8")
    for name, fn in CHECKS:
        try:
            state, why = fn(demo)
        except Exception as err:  # a check that cannot run is a fail, never a pass
            state, why = FAIL, "could not run: %r" % err
        results["checks"].append({"check": name, "state": state, "why": why})
        print("%-5s %s: %s" % (state, name, why))
    results["finished"] = True
    target.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return 1 if any(c["state"] == FAIL for c in results["checks"]) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
