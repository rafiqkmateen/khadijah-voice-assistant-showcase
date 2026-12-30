r"""Build the City demo video from the takes recorded by scripts\powershell\demo.

Purpose: join the three English thirds (day, dusk, night), the Spanish part and the Portuguese
part, add the opening text and the day-and-night caption, trim her longest answers at a sentence
end, add the English subtitles and the closing card, and write the 2560 by 1440 master, the
1920 by 1080 copy for sharing, the subtitle files, the typed-lines file for the checks tool and
a thumbnail.
Owner: maintainer. Version 1.1.0 (2026-11-16).

Run it (one command, from the project folder)::

    .venv\Scripts\python scripts\python\build_city_demo_video.py ^
        --english takes\english1-....json takes\english2-....json takes\english3-....json ^
        --es takes\es-....json --pt takes\pt-....json --subtitles subtitles.json --out OUTDIR

Each ``--english`` (three files, the thirds in order), ``--es`` and ``--pt`` is a marks file
written by a take script: it names the OBS recording and gives the second of each step.
``subtitles.json`` holds the English wording of each Spanish and Portuguese line, in order::

    {"es": [{"subtitle": "Hello ...", "spoken_subtitle": "I'm Khadijah, ..."}], "pt": [...]}

A missing ``spoken_subtitle`` leaves that answer without a cue. The run prints, for every line
whose answer was trimmed, the words that were kept (``cuts.json`` in OUTDIR holds them too).
Nothing runs when the file is imported.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

MASTER_SIZE = "2560x1440"
COPY_SIZE = "1920:1080"
TITLE_LINES = (
    "K H A D I J A H",
    "Designed and directed by Rafiq  ·  Built with Claude",
)
TITLE_START = 6.6  # seconds into the video: after her own title has gone
TITLE_FADE = 0.6
TITLE_HOLD = 2.0
GEORGIA = r"C\:/Windows/Fonts/georgia.ttf"
GEORGIA_ITALIC = r"C\:/Windows/Fonts/georgiai.ttf"
CAPTION_TEXT = "The picture follows the real time of day. Day by day, night by night."
CAPTION_SECONDS = 4.0
CLOSING_LINES = (
    "KHADIJAH",
    "Your own assistant, on your own system.",
    "Built with Claude",
)
CARD_SECONDS = 5
OPENING_SECONDS = 3.0  # the day-and-night caption follows this long after the Home look starts
TITLE_LEAD = 0.4  # seconds after the reload mark, past the blank frame
# Seconds of her answer kept for the long ones (the step name before "-typed"); shorter stay whole.
KEEP_ENGLISH = {"row3": 6.0, "row9-weather": 4.0, "row10-calendar": 16.0, "row11-tasks": 9.0}
KEEP_LANGUAGE = {"line1": 8.0, "line2": 4.0}
PLACE_KEEP = 2.2  # seconds shown of each place in the walk (the rest of each hold is dropped)
SENTENCE_PAUSE = 0.3  # a full stop counts as a sentence end only with this pause after it
CUT_SLACK = 4.0  # an answer is trimmed only if it runs this much longer than the seconds kept
FADE = 0.25
LANGUAGE_WAIT = 1.9  # wait kept in the language parts (the typed line shows)
TAIL_KEPT = 0.7  # seconds kept after she stops talking
WAIT_KEPT = 0.5  # seconds kept of the wait between a typed line and her first word
FONT = "C\\:/Windows/Fonts/segoeuib.ttf"
SUBTITLE_STYLE = (
    "Alignment=2,FontName=Segoe UI,FontSize=14,Outline=1,Shadow=0,MarginV=55,"
    "PrimaryColour=&H00FFFFFF&,OutlineColour=&H00000000&,BorderStyle=1"
)
ENCODE = [
    "-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "19", "-b:v", "40M",
    "-maxrate", "60M", "-pix_fmt", "yuv420p", "-r", "30",
    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
]  # fmt: skip


def run(args: list[str], label: str, work: Path) -> None:
    """Run ffmpeg quietly in the work folder; stop the build with a plain message on failure."""
    print(f"RUN {label}", flush=True)
    done = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args],
        cwd=work,
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        sys.exit(f"FAILED {label}: {done.stderr.strip()[:400]}")


def read_marks(path: str) -> dict:
    """Read a marks file written by a take script; add a step -> second table."""
    raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    raw["steps"] = {}
    for mark in raw["marks"]:
        raw["steps"].setdefault(mark["step"], float(mark["at"]))
    return raw


def spoken_lines(marks: dict) -> list[dict]:
    """Return the typed lines of a take, in order, each with her logged reply."""
    rows = []
    for mark in marks["marks"]:
        if mark["step"].endswith("-spoken") and mark.get("typed"):
            rows.append(
                {
                    "step": mark["step"][: -len("-spoken")],
                    "typed": mark["typed"],
                    "reply": mark.get("reply") or "",
                }
            )
    return rows


def srt_time(seconds: float) -> str:
    """Return a time as an SRT stamp, hours:minutes:seconds,milliseconds."""
    seconds = max(seconds, 0.0)
    whole = int(seconds)
    millis = int(round((seconds - whole) * 1000))
    if millis == 1000:
        whole, millis = whole + 1, 0
    return f"{whole // 3600:02d}:{whole % 3600 // 60:02d}:{whole % 60:02d},{millis:03d}"


def write_srt(path: Path, cues: list[tuple[float, float, str]]) -> None:
    """Write subtitle cues as an SRT file."""
    blocks = [
        f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{text}\n" for i, (a, b, text) in enumerate(cues, 1)
    ]
    path.write_text("\n".join(blocks), encoding="utf-8")


def probe_silence(rec: str, after: float, before: float) -> tuple[list[float], list[float]]:
    """Return the seconds where quiet starts and where sound starts in a stretch of a recording."""
    done = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-ss",
            f"{after:.2f}",
            "-t",
            f"{before - after:.2f}",
            "-i",
            rec,
            "-vn",
            "-af",
            "silencedetect=noise=-38dB:d=0.25",
            "-f",
            "null",
            "-",
        ],  # fmt: skip
        capture_output=True,
        text=True,
        check=False,
    )
    starts = [after + float(x) for x in re.findall(r"silence_start: ([0-9.]+)", done.stderr)]
    ends = [after + float(x) for x in re.findall(r"silence_end: ([0-9.]+)", done.stderr)]
    return starts, ends


def word_times(
    rec: str, language: str, start: float, stop: float
) -> list[tuple[str, float, float]]:
    """Return each word speech to text hears between two seconds, with its start and end second."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import check_demo_video as checks  # noqa: PLC0415

    wav = Path(rec).with_suffix(".words.wav")
    done = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-ss",
            f"{start:.2f}",
            "-t",
            f"{stop - start:.2f}",
            "-i",
            rec,
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            str(wav),
        ],  # fmt: skip
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        sys.exit(f"FAILED word sound: {done.stderr.strip()[:300]}")
    segments, _ = checks.whisper_model().transcribe(
        str(wav), language=language, beam_size=1, vad_filter=False, word_timestamps=True
    )
    found = [(w.word.strip(), start + w.start, start + w.end) for s in segments for w in s.words]
    wav.unlink(missing_ok=True)
    return found


