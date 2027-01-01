r"""Check the second Khadijah demo video (the City demo with the Network Doctor in it).

Purpose: run every machine-checkable test of ``plan.md`` in the job folder, name the tests only a
person can do, and write one results file.
Owner: the owner. Version 0.1.0 (0.1.0: first version, written before the video, 2026-11-18).

Run it::

    python scripts\python\check_khadijah_demo2.py JOB_DIR

``JOB_DIR`` is ``Claude finished work\khadijah-demo-2``. It must hold ``before\`` (the City
folder's file list, the program's state files and his Chrome's main process numbers, all written
before any recording), ``after\`` (the speed file and Chrome's list, copied straight after the one
real take), ``raw-takes.txt`` (the raw take paths, one per line), ``nd-part.json`` (where the new
part sits in the master) and the two finished videos. Frames are cut for a person to look at.

``results-khadijah-demo2.json`` is written first with ``"finished": false`` and again at the end
with ``"finished": true``. A file that says false, or holds no checks, proves nothing. A check
that did not run is never a pass; a check that cannot run is a fail; a check that needs a person
is ``needs-a-person`` and never counts as passed.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from demo_files import probe, read_json

CITY = Path.home() / "Claude finished work" / "demo-video" / "city"
CITY_MASTER = CITY / "Khadijah-City-demo-2560x1440.mp4"
STATE = Path(r"C:\ProgramData\NetworkDoctor")
MASTER_NAME, COPY_NAME = "Khadijah-demo-2-2560x1440.mp4", "Khadijah-demo-2-1080p.mp4"
MIN_SECONDS, MAX_SECONDS = 240.0, 360.0
PASS, FAIL, PERSON = "pass", "fail", "needs-a-person"


def sha(path: Path) -> str:
    """Return the SHA-256 of a file, or the word missing."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return "missing"


def city_manifest() -> list[str]:
    """Return the City folder's files as lines: path, size, UTC time."""
    rows = []
    for f in sorted(CITY.rglob("*"), key=lambda p: str(p).lower()):
        if f.is_file():
            stamp = datetime.fromtimestamp(f.stat().st_mtime, UTC)
            rows.append("%s\t%d\t%s" % (str(f)[len(str(CITY)) :], f.stat().st_size, stamp))
    return rows


def check_speed(job: Path) -> tuple[str, str]:
    """Check 1: the saved speed file changed once, and nothing changed it after the take."""
    before = read_json(job / "before" / "nd-speed-last.json")
    after = read_json(job / "after" / "nd-speed-last.json")
    live = read_json(STATE / "speed-last.json")
    if before is None or after is None or live is None:
        return FAIL, "a speed file (before, after or live) is missing or damaged"
    if not after.get("at") or before.get("at") == after.get("at"):
        return FAIL, "the saved speed time did not change: no new reading was made by the take"
    if live.get("at") != after["at"]:
        return FAIL, "the live speed file changed again after the take: a second reading"
    return PASS, "saved speed time changed once, from %s to %s (%s)" % (
        before.get("at"),
        after["at"],
        after.get("tool", "tool not named"),
    )


def check_no_fix(job: Path) -> tuple[str, str]:
    """Check 2: the fix log and the saved fix file are the same as before."""
    want = {}
    try:
        for line in (
            (job / "before" / "nd-hashes.txt").read_text(encoding="utf-8-sig").splitlines()
        ):
            if line.strip():
                digest, name = line.split(None, 1)
                want[name.strip()] = digest.upper()
    except OSError as err:
        return FAIL, "before\\nd-hashes.txt is missing: %s" % err
    bad = [n for n in ("fix-log.txt", "fix-saved.json") if sha(STATE / n).upper() != want.get(n)]
    if bad or not want:
        return FAIL, "changed since before: %s" % (", ".join(bad) or "no hashes read")
    return PASS, "fix log and saved fix file are identical to before the take"


def check_city_untouched(job: Path) -> tuple[str, str]:
    """Check 3: the City folder holds the same files, sizes and times as before."""
    try:
        text = (job / "before" / "city-manifest.txt").read_text(encoding="utf-8-sig")
    except OSError as err:
        return FAIL, "the City file list is missing: %s" % err
    old = {}
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            old[parts[0]] = (int(parts[1]), parts[2][:19].replace("T", " "))
    new = {}
    for line in city_manifest():
        parts = line.split("\t")
        new[parts[0]] = (int(parts[1]), parts[2][:19])
    if old != new:
        diff = sorted(set(old) ^ set(new) | {k for k in old if k in new and old[k] != new[k]})
        return FAIL, "the City folder changed: %s" % ", ".join(diff[:5])
    return PASS, "the City folder is the same: %d files, sizes and times unchanged" % len(old)


