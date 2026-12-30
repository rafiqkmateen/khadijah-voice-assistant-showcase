r"""Check a finished demo video against the finished-video test in docs\project\demo-video.md.

Purpose: run every check of section 3 that a machine can run on the finished file, say which
checks only a person can do (and who, and when), and write one results file.
Owner: maintainer. Version 1.1.0 (1.1.0: amended 2.1.0 rules: 2 to 4 minutes in all, Spanish and
Portuguese each under 30 seconds, checks 5, 6, 7 dropped, check 16 is three lights over the three
thirds of the English part, closing card without a count; 1.0.0: first version).

Run it (one command, from the project folder)::

    .venv\Scripts\python scripts\python\check_demo_video.py MASTER COPY ^
        --english 176 --spanish 26.8 --portuguese 28.2 --lines lines.json ^
        --thirds part_en1.mp4 part_en2.mp4 part_en3.mp4

``MASTER`` is the 2560 by 1440 file and ``COPY`` the 1920 by 1080 copy for sharing. Each part
length after ``--english``, ``--spanish`` and ``--portuguese`` is either a number of seconds or the
path of the part file (its length is read with ffprobe). The three parts sit in the master in that
order, English first, then the closing card, so the sound of each part is cut from the master by
those lengths. ``--thirds`` gives the lengths (or files) of the three thirds of the English part,
which were recorded by day, at dusk and at night; without it the English part is cut in equal
thirds. The first third must be brighter than the second and the second brighter than the third.

``lines.json`` holds the typed lines, for each language (``en``, ``es``, ``pt``) a list. An entry
is a plain string (the line that must be heard) or an object with these keys::

    {"typed": "...",              the line typed to her
     "spoken": "...",             what she says back, heard instead of the typed line (optional)
     "subtitle": "...",           English subtitle of the typed line (Spanish, Portuguese)
     "spoken_subtitle": "..."}    English subtitle of her answer (optional)

The Spanish and Portuguese subtitle files are read from ``--srt-es`` and ``--srt-pt`` (default
``es.srt`` and ``pt.srt`` beside the master).

The results file ``results-demo-video.json`` is written beside the master, first with
``"finished": false`` and again at the end with ``"finished": true``. A file that says false, or
that holds no checks, means the run never finished and proves nothing.

Honesty rules of this tool: a check it did not run is never a pass; a check that cannot run
(missing tool, missing file, error) is a fail; a check that needs a person is reported as
``needs-a-person`` and is never counted as passed; and if no machine check ran, the run fails.
"""

from __future__ import annotations

import argparse
import functools
import json
import re
import subprocess
import sys
import tempfile
import unicodedata
from datetime import datetime
from pathlib import Path

RESULTS_NAME = "results-demo-video.json"
PASS = "pass"
FAIL = "fail"
PERSON = "needs-a-person"

MASTER_SIZE = (2560, 1440)
COPY_SIZE = (1920, 1080)
COPY_LENGTH_SLACK = 1.0  # seconds the copy may differ from the master
MEAN_LOUDER_THAN_DB = -35.0
PEAK_BELOW_DB = 0.0
STILL_EVERY = 2  # seconds between cut pictures
WORD_MATCH = 0.8  # 8 of every 10 words
TOTAL_RANGE = (120.0, 240.0)  # 2 to 4 minutes in all
SHORT_PART_LIMIT = 30.0  # Spanish and Portuguese parts are each under 30 seconds
CARD_SECONDS = 5.0  # the closing card is about 5 seconds long
LIGHT_STEP = 5.0  # each light must be this much brighter than the next, on a 0 to 255 scale
THIRD_TRIM = 2.0  # seconds left out at each end of a third (the change of light)
LIGHTS = ("day", "dusk", "night")
MIN_SAMPLES = 3  # pictures needed in a brightness window
LANGUAGES = {"en": "English", "es": "Spanish", "pt": "Portuguese"}
WHISPER_ROOT = Path(__file__).resolve().parents[2] / "data" / "whisper-models"

