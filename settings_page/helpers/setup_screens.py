"""Screens: the checks of a saved or given screen, and the typed screen questions.

The finder that reads the screens from Windows (screen_detect) is never imported here: the
caller passes it in, so the one first_run holds is the one used.
"""

import re

from setup_basics import BadAnswer, check_number

SCREEN_INCHES = (5.0, 120.0)
SCREEN_PX = (320, 16000)
SCREEN_SCALE = (0.5, 4.0)


def screen_entry(entry):
    """One screen block in the shape features.py reads: label, inches, width_px, ... scale."""
    if not isinstance(entry, dict):
        raise BadAnswer("Each screen must be a block of label, inches, width, height, scale.")
    label = str(entry.get("label") or "").strip()[:40]
    if not label:
        raise BadAnswer("Each screen needs a name.")
    return {"label": label,
            "inches": check_number(entry.get("inches"), *SCREEN_INCHES),
            "width_px": check_number(entry.get("width_px"), *SCREEN_PX, whole=True),
            "height_px": check_number(entry.get("height_px"), *SCREEN_PX, whole=True),
            "scale": check_number(entry.get("scale"), *SCREEN_SCALE)}


def check_screens(raw):
    """Return a list of screen blocks checked, or raise BadAnswer."""
    if not isinstance(raw, list):
        raise BadAnswer("Screens must be a list of screen blocks, never a bare number.")
    return [screen_entry(entry) for entry in raw]


SCREEN_PARTS = [
    ("label", "name (for example Laptop)", None),
    ("inches", "size in inches, corner to corner", SCREEN_INCHES),
    ("width_px", "width in pixels (for example 1920)", SCREEN_PX),
    ("height_px", "height in pixels (for example 1080)", SCREEN_PX),
    ("scale", "Windows scale (1 for 100%, 1.25 for 125%)", SCREEN_SCALE),
]


def screen_key(name):
    """Return a screen name for comparing: letter case and extra spaces left out."""
    return " ".join(str(name or "").casefold().split())


def match_saved_screen(entry, unused):
    """Return the saved screen with the found one's pixel size, or {}.

    Among several, the one with the same inches is preferred, then the same scale; the first
    saved wins a tie. Never by position.
    """
    same_px = [e for e in unused if e.get("width_px") == entry.get("width_px")
               and e.get("height_px") == entry.get("height_px")]
    if not same_px:
        return {}
    return max(same_px, key=lambda e: (entry.get("inches") is not None
                                       and e.get("inches") == entry.get("inches"),
                                       e.get("scale") == entry.get("scale")))


def _free_screen_name(label, taken):
    """Return label when no taken name is the same, else the next free "Screen N"."""
    if screen_key(label) not in taken:
        return label
    match = re.fullmatch(r"Screen (\d+)", str(label))
    number = int(match.group(1)) if match else 1
    while screen_key(f"Screen {number}") in taken:
        number += 1
    return f"Screen {number}"