def sentence_lengths(reply: str) -> list[int]:
    """Return the running length in characters at the end of each sentence of a logged reply."""
    total, out = 0, []
    for sentence in re.split(r"(?<=[.!?])\s+", reply.strip()):
        total += len(sentence) + 1
        out.append(total)
    return out


def pause_cut(
    rec: str, window: tuple[float, float], keep: float, reply: str
) -> tuple[float, str, int] | None:
    """Cut a Spanish or Portuguese answer at the pause nearest the end of a sentence of the reply.

    Speech to text puts full stops in the wrong places in these languages, so the place of a
    sentence end is estimated from the logged reply (the share of its letters up to that
    sentence) and the cut is the quiet gap closest to it.
    """
    onset, stop = window
    lengths = sentence_lengths(reply)
    sentences = re.split(r"(?<=[.!?])\s+", reply.strip())
    for count, size in enumerate(lengths, 1):
        estimate = onset + size / lengths[-1] * (stop - onset)
        if estimate >= onset + keep:
            break
    else:
        return None
    if count >= len(lengths) or stop - estimate < 1.5:
        return None
    starts, _ = probe_silence(rec, estimate - 2.5, min(estimate + 2.5, stop))
    if not starts:
        return None
    gap = min(starts, key=lambda s: abs(s - estimate))
    return gap + 0.1, " ".join(sentences[:count]), count