# Checks that only a person can do: number -> (plain name, who, when).
PERSON_CHECKS = {
    1: (
        "the owner's own page closed, one Khadijah tab open",
        "the owner",
        "before recording; his page reopened with chrome.exe after the last take",
    ),
    2: (
        "Her microphone off on the page, OBS microphone muted",
        "the owner",
        "before recording",
    ),
    3: (
        "The planet shows in her pill (G key), saved choice put back after",
        "the owner",
        "before the first take; saved choice restored after the last take",
    ),
    4: (
        "Every card in the script opened once already",
        "the main session, with the owner",
        "before recording",
    ),
    22: (
        "the owner watches the whole video and says yes",
        "the owner",
        "after every other check has passed",
    ),
}

# Checks that need a person to look at the cut pictures: number -> (plain name, what to look for).
STILL_CHECKS = {
    12: ("Only her page on screen", "no tabs, bookmarks, address bar or other windows"),
    13: (
        "Nothing private on screen",
        "no money card opened, no device list, no email address, phone number, key or "
        "address bar; WhatsApp may show as a look if no phone number or private message shows",
    ),
    14: ("Every card fully loaded when shown", 'no "Reading..." or "Checking..." line'),
    15: ("Her face never on screen", "her pill shows the planet in every picture"),
    17: (
        "Starts on her title and Home, the 4-second caption over Home, ends on the closing card",
        "first pictures show the title, Home and the caption; the last picture is the card",
    ),
    21: (
        "Closing card has exactly three lines (no test count), inside the frame",
        "read the card still: KHADIJAH; Your own assistant, on your own system.; "
        "Built with Claude",
    ),
}


class CheckError(Exception):
    """A check could not be run or a tool returned an error."""


