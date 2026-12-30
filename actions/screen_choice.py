"""Which screen she may look at. She always asks first (his screens can hold private things); this module
builds the question and reads his answer. Python only, no model call, and only his own spoken or typed words are read.
The screens come from actions.screen_capture.screens(): the built-in panel, if Windows reports one, is "the laptop screen",
any other monitor is called what Windows calls it. An answer counts only when every word of it is understood: anything else is not an answer, and a screen
is looked at only on a clear answer that names exactly one screen, or all of them."""

import re
import unicodedata

import settings

ASK_SECONDS = 120  # an unanswered question lapses after this long, so a stray word later never counts as the answer

_NEGATION = re.compile(
    r"\b(?:no|nope|nah|not|don'?t|dont|do not|can'?t|cant|cannot|won'?t|wont|shouldn'?t|never|neither|nothing|cancel|stop|skip|"
    r"without|except|excepto|menos|sin|nada|nadie|ningun|ninguna|ninguno|nunca|jamas|tampoco|ni|forget|nevermind|never mind|instead|rather|but|apart|leave|"
    r"other than|besides)\b"
)
_YES_PHRASES = re.compile(r"\b(?:go ahead|do it|go for it|please do|sure thing|of course|you may|you can)\b")
_ALL = {"all", "everything", "every", "each", "todo", "todas", "todos"}
_BOTH = {"both", "ambos", "ambas"}
_YES = {"yes", "yeah", "yep", "yup", "sure", "okay", "ok", "alright", "fine", "si", "claro", "dale", "adelante", "absolutely",
        "definitely", "certainly"}  # fmt: skip
_LAPTOP = {"laptop", "notebook", "internal", "portatil", "builtin", "sixteen", "16", "small", "smaller"}
_EXTERNAL = {"big", "bigger", "large", "larger", "huge", "external", "other", "ultrawide", "wide", "tv", "grande", "externo", "desk", "49", "fortynine"}
_POSITIONS = {"left": 0, "leftmost": 0, "right": -1, "rightmost": -1, "middle": 1, "center": 1, "centre": 1}
_NOUNS = {"screen", "screens", "monitor", "monitors", "display", "displays", "number", "side", "pantalla", "monitor"}
_CARDINALS = {"1": 1, "one": 1, "2": 2, "two": 2, "3": 3, "three": 3, "4": 4, "four": 4, "5": 5, "five": 5, "6": 6, "six": 6}
_ORDINALS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6,
    "primero": 1, "primera": 1, "segundo": 2, "segunda": 2, "tercero": 3, "tercera": 3,
}  # fmt: skip
_LIST = {"and", "plus", "also", "y"}
_CHATTER = {
    "the", "a", "an", "my", "your", "please", "just", "only", "ones", "one", "look", "see", "view", "at", "on", "go", "ahead",
    "of", "i", "you", "can", "may", "to", "it", "them", "thanks", "thank", "then", "now", "for", "me", "la", "el", "los", "las",
    "solo", "de",
}  # fmt: skip
_BUILT_IN = re.compile(r"\bbuilt ?in\b")