def choose_cut(
    rec: str, language: str, window: tuple[float, float], keep: float, reply: str
) -> tuple[float, str, int] | None:
    """Return where to cut a long answer, the words kept and their sentence count, or None.

    The cut is the end of the first sentence that finishes ``keep`` seconds or more after she
    starts talking, so no answer ever stops in the middle of a sentence. A sentence end is a
    full stop heard with a pause after it; when the logged reply is a real one, the words
    heard up to it must also be about as long as the reply's first sentences (speech to text
    sometimes puts a full stop after "82 degrees").
    """
    onset, stop = window
    if stop - onset <= keep + CUT_SLACK:
        return None
    reliable = bool(reply.strip()) and not reply.strip().startswith("[")
    lengths = sentence_lengths(reply) if reliable else []
    if language != "en" and lengths:
        return pause_cut(rec, (onset, stop), keep, reply)
    heard = word_times(rec, language, onset - 0.3, stop + 0.3)
    for i, (word, _, end) in enumerate(heard):
        pause = heard[i + 1][1] - end if i + 1 < len(heard) else 9.0
        if not word.endswith((".", "?", "!")) or pause < SENTENCE_PAUSE or end < onset + keep:
            continue
        kept = " ".join(w for w, _, _ in heard[: i + 1])
        count = sum(1 for w, _, _ in heard[: i + 1] if w.endswith((".", "?", "!")))
        if lengths:
            match = [
                k for k, size in enumerate(lengths, 1) if 0.8 <= (len(kept) + 1) / size <= 1.25
            ]
            if not match:
                continue
            count = match[0]
        if stop - end < 1.5:
            return None
        return end + 0.2, kept, count
    return None


class Timeline:
    """The kept stretches of one recording, and where each moment falls in the cut part."""

    def __init__(self, segments: list[tuple[float, float]]) -> None:
        """Keep the segments, each a start and an end second of the recording."""
        self.segments = segments

    def where(self, second: float) -> float:
        """Return the second in the cut part for a second of the recording."""
        done = 0.0
        for start, end in self.segments:
            if second < start:
                return done
            if second <= end:
                return done + second - start
            done += end - start
        return done

    @property
    def length(self) -> float:
        """Return the length of the cut part."""
        return sum(end - start for start, end in self.segments)


def speech_span(rec: str, typed: float, spoken: float) -> tuple[float, float]:
    """Return the seconds her voice starts and stops after a typed line."""
    after = typed + 0.5
    starts, ends = probe_silence(rec, after, spoken)
    quiet_first = bool(starts) and starts[0] <= after + 0.3
    onset = ends[0] if quiet_first and ends else after
    runs_to_end = bool(starts) and (len(starts) > len(ends) or ends[-1] >= spoken - 0.1)
    stop = starts[-1] if runs_to_end else spoken
    return onset, max(stop, onset)


def subtract(segments: list[tuple[float, float]], removals: list[tuple[float, float]]) -> list:
    """Take stretches of time out of the kept segments (shortening the holds on looks)."""
    for cut_start, cut_end in sorted(removals):
        kept = []
        for start, end in segments:
            if cut_end <= start or cut_start >= end:
                kept.append((start, end))
                continue
            if cut_start - start > 0.2:
                kept.append((start, cut_start))
            if end - cut_end > 0.2:
                kept.append((cut_end, end))
        segments = kept
    return segments