def run_tool(command):
    """Run a command and return the finished process with its text output."""
    return subprocess.run(
        [str(part) for part in command],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def probe(path):
    """Return what ffprobe reads from a file, as a dictionary."""
    if not Path(path).is_file():
        raise CheckError(f"file not found: {path}")
    done = run_tool(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", path]
    )
    if done.returncode != 0:
        raise CheckError(done.stderr.strip() or "ffprobe could not read the file")
    return json.loads(done.stdout)


def video_size(info):
    """Return (width, height) of the first video stream."""
    for stream in info.get("streams", []):
        if stream.get("codec_type") == "video":
            return int(stream["width"]), int(stream["height"])
    raise CheckError("no video stream")


def duration_of(info):
    """Return the length in seconds that ffprobe gave for the file."""
    try:
        return float(info["format"]["duration"])
    except (KeyError, ValueError, TypeError) as exc:
        raise CheckError("ffprobe gave no length") from exc


def audio_stream_count(info):
    """Return how many audio streams the file has."""
    return sum(1 for s in info.get("streams", []) if s.get("codec_type") == "audio")


def part_length(value):
    """Return a part length in seconds from a number or from a part file's own length."""
    if isinstance(value, (int, float)):
        return float(value)
    if Path(str(value)).is_file():
        return duration_of(probe(value))
    try:
        return float(value)
    except ValueError as exc:
        raise CheckError(f"not a length or a file: {value}") from exc


def entry(number, name, status, measured, pass_mark, **extra):
    """Return one results entry."""
    row = {
        "number": number,
        "name": name,
        "status": status,
        "measured": measured,
        "pass_mark": pass_mark,
    }
    row.update({k: v for k, v in extra.items() if v})
    return row


def guarded(number, name, pass_mark, work):
    """Run ``work`` and turn it into an entry; any error becomes a fail, never a pass.

    ``work`` returns (passed, measured) or (passed, measured, note).
    """
    try:
        result = work()
        passed, measured = result[0], result[1]
        note = result[2] if len(result) > 2 else None
    except (CheckError, OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        return entry(number, name, FAIL, f"could not run: {exc}", pass_mark)
    return entry(number, name, PASS if passed else FAIL, measured, pass_mark, person_note=note)


# ---------------------------------------------------------------- checks 8 to 11


def decode_errors(path):
    """Decode the whole file and return the errors ffmpeg printed (empty text means none)."""
    done = run_tool(["ffmpeg", "-v", "error", "-nostats", "-i", path, "-f", "null", "-"])
    return (
        done.stderr.strip() if done.returncode == 0 else (done.stderr.strip() or "decode failed")
    )


def check_plays(master):
    """Check 8: the file plays from start to end with no error."""

    def work():
        info = probe(master)
        length = duration_of(info)
        video_size(info)
        problems = decode_errors(master)
        if length <= 0:
            return False, "length is 0 seconds"
        if problems:
            return False, f"{length:.1f} s long, decode errors: {problems[:200]}"
        return True, f"plays start to end, {length:.1f} s long"

    return guarded(
        8,
        "Master plays start to end with no error",
        "ffprobe reads it, full decode has no error",
        work,
    )


def check_sizes(master, copy):
    """Check 9: the master is 2560 by 1440 and the 1080p copy 1920 by 1080 and plays."""

    def work():
        m_info, c_info = probe(master), probe(copy)
        m_size, c_size = video_size(m_info), video_size(c_info)
        m_len, c_len = duration_of(m_info), duration_of(c_info)
        problems = decode_errors(copy)
        text = (
            f"master {m_size[0]}x{m_size[1]}, copy {c_size[0]}x{c_size[1]}, "
            f"copy {c_len:.1f} s of master {m_len:.1f} s"
        )
        if problems:
            text += f", copy decode errors: {problems[:200]}"
        passed = (
            m_size == MASTER_SIZE
            and c_size == COPY_SIZE
            and not problems
            and abs(m_len - c_len) <= COPY_LENGTH_SLACK
        )
        return (
            passed,
            text,
            "that the master was cropped, not upscaled, is for a person to confirm",
        )

    return guarded(
        9,
        "Master 2560x1440, share copy 1920x1080 and it plays",
        "master exactly 2560x1440; copy exactly 1920x1080, plays, within 1 s of master length",
        work,
    )


def volume_levels(path):
    """Return (mean, peak) in decibels from ffmpeg's volume check of the audio."""
    done = run_tool(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            path,
            "-vn",
            "-af",
            "volumedetect",
            "-f",
            "null",
            "-",
        ]
    )
    mean = re.search(r"mean_volume:\s*(-?[\d.]+|-inf)\s*dB", done.stderr)
    peak = re.search(r"max_volume:\s*(-?[\d.]+|-inf)\s*dB", done.stderr)
    if not (mean and peak):
        raise CheckError("no audio levels (no audio track?)")
    return float(mean.group(1)), float(peak.group(1))


def check_loudness(master):
    """Check 10: audio mean louder than -35 dB and the peak below 0 dB."""

    def work():
        mean, peak = volume_levels(master)
        text = f"mean {mean:.1f} dB, peak {peak:.1f} dB"
        return mean > MEAN_LOUDER_THAN_DB and peak < PEAK_BELOW_DB, text

    return guarded(
        10,
        "Her voice audible and never clipping",
        "mean louder than -35 dB, peak below 0 dB",
        work,
    )


def check_audio_tracks(master):
    """Check 11: exactly one audio track."""

    def work():
        count = audio_stream_count(probe(master))
        return (
            count == 1,
            f"{count} audio track(s)",
            "that no voice of the owner's is in it is for a person's ear",
        )

    return guarded(11, "Exactly one audio track", "exactly 1 audio stream", work)


# ---------------------------------------------------------------- stills and brightness


def fresh_folder(base):
    """Return a folder that does not exist yet or is empty; never reuse or delete old stills."""
    base = Path(base)
    candidate, number = base, 1
    while candidate.exists() and any(candidate.iterdir()):
        number += 1
        candidate = base.with_name(f"{base.name}-{number}")
    candidate.mkdir(parents=True, exist_ok=True)
    return candidate


def cut_stills(master, folder, length, card_seconds=CARD_SECONDS):
    """Cut a picture every 2 seconds and the closing card still; return (pictures, card path).

    Pictures are named ``still_t00160s.jpg`` (the second in the video). The card still is cut
    from the middle of the last ``card_seconds`` and named ``closing-card.jpg``.
    """
    folder = Path(folder)
    done = run_tool(
        [
            "ffmpeg", "-y", "-v", "error", "-i", master, "-an",
            "-vf", f"fps=1/{STILL_EVERY}", "-q:v", "3", folder / "cut_%05d.jpg",
        ]
    )  # fmt: skip
    if done.returncode != 0:
        raise CheckError(done.stderr.strip() or "could not cut pictures")
    pictures = []
    for index, path in enumerate(sorted(folder.glob("cut_*.jpg"))):
        target = folder / f"still_t{index * STILL_EVERY:05d}s.jpg"
        path.replace(target)
        pictures.append(target)
    card = folder / "closing-card.jpg"
    at = max(0.0, length - card_seconds / 2)
    done = run_tool(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-ss",
            f"{at:.2f}",
            "-i",
            master,
            "-an",
            "-frames:v",
            "1",
            "-q:v",
            "2",
            card,
        ]
    )
    if done.returncode != 0 or not card.is_file() or card.stat().st_size == 0:
        raise CheckError(done.stderr.strip() or "could not cut the closing card still")
    return pictures, card