def name_found_screens(found, default, input_fn, print_fn, finder=None):
    """Show the screens Windows reported; ask only each one's name (and a size Windows lacks).

    Saved screens not plugged in now are kept after the found ones and named in one line. The
    saved screen matched by pixel size is taken over by the found one whatever name is typed,
    unless the typed name is a different saved screen's (a wrong match: the matched one is
    kept, the named one replaced). Any other saved screen is replaced only when its name ends
    up on a found screen.
    """
    if finder is not None:  # the finder that read them says what it found
        print_fn(f"Found {len(found)} screen(s): {finder.describe(found)}.")
    print_fn("Windows gave the sizes, so only a name is needed for each screen.")
    saved = [e for e in (default or []) if isinstance(e, dict)]
    unused = list(saved)
    saved_names = {screen_key(e.get("label")) for e in saved}
    screens = []
    taken_over = []  # matched saved screens the found ones replace
    for n, entry in enumerate(found, 1):
        entry = dict(entry)
        # the saved screen with the same pixel size, each used once (never by its position)
        same = match_saved_screen(entry, unused)
        if same:
            unused.remove(same)
        else:  # a new screen never takes a saved screen's name by default
            taken = saved_names | {screen_key(s["label"]) for s in screens}
            entry["label"] = _free_screen_name(entry.get("label") or f"Screen {n}", taken)
        entry["label"] = _ask_screen_name(n, same.get("label") or entry["label"], screens,
                                          saved_names, input_fn, print_fn)
        new_key = screen_key(entry["label"])
        if entry.get("inches") is None:
            entry.pop("inches", None)
            # the size of the saved screen this one ends up being: the named one, else the match
            named = next((e for e in saved if screen_key(e.get("label")) == new_key), same)
            size = _saved_inches(named.get("inches"))
            hint = f" [{size:g}]" if size else ""
            while True:
                typed = input_fn(f"Screen {n} size in inches, corner to corner "
                                 f"(about 15 for a laptop){hint} (or skip): ").strip()
                if typed == "" and size:
                    entry["inches"] = size
                    break
                if typed.lower() in ("", "skip"):
                    break  # no size is saved; the pages still fit by pixels
                try:
                    entry["inches"] = check_number(typed.replace(",", "."), *SCREEN_INCHES)
                    break
                except BadAnswer as problem:
                    print_fn(str(problem))
        if same and (new_key == screen_key(same.get("label")) or new_key not in saved_names):
            taken_over.append(same)
        screens.append(entry)
    named = {screen_key(s["label"]) for s in screens}
    kept = [e for e in saved if screen_key(e.get("label")) not in named
            and not any(e is t for t in taken_over)]
    if kept:
        print_fn("Kept your other saved screens, for when they are plugged in: "
                 + ", ".join(str(e.get("label") or "?") for e in kept) + ".")
    return screens + kept


def _ask_screen_name(n, offered, screens, saved_names, input_fn, print_fn):
    """Ask screen n's name; never one an earlier found screen already has.

    The name kept on Enter or "skip" is itself free (a "Screen N" when the offered one is
    taken), so those answers always end the question; a taken name typed is asked again.
    """
    on_found = {screen_key(s["label"]) for s in screens}
    keep = str(offered)[:40]
    if screen_key(keep) in on_found:
        keep = _free_screen_name(keep, on_found | saved_names)
    while True:
        typed = input_fn(f"Name for screen {n} (Enter keeps '{keep}'): ").strip()
        label = (keep if typed.lower() == "skip" else typed or keep)[:40]
        if screen_key(label) not in on_found:
            return label
        print_fn(f"'{label}' is already the name of another screen found now; "
                 "please type another name.")


def _saved_inches(value):
    """Return a saved screen size in inches when it is a fitting number, else None."""
    try:
        return check_number(value, *SCREEN_INCHES)
    except BadAnswer:
        return None


def ask_screens(q, default, input_fn, print_fn, finder=None):
    """Read the screens from Windows and ask their names; else ask each one's details."""
    found = finder.detect_screens() if finder else []
    if found:
        return name_found_screens(found, default, input_fn, print_fn, finder)
    hint = " [keep the screens set before]" if default else ""
    while True:
        raw = input_fn(f"{q['prompt']}{hint} (or skip): ").strip()
        if raw == "" and default:
            return default
        if raw.lower() in ("", "skip"):
            return None
        try:
            count = check_number(raw, 1, 8, whole=True)
            break
        except BadAnswer as problem:
            print_fn(str(problem))
    screens = []
    for n in range(1, count + 1):
        entry = {}
        for key, words, limits in SCREEN_PARTS:
            typed = _ask_screen_part(f"Screen {n} {words} (or skip): ", key, limits, input_fn,
                                     print_fn)
            if typed is None and key != "inches":
                print_fn(f"Screen {n} left out.")
                entry = None  # "skip" at any part but the size leaves this screen out
                break
            if typed is not None:
                entry[key] = typed  # a skipped size is left unsaved
        if entry is not None:
            screens.append(entry)
    if not screens:  # every screen left out: the screens saved before stay
        return default or None
    return screens


def _ask_screen_part(prompt, key, limits, input_fn, print_fn):
    """Ask one part of a typed screen until it fits; None when "skip" is typed."""
    while True:
        typed = input_fn(prompt).strip()
        if typed.lower() == "skip":
            return None
        try:
            if limits is None:
                if not typed:
                    raise BadAnswer("Each screen needs a name.")
                return typed[:40]
            return check_number(typed, *limits, whole=key.endswith("_px"))
        except BadAnswer as problem:
            print_fn(str(problem))