def plan(
    marks: dict,
    window: tuple[float, float],
    keep: dict[str, float],
    options: dict,
) -> tuple[Timeline, dict]:
    """Choose the kept stretches of a take; return them and what was done for each typed line.

    Each line gets ``{"onset", "end", "cut", "kept"}``: the seconds her voice starts and stops,
    the second an over-long answer is cut at (the end of a sentence) and the words kept, or
    None. The wait before she speaks is cut down, idle time after she stops is dropped, and so
    is the rest of a cut answer. ``options`` holds ``language``, ``wait`` and ``removals``.
    """
    steps, rec = marks["steps"], marks["recording"]
    start, end = window
    segments, info, here = [], {}, start
    for row in spoken_lines(marks):
        step = row["step"]
        typed, spoken = steps[f"{step}-typed"], steps[f"{step}-spoken"]
        onset, stop = speech_span(rec, typed, spoken)
        found = None
        if step in keep:
            found = choose_cut(rec, options["language"], (onset, stop), keep[step], row["reply"])
        cut, kept, count = found if found else (None, None, 0)
        info[step] = {"onset": onset, "end": stop, "cut": cut, "kept": kept, "count": count}
        if onset - typed > options["wait"] + 1.2:
            segments.append((here, typed + options["wait"]))
            here = onset - 0.6
        if cut is not None:
            segments.append((here, cut))
            here = spoken - 0.3 if spoken - stop > 3.0 else min(stop + 0.3, spoken)
        elif spoken - stop > 3.0:
            segments.append((here, stop + TAIL_KEPT))
            here = spoken - 0.3
    segments.append((here, end))
    return Timeline(subtract(segments, options["removals"])), info


def cut_part(marks: dict, timeline: Timeline, tail: str, target: Path, work: Path) -> None:
    """Cut the kept stretches of a recording, join them with short sound fades, and encode."""
    parts, joined = [], []
    count = len(timeline.segments)
    for i, (start, end) in enumerate(timeline.segments):
        fades = []
        if i > 0:
            fades.append("afade=t=in:st=0:d=0.12")
        if i < count - 1:
            fades.append(f"afade=t=out:st={max(end - start - FADE, 0):.2f}:d={FADE}")
        sound = ",".join(fades) or "anull"
        parts.append(
            f"[0:v]trim=start={start:.2f}:end={end:.2f},setpts=PTS-STARTPTS[v{i}];"
            f"[0:a]atrim=start={start:.2f}:end={end:.2f},asetpts=PTS-STARTPTS,{sound}[a{i}]"
        )
        joined.append(f"[v{i}][a{i}]")
    final = tail if tail.startswith("[") else f"[vc]{tail}[vo]"
    graph = ";".join(parts) + f";{''.join(joined)}concat=n={count}:v=1:a=1[vc][ac];{final}"
    args = ["-i", marks["recording"], "-filter_complex", graph, "-map", "[vo]", "-map", "[ac]"]
    run([*args, *ENCODE, str(target)], target.stem, work)


def title_graph() -> str:
    """Return the opening title pieces: a soft band, a thin line and two lines of text."""
    first, last = TITLE_START, TITLE_START + 2 * TITLE_FADE + TITLE_HOLD
    fade_in = f"fade=t=in:st={first}:d={TITLE_FADE}:alpha=1"
    fade_out = f"fade=t=out:st={last - TITLE_FADE}:d={TITLE_FADE}:alpha=1"
    alpha = (
        f"if(lt(t,{first}),0,if(lt(t,{first + TITLE_FADE}),(t-{first})/{TITLE_FADE},"
        f"if(lt(t,{last - TITLE_FADE}),1,if(lt(t,{last}),({last}-t)/{TITLE_FADE},0))))"
    )
    return (
        "color=c=black:s=2560x230:r=30:d=12,format=rgba,"
        f"geq=r=0:g=0:b=0:a='102*pow(sin(PI*Y/H),0.6)',{fade_in},{fade_out}[band];"
        f"color=c=0x8fd0ff:s=205x2:r=30:d=12,format=rgba,{fade_in},{fade_out}[accent];"
        "[base][band]overlay=x=0:y=1037[withband];"
        "[withband][accent]overlay=x=(W-w)/2:y=1077[withline];"
        f"[withline]drawtext=fontfile='{GEORGIA}':textfile=title1.txt:fontsize=72:"
        f"fontcolor=white:alpha='{alpha}':x=(w-text_w)/2:y=1100,"
        f"drawtext=fontfile='{GEORGIA_ITALIC}':textfile=title2.txt:fontsize=37:"
        f"fontcolor=0xdfe8ee:alpha='{alpha}':x=(w-text_w)/2:y=1192[titled]"
    )