def check_chrome(job: Path) -> tuple[str, str]:
    """Check 4: his own Chrome's main processes are the same before and after the take."""
    try:
        b = (job / "before" / "chrome-before.txt").read_text(encoding="utf-8")
        a = (job / "after" / "chrome-after.txt").read_text(encoding="utf-8")
    except OSError as err:
        return FAIL, "chrome list missing: %s" % err
    if not b.strip():
        return FAIL, "the before list is empty, so nothing was compared"
    return (
        (PASS, "his Chrome main processes are unchanged")
        if a == b
        else (FAIL, "his Chrome changed")
    )


def same_pictures(new_video: Path, old_at: float, new_at: float, seconds: float = 2.0) -> bool:
    """Return True when a City stretch and its place in the new video match picture for picture."""
    graph = "[0:v]setpts=PTS-STARTPTS[a];[1:v]setpts=PTS-STARTPTS[b];[a][b]psnr=stats_file=-"
    text = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            "%.4f" % old_at,
            "-t",
            "%.2f" % seconds,
            "-i",
            str(CITY_MASTER),
            "-ss",
            "%.4f" % new_at,
            "-t",
            "%.2f" % seconds,
            "-i",
            str(new_video),
            "-filter_complex",
            graph,
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
    ).stdout
    rows = [ln for ln in text.splitlines() if ln.startswith("n:")]
    return len(rows) >= seconds * 25 and all("psnr_avg:inf" in ln for ln in rows)


def check_old_parts(job: Path) -> tuple[str, str]:
    """Check 5: the master is the City video plus the new part, the old pictures unchanged."""
    master = job / MASTER_NAME
    where = read_json(job / "nd-part.json")
    if where is None or not master.exists():
        return FAIL, "nd-part.json or the master is missing"
    start, length = float(where["start"]), float(where["length"])
    city_len = float(probe(CITY_MASTER)["format"]["duration"])
    new_len = float(probe(master)["format"]["duration"])
    if abs(new_len - (city_len + length)) > 0.5:
        return FAIL, "length %.2f s is not the City %.2f s plus the new part %.2f s" % (
            new_len,
            city_len,
            length,
        )
    # pictures before the new part, then the same pictures after it (shifted by its length)
    spots = [5.0, 30.0, start - 3.0, start + 10.0, start + 60.0, city_len - 40.0, city_len - 4.0]
    for t in spots:
        shift = 0.0 if t < start else length
        if not same_pictures(master, t, t + shift):
            return FAIL, "the pictures at City second %.1f differ in the new video" % t
    return (
        PASS,
        "length is the City %.1f s plus the new part %.1f s; "
        "%d old stretches identical, picture for picture"
        % (
            city_len,
            length,
            len(spots),
        ),
    )


def max_volume(video: Path, start: float, length: float) -> float:
    """Return the loudest point in dB over a stretch of sound; -99 when silent."""
    text = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "info",
            "-ss",
            "%.3f" % start,
            "-t",
            "%.3f" % length,
            "-i",
            str(video),
            "-af",
            "volumedetect",
            "-vn",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
    ).stderr
    for line in text.splitlines():
        if "max_volume:" in line:
            return float(line.split("max_volume:")[1].split("dB")[0])
    return -99.0


def check_sound(job: Path) -> tuple[str, str]:
    """Check 6: the old parts keep their voice; the new part is silent."""
    where = read_json(job / "nd-part.json")
    if where is None:
        return FAIL, "nd-part.json is missing"
    start, length = float(where["start"]), float(where["length"])
    for name in (MASTER_NAME, COPY_NAME):
        f = job / name
        if not f.exists() or not any(s["codec_type"] == "audio" for s in probe(f)["streams"]):
            return FAIL, "%s is missing or has no sound track" % name
    quiet = max_volume(job / MASTER_NAME, start + 0.2, length - 0.4)
    voice = max_volume(job / MASTER_NAME, 8.0, 30.0)
    if quiet > -60:
        return FAIL, "the new part is not silent (%.1f dB)" % quiet
    if voice < -30:
        return FAIL, "the first part lost her voice (%.1f dB)" % voice
    for at in (start + length + 20.0, start + length + 100.0):
        later = max_volume(job / MASTER_NAME, at, 30.0)
        if later < -30:
            return FAIL, "her voice is gone at %.0f s (%.1f dB)" % (at, later)
    return PASS, "new part silent (%.0f dB); her voice kept in the old parts (%.1f dB)" % (
        quiet,
        voice,
    )