def measure_brightness(master):
    """Return the average brightness (0 to 255) of the picture at each 2 seconds."""
    done = run_tool(
        [
            "ffmpeg", "-hide_banner", "-nostats", "-i", master, "-an",
            "-vf", f"fps=1/{STILL_EVERY},scale=160:90,signalstats,metadata=mode=print:file=-",
            "-f", "null", "-",
        ]
    )  # fmt: skip
    values = [float(v) for v in re.findall(r"lavfi\.signalstats\.YAVG=([\d.]+)", done.stdout)]
    if done.returncode != 0 or not values:
        raise CheckError(done.stderr.strip()[:200] or "no brightness measured")
    return values


def window_mean(values, window):
    """Return (mean, count) of the brightness values whose second falls inside the window."""
    start, end = window
    picked = [v for i, v in enumerate(values) if start <= i * STILL_EVERY <= end]
    if len(picked) < MIN_SAMPLES:
        raise CheckError(f"only {len(picked)} picture(s) between {start:.0f} s and {end:.0f} s")
    return sum(picked) / len(picked), len(picked)


def third_windows(english_length, thirds=None):
    """Return the (start, end) window of each third of the English part, ends trimmed.

    ``thirds`` is the length of each third in seconds; without it the English part is cut in
    equal thirds. The first ``THIRD_TRIM`` and last ``THIRD_TRIM`` seconds of a third are left
    out because the light changes there.
    """
    sizes = list(thirds) if thirds else [english_length / 3] * 3
    if len(sizes) != len(LIGHTS):
        raise CheckError("three thirds are needed")
    windows, start = [], 0.0
    for size in sizes:
        windows.append((start + THIRD_TRIM, start + size - THIRD_TRIM))
        start += size
    return windows


def check_brightness(master, windows):
    """Check 16: the three thirds of the English part show three different light levels.

    Day must be brighter than dusk and dusk brighter than night, each step by ``LIGHT_STEP``.
    """

    def work():
        values = measure_brightness(master)
        means = [window_mean(values, window) for window in windows]
        text = ", ".join(
            f"{name} {mean:.1f} ({count} pictures, {w[0]:.0f}-{w[1]:.0f} s)"
            for name, (mean, count), w in zip(LIGHTS, means, windows, strict=True)
        )
        first = means[0][0] - means[1][0]
        second = means[1][0] - means[2][0]
        text += f"; day minus dusk {first:.1f}, dusk minus night {second:.1f}"
        note = (
            "the average of a whole third also follows what is on screen (footage, cards); "
            "a person looks at Home in each third"
        )
        return first >= LIGHT_STEP and second >= LIGHT_STEP, text, note

    return guarded(
        16,
        "Three lights: day, dusk and night thirds differ clearly in brightness",
        f"day brighter than dusk brighter than night, each step at least {LIGHT_STEP:.0f} levels "
        "(of 255)",
        work,
    )