def video_tail(opening: float | None) -> str:
    """Return the video filters for a part (for the first third, with the opening title)."""
    if opening is None:
        return "fps=30,format=yuv420p"
    title_end = TITLE_START + 2 * TITLE_FADE + TITLE_HOLD
    begin = max(opening + OPENING_SECONDS + 0.5, title_end + 0.2)  # after the title has faded
    caption = (
        f"drawtext=fontfile='{FONT}':textfile=caption.txt:fontsize=64:fontcolor=white:"
        f"box=1:boxcolor=black@0.55:boxborderw=28:x=(w-text_w)/2:y=h*0.83:"
        f"enable='between(t,{begin:.2f},{begin + CAPTION_SECONDS:.2f})'"
    )
    return f"[vc]fps=30,format=yuv420p[base];{title_graph()};[titled]{caption}[vo]"


def heard_text(rec: str, language: str, start: float, stop: float) -> str:
    """Return what speech to text hears between two seconds of a recording."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import check_demo_video as checks  # noqa: PLC0415

    wav = Path(rec).with_suffix(".kept.wav")
    done = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-ss",
            f"{start:.2f}",
            "-t",
            f"{stop - start:.2f}",
            "-i",
            rec,
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            str(wav),
        ],  # fmt: skip
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        sys.exit(f"FAILED kept sound: {done.stderr.strip()[:300]}")
    text = checks.whisper_transcribe(wav, language).strip()
    wav.unlink(missing_ok=True)
    return text


def spoken_text(rec: str, language: str, row: dict, start: float, info: dict) -> str:
    """Return the words that play for a line.

    The logged reply is the true text of what she says: a cut answer gives its first sentences
    (as many as were kept), an answer left whole gives all of it. When the logged reply is
    empty or only an action tag, speech to text on the kept sound is used instead.
    """
    reply = row["reply"].strip()
    if reply and not reply.startswith("["):
        if info["count"]:
            sentences = re.split(r"(?<=[.!?])\s+", reply)
            return " ".join(sentences[: info["count"]])
        return reply
    stop = info["cut"] if info["cut"] is not None else info["end"] + 0.2
    return heard_text(rec, language, max(info["onset"] - 0.2, 0.0), stop)


def note_lines(code: str, marks: dict, info: dict, language: str, store: dict) -> None:
    """Work out the heard words of every typed line; print the ones that were trimmed."""
    steps = marks["steps"]
    for row in spoken_lines(marks):
        step = row["step"]
        text = spoken_text(marks["recording"], language, row, steps[f"{step}-typed"], info[step])
        cut = info[step]["cut"]
        store[f"{code}:{step}"] = {
            "spoken": text,
            "cut_at": None if cut is None else round(cut, 1),
        }
        if cut is not None or not row["reply"].strip() or row["reply"].startswith("["):
            print(f"LINE {code} {step}: heard '{text[:140]}' (cut at {cut})", flush=True)


def hold_removals(index: int, steps: dict) -> list[tuple[float, float]]:
    """Return the stretches of the holds on places and looks that are dropped to save time."""
    out: list[tuple[float, float]] = []
    if index == 1:
        first, last = steps["row4-starts"], steps["row4-done"]
        pitch = (last - first) / 7
        for k in range(7):
            out.append((first + k * pitch + PLACE_KEEP, first + (k + 1) * pitch - 0.1))
    if index == 2 and "row8-starts" in steps:
        out.append((steps["row8-starts"] + 3.0, steps["row8-starts"] + 5.0))
    if index == 3:
        for name, kept, held in (
            ("row12-google-news", 2.2, 3.0),
            ("row12-claude-usage", 2.2, 3.0),
            ("row6-list-starts", 3.0, 4.0),
        ):
            if name in steps:
                out.append((steps[name] + kept, steps[name] + held))
    return out


def build_third(index: int, marks: dict, work: Path, store: dict) -> float:
    """Cut one third of the English part; return its length."""
    steps = marks["steps"]
    if index == 1:
        start = steps["reload-title-starts"] + TITLE_LEAD
        opening = steps["home-look-starts"] - start
    else:
        start, opening = steps["take-starts"], None
    options = {"language": "en", "wait": WAIT_KEPT, "removals": hold_removals(index, steps)}
    timeline, info = plan(marks, (start, steps["third-done"]), KEEP_ENGLISH, options)
    note_lines(f"english{index}", marks, info, "en", store)
    cut_part(marks, timeline, video_tail(opening), work / f"part_en{index}.mp4", work)
    return timeline.length


def language_cues(marks: dict, timeline: Timeline, extra: list[dict], info: dict) -> list:
    """Make the subtitle cues of a language part, counted from the cut part's start."""
    steps = marks["steps"]
    cues = []
    for n, words in enumerate(extra, 1):
        typed = steps[f"line{n}-typed"]
        end = info[f"line{n}"]["cut"] or info[f"line{n}"]["end"]
        onset = info[f"line{n}"]["onset"]
        a, b, c = (timeline.where(x) for x in (typed + 0.3, onset, end))
        cues.append((a, b, "You: " + words["subtitle"]))
        if words.get("spoken_subtitle"):
            cues.append((b, c, "Khadijah: " + words["spoken_subtitle"]))
    return cues


