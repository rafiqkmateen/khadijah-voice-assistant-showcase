"""Action tags in model replies and their execution (allow-list: SEARCH, OPEN, SCREEN, PATCHCHECK, CALENDAR)."""

import asyncio
import re

from actions import screen_capture
from actions.search import between_untrusted_lines
from services import browser_tools, calendar_lookup
from settings import DEFAULT_MODEL_KEY, MODELS, OPEN_SHORTCUTS
from util.action_marks import without_action_marks, without_equals_runs
from util.runtime import rt

_background_updates = set()  # keeps a running update from being dropped before it ends


# Action parsing
ACTION_PATTERN = re.compile(r"\[ACTION:(\w+)\]\s*(.*?)$", re.DOTALL | re.MULTILINE)
ALLOWED_ACTIONS = {"SEARCH", "OPEN", "SCREEN", "PATCHCHECK", "CALENDAR"}  # anything else the model emits is dropped (review #3)


# A reply that announces or offers a lookup ("Searching for the latest reports now", "Let me check that", "I'd need a
# lookup for that"), or refuses one and sends the user elsewhere ("I'm not able to browse", "your best source is ...").
# When such a reply carries no SEARCH tag, nothing is ever searched and the reply just ends (Troubleshooting, "the assistant
# said it was searching and went quiet"); chat.py runs the search for the user's own words instead.
SEARCH_PROMISE_PATTERN = re.compile(
    r"\b(?:"
    r"(?:i(?:'ll|\s+will|'m\s+going\s+to|\s+am\s+going\s+to|\s+can|\s+could|\s+should"
    r"|'d\s+(?:have|need)\s+to|\s+would\s+(?:have|need)\s+to)|let\s+me|allow\s+me\s+to|shall\s+i)\s+(?:just\s+)?"
    r"(?:search|look|check|find|pull|dig|fetch)"
    r"|(?:searching|looking|checking|digging|fetching)\s+(?:for|up|into|now|further|the\s+latest)"
    r"|need(?:s)?\s+(?:a\s+)?(?:look\s*up|lookup|search)"
    r"|(?:not\s+able\s+to|unable\s+to|can(?:'t|not))\s+(?:browse|search|look\s+(?:it\s+|that\s+|this\s+|them\s+)?up)"
    r"|(?:best|better)\s+(?:source|bet)"
    r")",
    re.IGNORECASE,
)


# CL-125: the person's own words asking for the fixes to be installed ("install the security updates", "go ahead and
# update everything"). A PATCHCHECK tag is written by her model, so on its own it only ever runs the read-only check.
# An install verb counts only when what it acts on is the fixes: a fix word within three words after it, or a bare
# "them / it / everything" that ends the request ("install Spotify", "update my calendar" are not the fixes).
# Python, Node.js or packages count only when no other thing follows them ("my python homework", "the python
# extension" are not her parts): the next word, if any, must be one of _AFTER_HER_PART.
_AFTER_HER_PART_WORDS = (
    r"and|or|too|also|again|now|please|for|today|to|on|in|security|patch(?:es)?|fix(?:es)?|updates?"
    r"|upgrades?|vulnerabilit(?:y|ies)|packages?|versions?|node(?:\.?js)?|python"
)
# A version number ("python 3.12") counts only when what follows it is again one of those words ("update Python 3
# homework" is his homework, not her Python).
_AFTER_HER_PART = (
    r"(?:" + _AFTER_HER_PART_WORDS + r"|v?\d+(?:\.\d+)*(?!\d|\.\d)(?!\s+(?!(?:" + _AFTER_HER_PART_WORDS + r")\b)\w))"
)
INSTALL_REQUEST_PATTERN = re.compile(
    r"\b(?:install|apply|upgrade|update)\s+(?:\w+\s+){0,3}?"
    r"(?:(?:security|patch(?:es)?|fix(?:es)?|vulnerabilit(?:y|ies))\b"
    r"|(?:node(?:\.?js)?|python|packages?)\b(?!\s+(?!" + _AFTER_HER_PART + r")\w))"
    r"|\b(?:install|apply|upgrade|update)\s+(?:them|those|these|it|everything|all)"
    r"(?:\s+(?:please|now|for\s+me|today))*\s*[.!]*\s*$",
    re.IGNORECASE,
)
# A question, or saying not to, is not a request to install ("how did the install go", "don't install it"). "Can you
# install them" and "please install them" are requests. Speech-to-text may drop the "?", so it is not relied on.
NOT_AN_INSTALL_REQUEST_PATTERN = re.compile(
    r"\b(?:don'?t|do\s+not|never|not|no|without|whether|if)\b|\b(?:do|should|must)\s+i\b|\bneed\s+to\b"
    r"|^\W*(?:is|are|was|were|what|which|when|why|how|does|do|did|has|have|any)\b",
    re.IGNORECASE,
)


