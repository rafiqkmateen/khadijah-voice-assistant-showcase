"""Network Doctor verdict: Good, Watch or Bad, and one plain sentence for each line the card shows.

The tool gives no verdict of its own, so the card works it out from the tool's readings (CL-098, R-NDR-12).
The limits follow the tool's own: it calls a reply over 150 ms slow, blames a cause from 2 percent loss, and drafts
a complaint when the speed is under half the plan. Speed is judged only when the tool reports the plan speed, and
never when it was not measured. Sentences use plain words: no jargon, no units."""

REPLY_WATCH_MS, REPLY_BAD_MS = 100, 150
LOSS_WATCH_PCT, LOSS_BAD_PCT = 1, 2
DROPS_BAD = 10  # drops in the past week; any drop at all is a watch
PLAN_WATCH, PLAN_BAD = 0.7, 0.5  # share of the plan speed

SIGN_IN_CAUSE = "sign-in page"  # the network wants a sign-in in a web browser: always Watch (R-NDR-33)

LINE_KEYS = ("speed_down", "speed_up", "reply_time", "packets_lost", "drops", "unknown_devices")


def _line(level, sentence):
    """Give one judged line: its level (good, watch, bad or none) and its one plain sentence."""
    return {"level": level, "sentence": sentence}


def _number(value):
    """Give the value when it is a real number, else None."""
    ok = isinstance(value, (int, float)) and not isinstance(value, bool)
    return value if ok else None


def whole_count(value):
    """Give a count of things as a whole number of at least 0; anything that is not one reads as 0.

    The Drops row and the Week verdict both use this, so they can never disagree about the count."""
    ok = isinstance(value, int) and not isinstance(value, bool) and value >= 0
    return value if ok else 0


def _speed_line(mbps, plan, measured, direction):
    """Judge one speed against the plan speed; never when it was not measured. Direction: in or out."""
    if not measured or _number(mbps) is None:
        return _line("none", "Not measured this time, so there is nothing to judge.")
    if not plan or plan <= 0:
        return _line("none", f"This is how fast data comes {direction} on this line.")
    share = mbps / plan
    if share >= PLAN_WATCH:
        return _line("good", f"This is close to the speed you pay for, going {direction}.")
    if share >= PLAN_BAD:
        return _line("watch", f"This is below the speed you pay for, going {direction}.")
    return _line("bad", f"This is less than half the speed you pay for, going {direction}.")


def _reply_line(online, ms):
    """Judge how fast the internet answers."""
    if not online:
        return _line("bad", "The internet did not answer.")
    if ms is None:
        return _line("none", "Not read this time.")
    if ms > REPLY_BAD_MS:
        return _line("bad", "The internet is slow to answer, so calls and pages may lag.")
    if ms > REPLY_WATCH_MS:
        return _line("watch", "The internet is a little slow to answer.")
    return _line("good", "The internet answers quickly.")


def _loss_line(loss):
    """Judge how much data is lost on the way."""
    if loss is None:
        return _line("none", "Not read this time.")
    if loss >= LOSS_BAD_PCT:
        return _line("bad", "Too much data is getting lost, which can freeze calls and video.")
    if loss >= LOSS_WATCH_PCT:
        return _line("watch", "A little data is getting lost.")
    return _line("good", "Almost no data is getting lost.")


def _drops_line(count):
    """Judge how often the connection dropped in the past week."""
    if count >= DROPS_BAD:
        return _line("bad", "The connection dropped many times this week.")
    if count > 0:
        return _line("watch", "The connection dropped a few times this week.")
    return _line("good", "The connection did not drop this week.")


DEVICES_OLD = "Update Network Doctor to see new devices here."
DEVICES_OFF = "Warnings about new devices are off in Network Doctor."


def _devices_line(count, watch="on"):
    """Judge the devices on the network that nobody marked as known.

    With an older Network Doctor (no count) or its warnings off, say so plainly and judge nothing,
    never "every device is one you know" (audit 1)."""
    if watch == "old":
        return _line("none", DEVICES_OLD)
    if watch == "off":
        return _line("none", DEVICES_OFF)
    if count:
        are = "devices are" if count > 1 else "device is"
        return _line("watch", f"{count} {are} on your network that you have not marked as known.")
    return _line("good", "Every device on your network is one you know.")


NOW_PROBLEMS = (
    ("packets_lost", "Too much data is getting lost."),
    ("reply_time", "The internet is slow to answer."),
    ("speed_down", "The speed is less than half of what you pay for."),
    ("speed_up", "The speed going out is less than half of what you pay for."),
)


def _problem_now(online, lines):
    """Name a problem in this check's own readings, or give an empty text when there is none."""
    if not online:
        return "The internet is not answering."
    return next((words for key, words in NOW_PROBLEMS if lines[key]["level"] == "bad"), "")


def _finding_words(cause, finding):
    """Give the tool's own words for a problem it found now, or an empty text when it found none."""
    summary = finding.get("summary")
    if cause == "none" or not isinstance(summary, str):
        return ""
    return summary.strip()