# ---------------------------------------------------------------- speech and subtitles


def words(text):
    """Return the lower-case words of a text with accents taken off."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9']+", text)


def match_ratio(expected, heard_words):
    """Return the share of the expected line's words found among the heard words."""
    wanted = words(expected)
    if not wanted:
        return 1.0
    return sum(1 for w in wanted if w in heard_words) / len(wanted)


@functools.lru_cache(maxsize=1)
def whisper_model():
    """Load the local small speech-to-text model once."""
    try:
        from faster_whisper import WhisperModel  # noqa: PLC0415
    except ImportError as exc:
        raise CheckError("faster_whisper is not installed") from exc
    return WhisperModel(
        "small",
        device="cpu",
        compute_type="int8",
        cpu_threads=0,
        download_root=str(WHISPER_ROOT),
        local_files_only=True,
    )


def whisper_transcribe(wav, language):
    """Return the text heard in a sound file, in the given language code."""
    segments, _ = whisper_model().transcribe(
        str(wav), language=language, beam_size=1, vad_filter=False
    )
    return " ".join(s.text for s in segments)


def normalise_lines(raw):
    """Return the lines of one language as dictionaries with a ``typed`` key at least."""
    rows = []
    for item in raw:
        row = {"typed": item} if isinstance(item, str) else dict(item)
        if not str(row.get("typed", "")).strip():
            raise CheckError("a typed line is empty")
        rows.append(row)
    return rows