# R-SAF-21 and R-SAF-23: a security-patch check he asks for installs a found fix without asking. So his own words
# naming security patches ("check for security patches", "any patches?") count too, unless he says not to.
PATCH_CHECK_REQUEST_PATTERN = re.compile(
    r"\bsecurity\s+(?:patch(?:es)?|fix(?:es)?|updates?)\b|\bvulnerabilit(?:y|ies)\b|\bpatch\s+check"
    r"|\b(?:check|scan|look)(?:ing)?\s+for\s+(?:any\s+)?(?:new\s+)?security\s+patch(?:es)?\b",
    re.IGNORECASE,
)
SAYS_NOT_TO_PATTERN = re.compile(r"\b(?:don'?t|do\s+not|never|not|no|without)\b", re.IGNORECASE)
# About another device or the news, not this laptop ("security updates for my iPhone", "Patch Tuesday news").
ANOTHER_DEVICE_OR_NEWS_PATTERN = re.compile(
    r"\b(?:iphone|ipad|android|phone|windows|mac|news|article|latest|tuesday)\b", re.IGNORECASE
)
# A security phrase aimed at a thing ("security updates for Chrome", "vulnerabilities in my car") counts only when the
# thing is her, this machine or her parts ("security updates for you", "patches on this laptop", "fixes for Python").
# "For me" counts only when nothing else follows it ("the fixes for me to my essay" is about his essay). Patch or fix
# words that name something other than an install ("patch notes", "a patch of grass") never count.
ABOUT_SOMETHING_ELSE_PATTERN = re.compile(
    r"\b(?:patch(?:es)?|fix(?:es)?|updates?)\s+(?:notes?|of)\b"
    r"|\b(?:security\s+(?:patch(?:es)?|fix(?:es)?|updates?)|vulnerabilit(?:y|ies)|patch(?:es)?|fix(?:es)?|updates)"
    r"\s+(?:for|on|in|to)\s+(?!(?:me(?!\s+(?:to|on|in|for|with|at)\b)|you|yourself|her|khadijah"
    r"|this\s+(?:laptop|computer|pc|machine)"
    r"|my\s+(?:laptop|computer|pc|machine)|python|node(?:\.?js)?|(?:the\s+|my\s+|your\s+|her\s+)?packages|everything)\b)",
    re.IGNORECASE,
)


def asks_to_install(user_text: str) -> bool:
    """True when the person's own message asks for the found security fixes to be installed. Never her reply's words.

    His own request to install counts, and so does his own request for a security-patch check (R-SAF-23 installs what
    such a check finds). A question about an install, or saying not to, does not.
    """
    text = user_text or ""
    if ANOTHER_DEVICE_OR_NEWS_PATTERN.search(text) or ABOUT_SOMETHING_ELSE_PATTERN.search(text):
        return False
    if INSTALL_REQUEST_PATTERN.search(text) and not NOT_AN_INSTALL_REQUEST_PATTERN.search(text):
        return True
    if NOT_AN_INSTALL_REQUEST_PATTERN.search(text):  # "any security patches?", "is there a patch for me today"
        return False
    return bool(PATCH_CHECK_REQUEST_PATTERN.search(text)) and not SAYS_NOT_TO_PATTERN.search(text)


def promises_lookup(text: str) -> bool:
    """True when the spoken text announces that a search or lookup is under way."""
    return bool(SEARCH_PROMISE_PATTERN.search(text))


# A short question about the model's OWN last answer ("are you sure about that?", "where did you get that?", "is that from
# a reliable source?"). The whole message has to be such a question: "are you sure the game is on Sunday?" is a new
# question and still searches. A search on these words finds nothing useful (Troubleshooting, "Disowned summaries"), so
# chat.py answers them without one.
ASKS_ABOUT_LAST_ANSWER_PATTERN = re.compile(
    r"(?:(?:and|but|so|well|hmm|okay|ok|wait)\s+)*(?:"
    r"are\s+you\s+(?:really\s+|absolutely\s+|quite\s+|completely\s+|totally\s+)?(?:sure|certain|positive)"
    r"(?:\s+(?:about|of)\s+(?:that|this|it))?"
    r"|is\s+(?:that|this|it)\s+(?:really\s+|actually\s+)?(?:true|so|right|correct|accurate|reliable|credible|trustworthy)"
    r"|is\s+(?:that|this|it)\s+(?:from\s+)?(?:a\s+)?(?:reliable|credible|trustworthy|good|legit|legitimate)\s+sources?"
    r"|where\s+(?:did|do)\s+you\s+(?:get|find|read|hear|see)\s+(?:that|this|it|those|them)(?:\s+from)?"
    r"|what(?:'s|\s+is|\s+was)\s+(?:your|the)\s+sources?(?:\s+for\s+(?:that|this|it))?"
    r"|how\s+do\s+you\s+know(?:\s+(?:that|this|it))?"
    r"|who\s+(?:says|said|told\s+you)(?:\s+(?:that|so))?"
    r"|can\s+you\s+(?:back|verify|confirm|source)\s+(?:that|this|it)(?:\s+up)?"
    r"|really|seriously"
    r")(?:\s+please)?",
)


