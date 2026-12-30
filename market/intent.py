"""Spoken portfolio-check intent: triggers, timeframe parsing, pushback."""

import re


# The ONLY spoken market triggers, and every one of them must be paired with a timeframe (_timeframe_ok below).
# Three shapes are accepted: "portfolio"/"market" with "status"/"check" in any of the four combinations;
# "broker balances" / "brokerage balance"; and the verb-first and possessive forms a person actually says out loud
# ("check my portfolio", "how are my holdings doing"). Casual phrases such as "how am I doing today" name nothing and
# go to normal conversation. Clicking a graph node is a separate path (/graph/query/<node>) and is not affected.
# What stops an accidental 30 s script run is NOT the narrowness of this phrase: it is the timeframe requirement,
# spoken-only input and the 25-word cap in process_market_intent(). A trigger with no timeframe gets the pushback
# line and never a run, which is why widening the phrase is cheap and leaving it narrow only lost real requests.
MARKET_KEYWORD_RE = re.compile(
    r"(?:"
    r"\b(?:portfolio|market)\s+(?:status(?:es)?|checks?)\b"
    r"|\bbroker(?:age)?\s+balances?\b"
    r"|\b(?:check|recheck|review|show\s+me|pull\s+up)\s+(?:on\s+)?(?:my|the|our)\s+"
    r"(?:portfolios?|brokerage|holdings|positions)\b"
    r"|\bhow(?:'s|\s+is|\s+are)\s+(?:my|the|our)\s+"
    r"(?:portfolios?|brokerage|holdings|positions|investments)\b(?:\s+doing)?"
    r")"
)

_UNITS = (
    "zero one two three four five six seven eight nine ten eleven twelve "
    "thirteen fourteen fifteen sixteen seventeen eighteen nineteen"
).split()

_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()

TIMEFRAME_WORDS = set(
    _UNITS
    + _TENS
    + ["hundred"]
    + (
        "today tonight yesterday day days daily week weeks weekly month months monthly "
        "quarter quarters quarterly year years yearly annual ytd mtd wtd qtd to date so far "
        "this last past previous since ago of the a an and through until from "
        "monday tuesday wednesday thursday friday saturday sunday "
        "january february march april may june july august september october november december"
    ).split()
)

# Editable. A timeframe must contain at least one of these, so "9" or "so far" alone is refused.
TIMEFRAME_ANCHORS = set(
    (
        "today tonight yesterday day days daily week weeks weekly month months monthly "
        "quarter quarters quarterly year years yearly annual ytd mtd wtd qtd date "
        "monday tuesday wednesday thursday friday saturday sunday "
        "january february march april may june july august september october november december"
    ).split()
)


# The only timeframe shapes the portfolio script takes. claude_market_query.py imports this same pattern, so what
# is said aloud and what the script accepts cannot drift apart. The timeframe is typed into a question on claude.ai,
# so nothing outside these shapes may reach it.
SAFE_TIMEFRAME_RE = re.compile(
    r"^(?:today|yesterday|"
    r"(?:this|last|past)\s+(?:day|week|month|year|weekend)|"
    r"(?:past\s+)?\d+\s+(?:days?|weeks?|months?|years?)|"
    r"a\s+(?:day|week|month|year))$",
    re.IGNORECASE,
)


def _timeframe_ok(tf):
    if not re.fullmatch(r"[A-Za-z0-9 ]{1,40}", tf):
        return False
    toks = tf.split()
    return (
        len(toks) <= 8
        and all(t in TIMEFRAME_WORDS or t.isdigit() for t in toks)
        and any(t in TIMEFRAME_ANCHORS for t in toks)
    )


MARKET_TIMEFRAME_PUSHBACK = (
    "Please give me a timeframe longer than today, such as three days, a week or a month. "
    "For today, use the Portfolio Status node."
)

_SPAN_LONG_UNITS = {"week", "weeks", "month", "months", "year", "years"}
_SPAN_DAY_UNITS = {"day", "days"}
_NUMBER_WORDS = {w: i for i, w in enumerate(_UNITS)}
_NUMBER_WORDS.update({w: (i + 2) * 10 for i, w in enumerate(_TENS)})


def _timeframe_beyond_today(tokens):
    """True for a span longer than today: any week, month or year, or two or more days. Nothing else counts."""
    if any(t in _SPAN_LONG_UNITS for t in tokens):
        return True
    if any(t in _SPAN_DAY_UNITS for t in tokens):
        for t in tokens:
            n = int(t) if t.isdigit() else _NUMBER_WORDS.get(t)
            if n is not None and n >= 2:
                return True
    return False


def _normalize_timeframe(tokens):
    """The spoken run of time words in the form the script takes: number words become digits ("three days" is
    "3 days", "forty five days" is "45 days") and "last 30 days" is "past 30 days". None when the result is not
    a shape the script accepts, so it is pushed back here instead of failing in the script."""
    words = []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        n = int(t) if t.isdigit() else _NUMBER_WORDS.get(t)
        if n is None:
            words.append(t)
            i += 1
            continue
        nxt = _NUMBER_WORDS.get(tokens[i + 1]) if i + 1 < len(tokens) else None
        if n >= 20 and nxt is not None and 1 <= nxt <= 9:  # "forty" "five"
            n += nxt
            i += 1
        if n == 0:
            return None
        words.append(str(n))
        i += 1
    if len(words) == 3 and words[0] == "last" and words[1].isdigit():
        words[0] = "past"
    if len(words) == 1 and words[0] in ("week", "month", "year"):  # "a week": the leading "a" was dropped as filler
        words.insert(0, "a")
    text = " ".join(words)
    return text if SAFE_TIMEFRAME_RE.fullmatch(text) else None


def process_market_intent(user_input, is_user_spoken=False):
    if not is_user_spoken or not user_input or len(user_input.split()) > 25:
        return None
    normalized = " ".join(user_input.lower().replace("’", "'").split())
    normalized = re.sub(
        r"\b(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)-"
        r"(one|two|three|four|five|six|seven|eight|nine)\b",
        r"\1 \2",
        normalized,
    )
    if not MARKET_KEYWORD_RE.search(normalized):
        return None
    working = MARKET_KEYWORD_RE.sub(" ", normalized)
    refresh = False
    for pat in (r"\brefresh\b", r"\bcheck again\b", r"\bfresh\b"):
        if re.search(pat, working):
            refresh = True
            working = re.sub(pat, " ", working)
    # The timeframe is the longest run of time words that contains an anchor ("today", "9 days", "this week");
    # the rest of the sentence is ignored. Only spans longer than today are run; anything else gets the pushback line.
    best, run = [], []
    for tok in re.findall(r"[a-z0-9]+", working) + [""]:
        if tok and (tok in TIMEFRAME_WORDS or tok.isdigit()):
            run.append(tok)
            continue
        if any(t in TIMEFRAME_ANCHORS for t in run) and len(run) > len(best):
            best = run
        run = []
    while best and best[0] in {"of", "the", "a", "an", "and", "through", "until", "from"}:
        best = best[1:]
    spoken = " ".join(best)
    if not spoken or not _timeframe_ok(spoken) or not _timeframe_beyond_today(best):
        return {"action": "speak", "text": MARKET_TIMEFRAME_PUSHBACK}
    timeframe = _normalize_timeframe(best)
    if not timeframe:
        return {"action": "speak", "text": MARKET_TIMEFRAME_PUSHBACK}
    return {"action": "run_script", "timeframe": timeframe, "refresh": refresh}