def load_lines(path):
    """Read the typed-lines file and return {language code: list of line dictionaries}."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {code: normalise_lines(data.get(code, [])) for code in LANGUAGES}


def part_starts(lengths):
    """Return {code: (start, length)} of each part inside the master (English first)."""
    start, spans = 0.0, {}
    for code in LANGUAGES:
        spans[code] = (start, lengths[code])
        start += lengths[code]
    return spans


def check_speech(master, lengths, lines, transcribe=whisper_transcribe):
    """Check 18: every typed line is heard; at least 8 of 10 words match."""

    def work():
        weak, total = [], 0
        with tempfile.TemporaryDirectory(prefix="demo-speech-") as scratch:
            for code, (start, length) in part_starts(lengths).items():
                rows = lines[code]
                if not rows:
                    raise CheckError(f"no typed lines given for {LANGUAGES[code]}")
                wav = Path(scratch) / f"{code}.wav"
                done = run_tool(
                    [
                        "ffmpeg", "-y", "-v", "error",
                        "-ss", f"{start:.2f}", "-t", f"{length:.2f}",
                        "-i", master, "-vn", "-ac", "1", "-ar", "16000", wav,
                    ]
                )  # fmt: skip
                if done.returncode != 0:
                    raise CheckError(
                        f"could not cut the {LANGUAGES[code]} sound: {done.stderr.strip()[:150]}"
                    )
                heard = transcribe(wav, code)
                heard_words = set(words(heard))
                for row in rows:
                    total += 1
                    ratio = match_ratio(row.get("spoken") or row["typed"], heard_words)
                    if ratio < WORD_MATCH:
                        line = row.get("spoken") or row["typed"]
                        weak.append(f"{LANGUAGES[code]} {ratio:.0%}: {line[:50]}")
        text = f"{total - len(weak)} of {total} lines matched"
        if weak:
            text += "; below 80%: " + " | ".join(weak)
        return not weak and total > 0, text

    return guarded(
        18,
        "Every typed line is spoken (speech to text)",
        "each line at least 8 of 10 words heard",
        work,
    )


def parse_srt(path):
    """Return the cues of a subtitle file as (start, end, text) tuples."""
    raw = Path(path).read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    cues = []
    for block in re.split(r"\n\s*\n", raw.strip()):
        rows = [r for r in block.split("\n") if r.strip()]
        stamp = next((r for r in rows if "-->" in r), None)
        if stamp is None:
            continue
        found = re.findall(r"(\d+):(\d+):(\d+)[,.](\d+)", stamp)
        if len(found) != 2:
            raise CheckError(f"bad time line: {stamp}")
        a, b = (int(h) * 3600 + int(m) * 60 + int(s) + float("0." + f) for h, m, s, f in found)
        text = " ".join(rows[rows.index(stamp) + 1 :])
        cues.append((a, b, text))
    return cues


def strip_speaker(text):
    """Take a leading speaker label such as ``You:`` or ``Khadijah:`` off a cue."""
    return re.sub(r"^\s*(you|khadijah)\s*:\s*", "", text, flags=re.IGNORECASE)


def check_subtitles(srt_files, lengths, lines):
    """Check 19: Spanish and Portuguese subtitle files exist and every cue matches a line."""

    def work():
        problems, checked = [], 0
        for code in ("es", "pt"):
            name = LANGUAGES[code]
            path = Path(srt_files[code])
            if not path.is_file():
                problems.append(f"{name} subtitle file missing: {path}")
                continue
            expected = [
                t
                for row in lines[code]
                for t in (row.get("subtitle"), row.get("spoken_subtitle"))
                if t
            ]
            if not expected:
                problems.append(f"{name}: the lines file gives no expected subtitles")
                continue
            cues = parse_srt(path)
            if not cues:
                problems.append(f"{name}: subtitle file has no cues")
                continue
            for text in expected:
                best = max(match_ratio(text, set(words(strip_speaker(c[2])))) for c in cues)
                checked += 1
                if best < WORD_MATCH:
                    problems.append(f'{name}: no cue matches "{text[:40]}" (best {best:.0%})')
            expected_words = [set(words(t)) for t in expected]
            for start, end, text in cues:
                checked += 1
                best = max(match_ratio(strip_speaker(text), w) for w in expected_words)
                if best < WORD_MATCH:
                    problems.append(
                        f'{name}: cue "{text[:40]}" matches no typed line (best {best:.0%})'
                    )
                if end <= start or end > lengths[code] + 1.0:
                    problems.append(f'{name}: cue "{text[:40]}" has times outside the part')
        text = f"{checked} matches checked, all good" if not problems else "; ".join(problems)
        note = "a person looks at a Spanish and a Portuguese still to see the subtitles on screen"
        return not problems and checked > 0, text, note

    return guarded(
        19,
        "Subtitle files exist and each cue matches the typed line",
        "both files exist; every expected subtitle has a cue (8 of 10 words) and every cue a line",
        work,
    )


def check_lengths(lengths, total=None):
    """Check 20: 2 to 4 minutes in all; Spanish and Portuguese each under 30 seconds.

    ``total`` is the length of the whole video; without it the three parts and the card count.
    """

    def work():
        en, es, pt = lengths["en"], lengths["es"], lengths["pt"]
        whole = total if total is not None else en + es + pt + CARD_SECONDS
        text = (
            f"English {en:.1f} s, Spanish {es:.1f} s, Portuguese {pt:.1f} s, {whole:.1f} s in all"
        )
        low, high = TOTAL_RANGE
        passed = (
            low <= whole <= high
            and 0 < en
            and 0 < es < SHORT_PART_LIMIT
            and 0 < pt < SHORT_PART_LIMIT
        )
        return passed, text

    return guarded(
        20,
        "Part lengths",
        "2 to 4 minutes (120 to 240 s) in all; Spanish and Portuguese each under 30 s",
        work,
    )


def check_parts_fit(master_length, lengths):
    """Return a fail note when the parts together are longer than the master, else None."""
    total = sum(lengths.values())
    if total > master_length + COPY_LENGTH_SLACK:
        return f"parts add up to {total:.1f} s but the master is only {master_length:.1f} s"
    return None


# ---------------------------------------------------------------- the whole run


def person_entries():
    """Return the results entries for the checks only a person can do."""
    return [
        entry(
            number,
            name,
            PERSON,
            "not checked by the tool",
            "a person confirms it",
            who=who,
            when=when,
        )
        for number, (name, who, when) in PERSON_CHECKS.items()
    ]


def still_entries(pictures, card, folder, error):
    """Return the entries for the checks done by a person's look at the cut pictures."""
    rows = []
    for number, (name, look_for) in STILL_CHECKS.items():
        if error or not pictures:
            rows.append(
                entry(number, name, FAIL, f"no pictures to read: {error or 'none cut'}", look_for)
            )
            continue
        if number == 21:
            where = f"read {card}"
        elif number == 17:
            where = f"read {pictures[0].name}, {pictures[-1].name} and {card.name} in {folder}"
        else:
            where = f"{len(pictures)} pictures in {folder} (one every {STILL_EVERY} s)"
        rows.append(
            entry(
                number,
                name,
                PERSON,
                where,
                f"a person looks: {look_for}",
                who="the main session, then the owner",
                when="after the machine checks pass",
            )
        )
    return rows