def asks_about_last_answer(text: str) -> bool:
    """True when the whole message is a short question about the previous answer, not a request for new facts."""
    words = " ".join(re.sub(r"[^a-z' ]+", " ", text.lower()).split())
    return bool(ASKS_ABOUT_LAST_ANSWER_PATTERN.fullmatch(words))


# The whole message asks what the assistant can do ("what can you do?", "what are your capabilities?"). The answer lists
# "search the internet" among its abilities, which reads like an announced lookup; chat.py must not search these words,
# which only finds pages that happen to contain the phrase (Troubleshooting, "a vague line, or a web search, when asked
# what it can do").
ASKS_WHAT_IT_CAN_DO_PATTERN = re.compile(
    r"(?:(?:hey|so|and|okay|ok|well|tell\s+me|then)\s+)*(?:"
    r"what\s+(?:else\s+)?can\s+you\s+(?:do|help(?:\s+me)?\s+with)(?:\s+for\s+me)?"
    r"|what\s+are\s+you\s+(?:able\s+to\s+do|capable\s+of(?:\s+doing)?|good\s+(?:at|for))"
    r"|what\s+(?:are|is)\s+your\s+(?:capabilities|abilities|skills|features|functions)"
    r"|what\s+do\s+you\s+do"
    r")(?:\s+(?:exactly|now|today|please))?",
)


def asks_what_it_can_do(text: str) -> bool:
    """True when the whole message asks what the assistant can do, never a request to search those words."""
    words = " ".join(re.sub(r"[^a-z' ]+", " ", text.lower()).split())
    return bool(ASKS_WHAT_IT_CAN_DO_PATTERN.fullmatch(words))


def extract_action(reply: str) -> tuple:
    """Split a reply into the words to speak and the action tag it ends with (None when it has no tag)."""
    found = ACTION_PATTERN.search(reply)
    if not found:
        return reply, None
    spoken = reply[: found.start()].strip()
    return spoken, {"type": found.group(1), "payload": found.group(2).strip()}


SEARCH_TEXT_CHARS = 2000  # how much of the page that a search read goes on to be summarized


def shortcut_url(payload: str):
    """The address an OPEN tag's shortcut name stands for, or None when the name is not on the list."""
    return OPEN_SHORTCUTS.get(payload.strip().strip('"').lower())


async def execute_action(action: dict, user_text: str = "") -> tuple:
    """Returns (ok, text). Callers branch on `ok` -- never on words inside `text` (review #16: a page that
    merely contained the word "failed" used to be reported as an error). `user_text` is the person's own message:
    CALENDAR works out the dates from it first."""
    kind = action["type"]
    payload = action["payload"]
    if kind not in ALLOWED_ACTIONS:
        print(f"  [Security] Dropped unknown action type {kind!r}", flush=True)
        return False, ""

    if kind == "SEARCH":
        page = await browser_tools.read_first_result(payload)
        if "error" in page:
            return False, f"Search failed: {page['error']}"
        content = page.get("content", "")[:SEARCH_TEXT_CHARS]
        found = f"Page: {page.get('title', '')}\nURL: {page.get('url', '')}\n\n{content}"
        # No hidden command in a web page may reach her, and no false end to the lines round it.
        found = without_action_marks(without_equals_runs(found))
        return True, between_untrusted_lines(found)

    if kind == "OPEN":
        name = payload.strip().strip('"').lower()
        url = shortcut_url(payload)
        if not url:
            return False, "Refused: not on the shortcut list"
        await browser_tools.open_url(url)
        return True, f"Opened: {name}"

    if kind == "CALENDAR":
        return await asyncio.to_thread(calendar_lookup.run, user_text, payload)  # reads Google Calendar over the network

    if kind == "SCREEN":
        if not screen_capture.valid_choice(payload):  # chat.py passes only screens that were approved; a model's own tag never gets here
            return False, "Refused: no screen was approved"
        if rt.ai is None:  # only the Claude client reads pictures
            return False, "Looking at the screen needs an Anthropic key."
        return True, await screen_capture.describe_screen(rt.ai, MODELS[DEFAULT_MODEL_KEY], which=payload)

    if kind == "PATCHCHECK":
        import settings
        from services.patch_check import format_summary, needs_attention, run_check, update_and_notify

        result = await asyncio.to_thread(run_check)
        text = format_summary(result)
        # CL-125: the tag is her model's own text, so it never starts an install by itself; only the person's own
        # words asking for one may (the weekly check installs on its own schedule, not from a reply).
        if needs_attention(result) and getattr(settings, "PATCH_AUTO_UPDATE", False) and asks_to_install(user_text):
            task = asyncio.create_task(update_and_notify(result))  # CL-051: the install runs on, and the page is told when it ends
            _background_updates.add(task)
            task.add_done_callback(_background_updates.discard)
            text += " I am installing the safe updates now, and I will tell you when it is done."
        return True, text

    return False, ""