def build_language(
    code: str, marks: dict, words: list, paths: tuple[Path, Path], store: dict
) -> float:
    """Cut a language part with its English subtitles burned in; return its length."""
    work, out = paths
    steps = marks["steps"]
    window = (steps["part-starts"] - 0.6, steps["part-done"])
    options = {"language": code, "wait": LANGUAGE_WAIT, "removals": []}
    timeline, info = plan(marks, window, KEEP_LANGUAGE, options)
    note_lines(code, marks, info, code, store)
    cues = language_cues(marks, timeline, words, info)
    srt = work / f"{code}.srt"
    write_srt(srt, cues)
    write_srt(out / f"{code}.srt", cues)
    tail = (
        f"fps=30,format=yuv420p,subtitles={srt.name}:original_size={MASTER_SIZE}:"
        f"force_style='{SUBTITLE_STYLE}'"
    )
    cut_part(marks, timeline, tail, work / f"part_{code}.mp4", work)
    return timeline.length


def build_card(work: Path) -> None:
    """Make the closing card: exactly three lines, inside the frame (text read from files)."""
    sizes, rows = (150, 62, 48), (0.34, 0.55, 0.66)
    colours = ("white", "0xcfe3f0", "0x9fb8c8")
    draws = []
    for i, line in enumerate(CLOSING_LINES):
        name = f"card{i + 1}.txt"
        (work / name).write_text(line, encoding="utf-8")
        draws.append(
            f"drawtext=fontfile='{FONT}':textfile={name}:fontsize={sizes[i]}:"
            f"fontcolor={colours[i]}:x=(w-text_w)/2:y=h*{rows[i]}"
        )
    run(
        [
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x0b1620:s={MASTER_SIZE}:d={CARD_SECONDS}:r=30",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:cl=stereo",
            "-t",
            str(CARD_SECONDS),
            "-vf",
            ",".join(draws),
            *ENCODE,
            str(work / "part_close.mp4"),
        ],  # fmt: skip
        "closing card",
        work,
    )


def concat(work: Path, names: list[str], target: Path, label: str) -> None:
    """Join parts that share one encoding without re-encoding them."""
    listing = work / f"list_{target.stem}.txt"
    listing.write_text("".join(f"file '{n}'\n" for n in names), encoding="utf-8")
    run(["-f", "concat", "-safe", "0", "-i", listing.name, "-c", "copy", str(target)], label, work)