def check_files(job: Path) -> tuple[str, str]:
    """Check 7: two files, the right sizes, the right length, played to the end with no error."""
    notes = []
    for name, size in ((MASTER_NAME, (2560, 1440)), (COPY_NAME, (1920, 1080))):
        f = job / name
        if not f.exists():
            return FAIL, "%s is missing" % name
        info = probe(f)
        vid = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
        if vid is None or (vid["width"], vid["height"]) != size:
            return FAIL, "%s is not %dx%d" % (name, *size)
        secs = float(info["format"]["duration"])
        if not MIN_SECONDS <= secs <= MAX_SECONDS:
            return FAIL, "%s is %.1f seconds, not %d to %d" % (
                name,
                secs,
                MIN_SECONDS,
                MAX_SECONDS,
            )
        play = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(f), "-f", "null", "-"],
            capture_output=True,
            text=True,
        )
        if play.returncode or play.stderr.strip():
            return FAIL, "%s does not play to the end: %s" % (name, play.stderr[:150])
        notes.append("%dx%d %.1f s" % (*size, secs))
    return PASS, "; ".join(notes)


def raw_takes(job: Path) -> list[str]:
    """Return the raw take paths listed, one per line, in raw-takes.txt."""
    try:
        text = (job / "raw-takes.txt").read_text(encoding="utf-8-sig")
    except OSError:
        return []
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def check_raw_kept(job: Path) -> tuple[str, str]:
    """Check 8: every raw take is still there, and none is empty."""
    raws = raw_takes(job)
    if not raws:
        return FAIL, "raw-takes.txt is missing or empty"
    gone = [r for r in raws if not Path(r).exists() or Path(r).stat().st_size < 1_000_000]
    return (
        (FAIL, "missing or tiny: %s" % ", ".join(gone))
        if gone
        else (PASS, "%d raw takes kept" % len(raws))
    )


def cut_frames(job: Path) -> tuple[str, str]:
    """Check 9, the machine part: frames of the whole video, the new part, the raw takes."""
    where = read_json(job / "nd-part.json")
    if where is None:
        return FAIL, "nd-part.json is missing"
    start, length = float(where["start"]), float(where["length"])
    out = job / "frames-new-part"
    out.mkdir(exist_ok=True)
    for old in out.glob("*.png"):
        old.unlink()
    run = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            "%.3f" % start,
            "-t",
            "%.3f" % length,
            "-i",
            str(job / MASTER_NAME),
            "-vf",
            "fps=2,scale=1920:-1",
            str(out / "n%03d.png"),
        ],
        capture_output=True,
        text=True,
    )
    n = len(list(out.glob("*.png")))
    whole = job / "frames-master"
    whole.mkdir(exist_ok=True)
    for old in whole.glob("*.png"):
        old.unlink()
    r1 = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(job / MASTER_NAME), "-vf", "fps=1/2,scale=960:-1",
         str(whole / "m%03d.png")],
        capture_output=True,
        text=True,
    )  # fmt: skip
    run = r1 if r1.returncode else run
    total = n + len(list(whole.glob("*.png")))
    for i, raw in enumerate(raw_takes(job), 1):
        rdir = job / ("frames-raw-%d" % i)
        rdir.mkdir(exist_ok=True)
        for old in rdir.glob("*.png"):
            old.unlink()
        r2 = subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                raw,
                "-vf",
                "fps=1/2,scale=1280:-1",
                str(rdir / "r%03d.png"),
            ],
            capture_output=True,
            text=True,
        )
        run = r2 if r2.returncode else run
        total += len(list(rdir.glob("*.png")))
    if run.returncode or not n:
        return FAIL, "frames could not be cut: %s" % run.stderr[:200]
    return PERSON, "%d frames cut (new part %d); a person looks at every one" % (total, n)