def save_results(path, results):
    """Write the results file."""
    Path(path).write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")


def summarise(checks):
    """Return the summary block; a run where no machine check ran is never a success."""
    machine = [c for c in checks if c["status"] in (PASS, FAIL)]
    failed = [c["number"] for c in machine if c["status"] == FAIL]
    person = sorted(c["number"] for c in checks if c["status"] == PERSON)
    return {
        "machine_checks_run": len(machine),
        "machine_passed": len(machine) - len(failed),
        "machine_failed": failed,
        "needs_a_person": person,
        "machine_checks_all_passed": bool(machine) and not failed,
    }


def run_checks(
    master,
    copy,
    lengths,
    lines,
    srt_files,
    stills_folder=None,
    thirds=None,
    transcribe=whisper_transcribe,
    results_path=None,
):
    """Run every machine check, write the results file and return the results dictionary."""
    master, copy = Path(master), Path(copy)
    results_path = Path(results_path or master.with_name(RESULTS_NAME))
    results = {
        "tool": "check_demo_video.py",
        "run_at": datetime.now().isoformat(timespec="seconds"),
        "master": str(master),
        "copy": str(copy),
        "finished": False,
        "checks": [],
        "summary": summarise([]),
    }
    save_results(results_path, results)

    checks = person_entries()
    checks.append(check_plays(master))
    checks.append(check_sizes(master, copy))
    checks.append(check_loudness(master))
    checks.append(check_audio_tracks(master))
    try:
        master_length = duration_of(probe(master))
    except CheckError:
        master_length = 0.0
    checks.append(check_lengths(lengths, master_length or None))
    fit = check_parts_fit(master_length, lengths)
    if fit:
        for row in checks:
            if row["number"] == 20 and row["status"] == PASS:
                row.update(status=FAIL, measured=f"{row['measured']}; {fit}")

    folder, pictures, card, cut_error = None, [], None, ""
    try:
        folder = fresh_folder(stills_folder or master.with_name(f"{master.stem}-stills"))
        pictures, card = cut_stills(master, folder, master_length)
    except (CheckError, OSError) as exc:
        cut_error = str(exc)
    checks.extend(still_entries(pictures, card, folder, cut_error))

    try:
        checks.append(check_brightness(master, third_windows(lengths["en"], thirds)))
    except CheckError as exc:
        checks.append(entry(16, "Three lights: day, dusk and night thirds", FAIL, str(exc), ""))
    checks.append(check_speech(master, lengths, lines, transcribe))
    checks.append(check_subtitles(srt_files, lengths, lines))

    checks.sort(key=lambda c: c["number"])
    results.update(checks=checks, summary=summarise(checks), finished=True)
    save_results(results_path, results)
    results["results_path"] = str(results_path)
    return results