def write_lines(path: Path, english: list, language: dict, words: dict, store: dict) -> None:
    """Write the typed-lines file for the checks tool (``spoken`` is what can be heard)."""
    result: dict[str, list] = {"en": []}
    for number, marks in enumerate(english, 1):
        for row in spoken_lines(marks):
            kept = store.get(f"english{number}:{row['step']}", {}).get("spoken")
            entry = {"typed": row["typed"]}
            if kept or row["reply"]:
                entry["spoken"] = kept or row["reply"]
            result["en"].append(entry)
    for code, marks in language.items():
        merged = []
        for row, extra in zip(spoken_lines(marks), words[code]):
            entry = {"typed": row["typed"], "subtitle": extra["subtitle"]}
            kept = store.get(f"{code}:{row['step']}", {}).get("spoken")
            if kept or row["reply"]:
                entry["spoken"] = kept or row["reply"]
            if extra.get("spoken_subtitle"):
                entry["spoken_subtitle"] = extra["spoken_subtitle"]
            merged.append(entry)
        result[code] = merged
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    """Return the command line parser."""
    parser = argparse.ArgumentParser(description="Build the City demo video from the takes.")
    parser.add_argument("--english", required=True, nargs=3, help="marks files of the thirds")
    parser.add_argument("--es", required=True, help="marks file of the Spanish take")
    parser.add_argument("--pt", required=True, help="marks file of the Portuguese take")
    parser.add_argument("--subtitles", required=True, help="subtitles.json: English wording")
    parser.add_argument("--out", required=True, help="the folder for the finished files")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Build every finished file; return 0 when all were made."""
    args = build_parser().parse_args(argv)
    out = Path(args.out)
    work = out / "build"
    work.mkdir(parents=True, exist_ok=True)
    english = [read_marks(name) for name in args.english]
    language = {"es": read_marks(args.es), "pt": read_marks(args.pt)}
    words = json.loads(Path(args.subtitles).read_text(encoding="utf-8-sig"))
    (work / "caption.txt").write_text(CAPTION_TEXT, encoding="utf-8")
    for number, line in enumerate(TITLE_LINES, 1):
        (work / f"title{number}.txt").write_text(line, encoding="utf-8")

    store: dict = {}
    english_length = sum(build_third(i, m, work, store) for i, m in enumerate(english, 1))
    lengths = {
        code: build_language(code, marks, words[code], (work, out), store)
        for code, marks in language.items()
    }
    build_card(work)
    (out / "cuts.json").write_text(
        json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    master = out / "Khadijah-City-demo-2560x1440.mp4"
    names = [f"part_en{i}.mp4" for i in (1, 2, 3)]
    concat(work, [*names, "part_es.mp4", "part_pt.mp4", "part_close.mp4"], master, "master")
    copy = out / "Khadijah-City-demo-1080p.mp4"
    run(
        [
            "-i",
            str(master),
            "-vf",
            f"scale={COPY_SIZE}",
            "-c:v",
            "h264_nvenc",
            "-preset",
            "p5",
            "-rc",
            "vbr",
            "-cq",
            "21",
            "-b:v",
            "12M",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "copy",
            str(copy),
        ],  # fmt: skip
        "1080p copy",
        work,
    )
    steps = english[0]["steps"]
    opening = steps["home-look-starts"] - (steps["reload-title-starts"] + TITLE_LEAD)
    thumb = out / "Khadijah-City-demo-thumbnail.png"
    still = ["-ss", f"{opening + 1.5:.2f}", "-i", str(work / "part_en1.mp4"), "-frames:v", "1"]
    run([*still, str(thumb)], "thumbnail", work)
    write_lines(out / "lines.json", english, language, words, store)
    total = english_length + sum(lengths.values()) + CARD_SECONDS
    print(
        f"ALL DONE: English {english_length:.1f} s, Spanish {lengths['es']:.1f} s, "
        f"Portuguese {lengths['pt']:.1f} s, card {CARD_SECONDS} s, total {total:.1f} s",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