def _bad_cause(problem_now, found_now, drop_count):
    """Name what made the verdict Bad in a short line (CL-300).

    A problem found right now comes first: in the readings, then in the tool's finding. The week's
    drops are named only when nothing is wrong now, so the headline never reads as a bare problem
    over a healthy check."""
    if problem_now or found_now:
        return problem_now or found_now
    if drop_count:
        return f"Dropped {drop_count} {'time' if drop_count == 1 else 'times'} this week."
    return "Your connection has a problem."


def _now_line(problem_now, found_now):
    """Head what this check found "Right now:", so it is never read as the week's (CL-300).

    Healthy only when the tool found nothing and none of the check's own readings is bad."""
    if found_now:
        return f"Right now: {found_now}"
    if problem_now:
        return f"Right now: {problem_now}"
    return "Right now: healthy."


SIGN_IN_WORDS = "This Wi-Fi needs you to sign in before the internet works."
KEEP_AN_EYE = "Your connection works, but keep an eye on it."
ALL_GOOD = "Your connection is good."
TODAY_KEYS = ("speed_down", "speed_up", "reply_time", "packets_lost")


def _today(cause, problem_now, lines):
    """Judge this check alone, for the Today tab (CL-301): its verdict and its sentence.

    A sign-in page comes first, even when the internet is not answering (R-NDR-33). Then a bad
    reading names itself, a watch line or a problem the tool found is Watch, else Good.
    """
    if cause == SIGN_IN_CAUSE:
        return "Watch", SIGN_IN_WORDS
    if problem_now:
        return "Bad", problem_now
    if cause != "none" or any(lines[key]["level"] == "watch" for key in TODAY_KEYS):
        return "Watch", KEEP_AN_EYE
    return "Good", ALL_GOOD


def _week(drop_count, unknown_count, lines, watch="on"):
    """Judge the week alone, for the Week tab (CL-301): from the drops and the unknown devices."""
    levels = (lines["drops"]["level"], lines["unknown_devices"]["level"])
    verdict = "Bad" if levels[0] == "bad" else "Watch" if "watch" in levels else "Good"
    found = []
    if drop_count:
        found.append(f"Dropped {drop_count} {'time' if drop_count == 1 else 'times'} this week.")
    if unknown_count:
        devices = "device" if unknown_count == 1 else "devices"
        found.append(f"{unknown_count} {devices} on your network you have not marked as known.")
    if watch != "on":  # no claim about the devices: the line says why
        found.append(lines["unknown_devices"]["sentence"])
        return verdict, " ".join(found) if drop_count else "No drops this week. " + found[0]
    return verdict, " ".join(found) or "No drops and no unknown devices this week."


def judge(data, speed_measured, unknown_count, watch="on"):
    """Give the verdict (Good, Watch or Bad), its sentence, and one plain sentence per line.

    The lines are the ones the card shows. The combined verdict, its sentence and the
    "Right now:" line stay in the answer unchanged; the card draws the Today and Week verdicts
    instead (CL-301).
    """
    reading = data.get("reading") or {}
    finding = data.get("finding") or {}
    cause = finding.get("cause") or "none"
    online = bool(reading.get("online"))
    plan = _number(reading.get("plan_mbps"))
    drop_count = whole_count((data.get("drops") or {}).get("count"))
    lines = {
        "speed_down": _speed_line(reading.get("down_mbps"), plan, speed_measured, "in"),
        "speed_up": _speed_line(reading.get("up_mbps"), plan, speed_measured, "out"),
        "reply_time": _reply_line(online, _number(reading.get("internet_ms"))),
        "packets_lost": _loss_line(_number(reading.get("internet_loss_pct"))),
        "drops": _drops_line(drop_count),
        "unknown_devices": _devices_line(unknown_count, watch),
    }
    levels = {line["level"] for line in lines.values()}
    problem_now, found_now = _problem_now(online, lines), _finding_words(cause, finding)
    if cause == SIGN_IN_CAUSE:
        # Behind a sign-in page the internet often does not answer, but the line itself is fine (R-NDR-33).
        verdict, sentence = "Watch", SIGN_IN_WORDS
    elif "bad" in levels or not online:
        verdict, sentence = "Bad", _bad_cause(problem_now, found_now, drop_count)
    elif "watch" in levels or cause != "none":
        verdict, sentence = "Watch", KEEP_AN_EYE
    else:
        verdict, sentence = "Good", ALL_GOOD
    verdict_today, sentence_today = _today(cause, problem_now, lines)
    verdict_week, sentence_week = _week(drop_count, unknown_count, lines, watch)
    return {
        "verdict": verdict,
        "verdict_sentence": sentence,
        "lines": lines,
        "now_line": _now_line(problem_now, found_now),
        # The tool's first step is shown only with its own finding, so it is never empty or "Nothing to fix"
        # over a problem in the readings.
        "check_first_shown": bool(found_now and str(finding.get("check_first") or "").strip()),
        "verdict_today": verdict_today,
        "sentence_today": sentence_today,
        "verdict_week": verdict_week,
        "sentence_week": sentence_week,
        "finding_today": found_now,
    }