def format_report(results):
    """Return the plain-text report for the screen."""
    out = [f"Demo video check: {results['master']}", ""]
    for c in results["checks"]:
        out.append(f"{c['number']:>2}  {c['status'].upper():<14} {c['name']}")
        if c["status"] != PERSON:
            out.append(f"      measured: {c['measured']}")
            out.append(f"      pass mark: {c['pass_mark']}")
    summary = results["summary"]
    out += ["", "NEEDS A PERSON (never counted as passed):"]
    for c in results["checks"]:
        if c["status"] == PERSON:
            out.append(f"  {c['number']:>2} {c['name']} -- who: {c['who']}; when: {c['when']}")
            if c["number"] in STILL_CHECKS:
                out.append(f"      look at: {c['measured']} ({c['pass_mark']})")
    notes = [c for c in results["checks"] if c.get("person_note")]
    if notes:
        out += ["", "A PERSON ALSO CONFIRMS PART OF THESE:"]
        out += [f"  {c['number']:>2} {c['person_note']}" for c in notes]
    verdict = "ALL PASSED" if summary["machine_checks_all_passed"] else "FAILED"
    out += [
        "",
        f"Machine checks: {summary['machine_passed']} of {summary['machine_checks_run']} passed "
        f"-> {verdict}. Failed: {summary['machine_failed'] or 'none'}.",
        f"Still needing a person: {summary['needs_a_person']}.",
        f"Results file: {results.get('results_path')}",
    ]
    return "\n".join(out)


def build_parser():
    """Return the command-line parser."""
    parser = argparse.ArgumentParser(
        description="Check a finished demo video (demo-video.md section 3)."
    )
    parser.add_argument("master", help="the master video (2560 by 1440)")
    parser.add_argument("copy", help="the 1080p copy for sharing")
    for name in LANGUAGES.values():
        parser.add_argument(
            f"--{name.lower()}", required=True, help=f"{name} part: seconds or the part file"
        )
    parser.add_argument("--lines", required=True, help="JSON file of the typed lines")
    parser.add_argument(
        "--srt-es", help="Spanish subtitle file (default es.srt beside the master)"
    )
    parser.add_argument(
        "--srt-pt", help="Portuguese subtitle file (default pt.srt beside the master)"
    )
    parser.add_argument(
        "--stills-dir", help="folder for the cut pictures (default beside the master)"
    )
    parser.add_argument(
        "--thirds",
        nargs=3,
        metavar=("DAY", "DUSK", "NIGHT"),
        help="length (seconds or file) of each third of the English part; default equal thirds",
    )
    return parser


def main(argv=None):
    """Run from the command line; return 0 only when every machine check passed."""
    sys.stdout.reconfigure(errors="replace")
    args = build_parser().parse_args(argv)
    master = Path(args.master)
    try:
        lengths = {
            code: part_length(getattr(args, name.lower())) for code, name in LANGUAGES.items()
        }
        lines = load_lines(args.lines)
        thirds = [part_length(v) for v in args.thirds] if args.thirds else None
    except (CheckError, OSError, ValueError) as exc:
        print(f"Cannot start: {exc}")
        return 2
    srt_files = {
        "es": args.srt_es or master.with_name("es.srt"),
        "pt": args.srt_pt or master.with_name("pt.srt"),
    }
    results = run_checks(
        master,
        args.copy,
        lengths,
        lines,
        srt_files,
        stills_folder=args.stills_dir,
        thirds=thirds,
    )
    print(format_report(results))
    return 0 if results["summary"]["machine_checks_all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