def _words(text: str) -> str:
    plain = unicodedata.normalize("NFD", text.lower().replace("’", "'").replace("‘", "'"))
    plain = "".join(c for c in plain if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9' ]+", " ", plain).split())


# The words the person gave at setup for each screen (config.json "screen_words": {"laptop": [...],
# "external": [...]}) are understood too, beside the standard ones above, which keep their meaning.
# Each is read the way an answer is read. A word that already means something here (a yes, a no, a
# number, a side, a screen word, filler or a standard word for either screen), or that was given
# for both screens, is left out.
_TAKEN = (_NOUNS | _CHATTER | _YES | _ALL | _BOTH | _LIST | set(_POSITIONS) | set(_CARDINALS)
          | set(_ORDINALS) | _LAPTOP | _EXTERNAL)


def _own_screen_words(kind):
    """The person's own words for one screen ("laptop" or "external"), as answer words."""
    cfg = getattr(settings, "config", None)
    saved = cfg.get("screen_words") if isinstance(cfg, dict) else None
    given = saved.get(kind) if isinstance(saved, dict) else None
    found = set()
    for entry in given if isinstance(given, list) else ():
        if not isinstance(entry, str):
            continue
        plain = re.sub(r"\bforty ?nine\b", "fortynine", _BUILT_IN.sub("builtin", _words(entry)))
        found |= {t for t in plain.split() if t not in _TAKEN and not _NEGATION.search(t)}
    return found


def _add_own_screen_words():
    """Add the person's words to the two screens' words. Run at each answer, since settings.config
    is filled only when the app starts (settings.load()), after this module may be imported."""
    laptop, external = _own_screen_words("laptop"), _own_screen_words("external")
    _LAPTOP.update(laptop - external)
    _EXTERNAL.update(external - laptop)


# Each screen's name from Setup (config.json "screens": [{"label", "width_px", "height_px", ...}])
# names it too, in the question and in the answer (R-INS-10). A saved screen holds its name and
# size, not which monitor it is, so a screen gets the saved name of its own pixel size only when no
# other screen here has that size and only one saved screen does; otherwise Windows' name stays.
# A name such as "Screen 1" is understood by its number ("screen 1", "screen one").
_NUMBERED = re.compile(r"^(?:screen|monitor|display) (\d+)$")


def _name_screens(screens):
    """Put each screen's Setup name in screen["setup"] ("" when none can be told); return them."""
    cfg = getattr(settings, "config", None)
    saved = cfg.get("screens") if isinstance(cfg, dict) else None
    by_size = {}
    for entry in saved if isinstance(saved, list) else ():
        if not isinstance(entry, dict):
            continue
        label, wide, high = entry.get("label"), entry.get("width_px"), entry.get("height_px")
        if isinstance(label, str) and label.strip() and type(wide) is int and type(high) is int:
            by_size.setdefault((wide, high), []).append(" ".join(label.split())[:40])
    sizes = {}
    for screen in screens:
        left, top, right, bottom = screen.get("rect") or (0, 0, 0, 0)
        sizes.setdefault((right - left, bottom - top), []).append(screen)
    for size, group in sizes.items():
        names = by_size.get(size, [])
        for screen in group:
            screen["setup"] = names[0] if len(group) == 1 and len(names) == 1 else ""
    return screens


def _setup_tokens(screen):
    """The words of a screen's Setup name that name it; the standard words keep their meaning."""
    return {t for t in _words(screen.get("setup") or "").split()
            if t not in _TAKEN and not t.isdigit() and len(t) > 1 and not _NEGATION.search(t)}


def _numbered_name(screen):
    """The number in a Setup name such as "Screen 1", else 0."""
    found = _NUMBERED.match(_words(screen.get("setup") or ""))
    return int(found.group(1)) if found else 0


def _spoken(screen):
    """How the question names a screen: its Setup name when it has one, else as before."""
    name = screen.get("setup") or ""
    if not name:
        return screen["spoken"]
    return name if _numbered_name(screen) else "the " + name


# A model reply that asks in words which screen it may look at, instead of writing the SCREEN tag. Only Python asks that
# question; chat.py turns such a reply into the tag, so the one safe question is always the one that gets asked.
_MODEL_ASKS = re.compile(
    r"\b(?:which|what)\s+(?:screen|monitor|display)s?\b"
    r"|\b(?:which|what)\s+one\b.{0,60}\b(?:laptop|big monitor|both|all of them|external)\b"
    r"|\bmay\s+i\s+(?:look|see|view|take\s+a\s+look)\s+at\s+(?:your|the)\s+(?:screen|monitor|display)",
    re.IGNORECASE | re.DOTALL,
)


def asks_which_screen(text: str) -> bool:
    """True when a reply asks which screen she may look at (or whether she may look at it) in words."""
    return bool(_MODEL_ASKS.search(text))


def _address() -> str:
    return f", {settings.USER_ADDRESS}"


def ask_line(screens: list, again: bool = False) -> str:
    """The question she speaks before any screen is captured. `screens` is actions.screen_capture.screens()."""
    tail = _address()
    if len(screens) <= 1:
        return f"May I look at your screen{tail}?"
    names = ", ".join(_spoken(s) for s in _name_screens(screens)) + (", or both" if len(screens) == 2 else ", or all of them")
    if again:
        return f"Which one{tail}: {names}?"
    return f"Which screen may I look at{tail}: {names}?"


def _label_tokens(screen: dict) -> set:
    skip = _NOUNS | _CHATTER | {"laptop"}
    return {t for t in _words(screen["label"]).split() if t not in skip and not t.isdigit() and len(t) > 1} | _setup_tokens(screen)


def parse_answer(text: str, screens: list):
    """His answer as "all", the key of the one screen named, "cancel", "unclear" (a yes, or words that name some of the
    screens but not exactly one or all of them, when there are several screens), or None when the words are not an answer at
    all. Any negation is a cancel. Every word of the answer must be understood: one that is not makes it no answer."""
    _add_own_screen_words()  # the package: the person's own words for each screen, from setup
    _name_screens(screens)  # the package: each screen's name from Setup (R-INS-10)
    words = _words(text)
    if _NEGATION.search(words):
        return "cancel"
    words = _YES_PHRASES.sub(" yes ", _BUILT_IN.sub("builtin", words))
    words = re.sub(r"\bforty ?nine\b", "fortynine", words)  # the 49-inch monitor, said as words
    tokens = words.split()
    many = len(screens) > 1
    name_tokens = set().union(*(_label_tokens(s) for s in screens)) if many else set()
    yes = alls = both = listed = laptop = external = False
    beside = True  # every left/right word is right beside a screen word ("the left one", "the screen on the right")
    cardinals, ordinals, positions, names = [], [], [], []
    for i, token in enumerate(tokens):
        before = tokens[i - 1] if i else ""
        after = tokens[i + 1] if i + 1 < len(tokens) else ""
        joined = lambda t: t in _NOUNS or t in name_tokens  # noqa: E731 - a screen word or a name word
        if token in name_tokens:
            names.append(token)
        elif token in _YES:
            yes = True
        elif token in _ALL:
            alls = True
        elif token in _BOTH:
            both = True
        elif token in _LIST:
            listed = True
        elif token in _LAPTOP:
            laptop = True
        elif token in _EXTERNAL:
            external = True
        elif token in _POSITIONS:
            positions.append(_POSITIONS[token])
            beside = beside and (after in _NOUNS or after in ("one", "ones") or (before == "the" and i >= 2 and tokens[i - 2] == "on"))
        elif token in _NOUNS:
            pass  # "screen", "monitor": filler unless a number or a name goes with it
        elif token in _ORDINALS and (joined(after) or after in ("one", "ones") or after in _LAPTOP):  # "the second one", "the second screen"
            ordinals.append(_ORDINALS[token])
        elif token in _CARDINALS and (token != "one" or before in _NOUNS) and (joined(before) or before in _LAPTOP or len(tokens) == 1):
            cardinals.append(_CARDINALS[token])  # "monitor two", "dell 2"; "one" counts only after a screen word
        elif token in ("one", "ones"):
            pass  # "the left one", "the big one": filler
        elif token not in _CHATTER:
            return None  # a word that is not part of any answer: this is some other message
    if not (yes or alls or both or laptop or external or positions or cardinals or ordinals or names):
        return None  # nothing but filler words
    if not many:  # one screen: a yes, or any word for the screen, approves it
        return "all" if not (positions or cardinals or ordinals or names) else None
    if alls or both:
        if (both and len(screens) != 2) or laptop or external or positions or cardinals or ordinals or names:
            return "unclear"
        return "all"
    if positions:
        side_by_side = len({s["rect"][0] for s in screens}) == len(screens)
        if not beside or listed or not side_by_side or len(positions) > 1 or names or laptop or external or cardinals or ordinals:
            return "unclear"  # "right" alone may just mean "correct"; left and right mean something only for side-by-side screens
        return screens[positions[0]]["key"] if positions[0] != 1 or len(screens) == 3 else "unclear"
    if len(ordinals) + len(cardinals) > 1 or (ordinals and cardinals):
        return "unclear"
    groups = [[s for s in screens if t in _label_tokens(s)] for t in dict.fromkeys(names)] + ([[s for s in screens if s["internal"]]] if laptop else [])
    if external and groups and not listed:
        return "unclear"  # "the laptop, the big one": two different things named without "and"
    if listed:  # "the laptop and the dell": each name must fit one screen
        if any(len(g) != 1 for g in groups) or ordinals or cardinals:
            return "unclear"
        hits = [g[0] for g in groups]
    else:
        pool = groups[0] if groups else []
        for g in groups[1:]:
            pool = [s for s in pool if s in g]  # words that all name the same screens ("dell p2419h")
        if len(groups) > 1 and not pool:
            return "unclear"  # words that name different screens, with no "and"
        if (ordinals or cardinals) and groups:  # "the second dell", "dell two": narrow what the words name
            if ordinals:
                pool = pool[ordinals[0] - 1 : ordinals[0]]
            else:
                pool = [s for s in pool if s["numbered"] and s["number"] == cardinals[0]]
            hits = pool
        elif ordinals:  # "the second one": the place in the question
            hits = screens[ordinals[0] - 1 : ordinals[0]]
        elif cardinals:  # "monitor 2": a screen the question calls "Monitor 2"
            hits = ([s for s in screens if _numbered_name(s) == cardinals[0]]  # a Setup name such as "Screen 1" first
                    or [s for s in screens if s["label"] == f"Monitor {cardinals[0]}" and not s.get("setup")])
        else:
            if len(pool) > 1:  # a name that fits more than one screen is no answer yet
                return "unclear"
            hits = pool
    if external and not names:
        others = [s for s in screens if not s["internal"]]
        if len(others) != 1:
            return "unclear"
        hits = [s for s in hits if s is not others[0]] + [others[0]]
    hits = [s for n, s in enumerate(hits) if s not in hits[:n]]
    if listed and len(hits) != len(screens):
        return "unclear"  # a list of some of the screens: only one, or all of them, can be looked at
    if len(hits) == len(screens):
        return "all" if listed else "unclear"
    if len(hits) == 1:
        return hits[0]["key"]
    return "unclear"