def pill_pixels(video: Path, at: float, count: int = 1, rate: float = 1.0) -> list[list[float]]:
    """Return the grey pictures (as lists) of the round picture in the pill from a video."""
    out = subprocess.run(
        [
            "ffmpeg", "-v", "error", "-ss", "%.3f" % at, "-i", str(video),
            "-vf", "fps=%g,crop=%d:%d:%d:%d,format=gray" % (rate, 100, 100, 2075, 18),
            "-frames:v", str(count), "-f", "rawvideo", "-",
        ],
        capture_output=True,
    ).stdout  # fmt: skip
    return [list(out[i : i + 10000]) for i in range(0, len(out) - 9999, 10000)]


def correlation(a: list[float], b: list[float]) -> float:
    """Return the correlation of two round pictures (inside the circle only), -1 to 1."""
    inside = [i for i in range(10000) if (i % 100 - 50) ** 2 + (i // 100 - 50) ** 2 < 47**2]
    xs, ys = [a[i] for i in inside], [b[i] for i in inside]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True))
    sxx, syy = sum((x - mx) ** 2 for x in xs), sum((y - my) ** 2 for y in ys)
    return sxy / ((sxx * syy) ** 0.5 or 1.0)


def check_no_face(job: Path) -> tuple[str, str]:
    """Check 10: her face is never in the pill of the new part (the raw take shows it there)."""
    where = read_json(job / "nd-part.json")
    if where is None:
        return FAIL, "nd-part.json is missing"
    raw = Path(where["raw"])
    ref = pill_pixels(raw, 40.0)
    if not ref:
        return FAIL, "the raw take could not be read, so the face reference is missing"
    face_ref = ref[0]
    raw_scores = [correlation(face_ref, p) for p in pill_pixels(raw, 8.0, 2, 1 / 60)]
    if not raw_scores or min(raw_scores) < 0.8:
        return FAIL, "sanity: the raw take's own pill scores %r against its reference" % raw_scores
    start, length = float(where["start"]), float(where["length"])
    pics = pill_pixels(job / MASTER_NAME, start, int(length * 4), 4)
    scores = [correlation(face_ref, p) for p in pics]
    if len(scores) < length * 4 - 2:
        return FAIL, "only %d pictures of the pill could be read" % len(scores)
    worst = max(scores)
    if worst > 0.75:
        return FAIL, "a picture in the pill looks like her face (score %.2f)" % worst
    return PASS, "%d pill pictures, highest face score %.2f (raw take's own: at least %.2f)" % (
        len(scores),
        worst,
        min(raw_scores),
    )


CHECKS = [
    ("1 one new speed reading", check_speed),
    ("2 no fix applied", check_no_fix),
    ("3 the City folder untouched", check_city_untouched),
    ("4 his Chrome untouched", check_chrome),
    ("5 the City video plus the new part", check_old_parts),
    ("6 sound: voice kept, new part silent", check_sound),
    ("7 two files, sizes, length, play to the end", check_files),
    ("8 raw takes kept", check_raw_kept),
    ("10 her face is not in the pill", check_no_face),
    ("9 frames cut for looking", cut_frames),
]
ONLY_A_PERSON = [
    "9 every frame of the new part and of the raw take looked at: no black frame, no device list,"
    " device name, hardware address, Wi-Fi name, his own pages or notifications",
    "1 a second speed test the program makes by itself inside one check cannot be seen"
    " by a machine",
    "the caption wording, and that the wait label is true",
    "nothing uploaded, pushed or posted (said by the one who ran it)",
]


def main(argv: list[str]) -> int:
    """Run the checks, write the results file, and return 0 only when no check failed."""
    if len(argv) != 2:
        print(__doc__)
        return 2
    job = Path(argv[1])
    target = job / "results-khadijah-demo2.json"
    results: dict = {
        "finished": False,
        "when": datetime.now().isoformat(timespec="seconds"),
        "checks": [],
        "only_a_person": ONLY_A_PERSON,
    }
    target.write_text(json.dumps(results, indent=2), encoding="utf-8")
    for name, fn in CHECKS:
        try:
            state, why = fn(job)
        except Exception as err:  # a check that cannot run is a fail, never a pass
            state, why = FAIL, "could not run: %r" % err
        results["checks"].append({"check": name, "state": state, "why": why})
        print("%-5s %s: %s" % (state, name, why))
    results["finished"] = True
    target.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return 1 if any(c["state"] == FAIL for c in results["checks"]) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
