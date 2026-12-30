"""Python-only voice commands for switching models, routing, opening a node and "rotate satellites" (no model call)."""

import difflib
import os
import re
from types import SimpleNamespace
from datetime import datetime

import features
from appstate import page_nodes, page_sections, routing
import settings
from settings import SONNET_EFFORT
from llm import openai_style
from util import clock_style, personal
from util.setup_kind import is_template


# A command may start by addressing the assistant by name ("<name>, switch to Sonnet").
COMMAND_TAIL = r"(?:\s+for\s+me)?(?:\s+(?:please|now))?\s*[.!?]*\s*$"
# How a model switch may end (R-MOD-15): these words change nothing about the sentence before them. Kept apart
# from COMMAND_TAIL, which the open, restart, flush and task commands share. The microphone writes the commas.
MODEL_TAIL = r"(?:[\s,]+(?:for\s+me|please|right\s+now|now|instead))*\s*[.!?]*\s*$"
# How a model switch starts. "to" is optional ("switch Club") and a bare "to Club" counts too:
# speech recognition drops or swaps the verb 09-OCT-26.
_SWITCH = r"(?:(?:switch(?:\s+to)?|use|to)\s+)"
# It also writes "switched to" and "switch the" 25-NOV-26. These two take no mishear that is an
# ordinary word, so "switch the club" stays ordinary talk.
_SWITCH_SLIP = r"(?:(?:switched\s+to|switch\s+the)\s+)"
_SWITCH_ANY = r"(?:" + _SWITCH + r"|" + _SWITCH_SLIP + r")"


def _claude(key, words):
    """The ways to name one of the three Claude models offered, with how the switch may end (CL-388).

    "Opus", "the Opus model", "Claude Opus", and its version when it is the one offered; "for this
    one" may follow. Another version is not offered and is left to _OTHER_MODEL.
    """
    version = r"[\s.-]+".join(settings.MODELS[key].split("-")[2:])
    return (r"(?:the\s+)?(?:claude[\s-]+)?(?:" + words + r")(?:[\s-]+" + version + r")?"
            r"(?:\s+model)?(?:[\s,]+for\s+this\s+one)?" + MODEL_TAIL)


# A model that is not offered, or a longer name of one that is ("Opus 4", "GPT-4o"). After the
# name only words of a model's name or version may follow (R-MOD-15): with any other word it is
# ordinary talk, such as "use opus codec files for the radio", and goes on to the model.
_NAME_WORDS = (
    r"claude|opus|sonnet|haiku|fable|mythos|gpt|chatgpt|gemini|llama|mistral|grok|deepseek|muse"
    r"|flash|luna|ember|turbo|mini|nano|pro|max|large|small|medium"
    r"|o\d*|oh|oss|omni|fast|instant|thinking|heavy|model|version|point|dot"
    r"|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
)
_OTHER_MODEL = (
    r"(?:(?:claude|opus|fable|mythos|gpt|llama|mistral|grok)(?:\d+[a-z]?)?\b"
    r"|(?:sonnet|haiku)\s+\d+[a-z]?\b)"
    r"(?:[\s.-]+(?:v?\d+[a-z]?|" + _NAME_WORDS + r")\b)*"
)

# A model's REPLY that says no switch was made (R-MOD-19): her own "I cannot switch models" in its
# wordings, or that she did not catch a model switch. Only the first person counts, so talk about
# other things that switch is left alone. Only the endings below may follow "models" or a model's
# name; anything else ("the model number", "to haiku for this one") is other talk.
_NO_SWITCH_END = (
    r"(?=\s*(?:[,.;:!?]|$)|\s+(?:from\s+here|for\s+you|myself)\b"
    r"|(?<!model)\s+(?:right\s+now|at\s+the\s+moment)\b)"  # after "models" or an AI's name, never after "model"
)
_NO_SWITCH_REPLY = re.compile(
    r"\bI(?:\s+can(?:'t|not|\s+not)|(?:'m|\s+am)\s+(?:unable|not\s+able)\s+to)"
    r"\s+(?:\w+ly\s+)?(?:switch|change)\s+"
    r"(?:(?:(?:the|my|AI)\s+)?models?|to\s+(?:haiku|sonnet|opus|gemini|chat\s*gpt|grok|deep\s*seek|muse))" + _NO_SWITCH_END
    + r"|\bswitching\s+(?:the\s+)?models?\s+(?:is\s+not|isn't)\s+something\s+I\s+can\b"
    r"|\bI\s+(?:did\s+not|didn't|could\s+not|couldn't)\s+(?:quite\s+)?(?:catch|hear|make\s+out)\s+"
    r"(?:a|any|the|that)\s+model\s+(?:switch|change)\b",
    re.I,
)


def says_no_switch(reply):
    """True when a model's reply says it cannot switch models, or did not catch a model switch."""
    return bool(_NO_SWITCH_REPLY.search(reply.replace("’", "'")))


def no_switch_line():
    """The one line spoken in place of such a reply: what to say."""
    said = ['"switch to Sonnet"', '"switch to Opus"', '"switch to Haiku"', '"switch to Gemini"']
    said += [f'"switch to {a.name}"' for a in openai_style.AIS if settings.MORE_AI_KEYS.get(a.id)]
    return f"To change models{settings.address_tail()}, say {', '.join(said[:-1])} or {said[-1]}."


# The guide's features page: "how many features do you have" counts its table rows when asked, so the number is never stale.
# Your folder's saved guide comes first (separation step 16), so your own features are counted.
FEATURES_PAGE = os.path.join(settings.PROJECT_ROOT, "docs", "guide", "01a-what-she-can-do.md")
MY_FEATURES_PAGE = os.path.join("guide", "01a-what-she-can-do.md")


def features_page():
    """The features page read: your folder's saved one when there is one, else the program's (PersonalError if
    the switch cannot be followed)."""
    return personal.resolve(settings.PROJECT_ROOT, MY_FEATURES_PAGE) or FEATURES_PAGE


def feature_counts():
    """(total rows, [(group name, rows)]) of the features page, or None when it cannot be read or has no rows.

    A group is a bold heading line of the page and the table rows under it; its bracketed note is left out of the name.
    Rows above the first heading count in the total only."""
    try:
        path = features_page()
    except personal.PersonalError:  # never count the wrong page; the settings reader says why
        return None
    try:
        with open(path, encoding="utf-8") as page:
            lines = page.read().splitlines()
    except OSError:
        return None
    total, groups = 0, []
    for line in lines:
        heading = re.fullmatch(r"\*\*(.+)\*\*", line.strip())
        if heading:
            groups.append([re.sub(r"\s*\(.*?\)", "", heading.group(1)).strip(), 0])
        elif line.startswith("|") and set(line) - set("|-: ") and not line.startswith("| What it does"):
            total += 1
            if groups:
                groups[-1][1] += 1
    return (total, [(name, rows) for name, rows in groups if rows]) if total else None


def _spoken(name):
    """A name as a pattern: its words with any spacing between them ("A B C" also matches "abc")."""
    return r"\s*".join(re.escape(word) for word in name.split())


def address_pattern():
    """The assistant's name, its spellings (config "name_spellings") or any of config.json "extra_wake_words", as one pattern."""
    names = [
        n
        for n in (settings.ASSISTANT_NAME, *settings.NAME_VARIANTS, *getattr(settings, "EXTRA_WAKE_WORDS", ()))
        if n and n.split()
    ]
    return r"(?:" + "|".join(_spoken(n) for n in names) + r")"


def command_lead(address):
    """How a command may start: the address, then "yes", "okay" or "ok", then "please", then "can you"."""
    return (
        r"^\s*(?:" + address + r"[,\s]+)?(?:(?:yes|okay|ok)[,\s]+)?(?:please\s+)?(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?)?"
    )


def _compile(address):
    """Every pattern that may start with the address. Built when first needed, because the name is only known after
    settings.load(), and again if the name changes."""
    lead = command_lead(address)
    return SimpleNamespace(
        # mishear aliases 09-OCT-26, "gemina" 25-NOV-26
        sonnet=re.compile(
            lead
            + r"(?:" + _SWITCH + r"(?:sonic|club|summit)" + MODEL_TAIL
            + r"|" + _SWITCH_ANY + _claude("sonnet", "sonnet|sonet") + r")",
            re.I,
        ),
        opus=re.compile(lead + _SWITCH_ANY + _claude("opus", "opus"), re.I),
        gemini=re.compile(
            lead + _SWITCH_ANY + r"(?:gemini|jemini|geminy|jiminy|gemina)" + MODEL_TAIL, re.I
        ),
        haiku=re.compile(lead + _SWITCH_ANY + _claude("haiku", "haiku"), re.I),
        # Haiku too, but only in a copy made by Setup: handle_command decides
        claude=re.compile(lead + _SWITCH_ANY + r"claude" + MODEL_TAIL, re.I),
        other=re.compile(
            lead + r"(?:switch(?:\s+to)?|use)\s+(?:the\s+)?" + _OTHER_MODEL + MODEL_TAIL, re.I
        ),  # other makers get the not-available line instead of reaching the LLM
        # the four more AIs (llm/openai_style.py), each by its own words; tried before "other"
        more=tuple(
            (a.id, re.compile(lead + _SWITCH_ANY + r"(?:" + "|".join(a.words) + r")" + MODEL_TAIL, re.I))
            for a in openai_style.AIS
        ),
        which=re.compile(
            lead
            + r"(?:which|what)\s+model(?:\s+(?:are you using|is this|is active))?(?:[\s,]+(?:please|(?:right\s+)?now))*"
            + COMMAND_TAIL,
            re.I,
        ),
        version=re.compile(lead + r"(?:which|what)\s+version(?:\s+(?:are you|is this|are you running))?" + COMMAND_TAIL, re.I),
        features=re.compile(
            lead
            + r"how\s+many\s+(?:(?:features|functions|capabilities|skills)\s+(?:do\s+you\s+have|have\s+you\s+got|are\s+there|can\s+you\s+do)"
            + r"|things\s+can\s+you\s+do)"
            + COMMAND_TAIL,
            re.I,
        ),
        # "what time is it", also typed fast ("wht time is it"): the computer's own clock answers
        time=re.compile(
            lead
            + r"(?:(?:do\s+you\s+know\s+)?wh?a?t\s+time\s+(?:is\s+it|it\s+is)(?:\s+(?:right\s+)?now)?"
            + r"|wh?a?t(?:['\u2019]?s|\s+is)\s+the\s+time(?:\s+(?:right\s+)?now)?"
            + r"|tell\s+me\s+the\s+time)"
            + COMMAND_TAIL,
            re.I,
        ),
        auto=re.compile(lead + r"(?:turn\s+)?model[\s-]?routing\s+(on|off)" + COMMAND_TAIL, re.I),
        open_node=re.compile(
            lead + _OPEN_JUNK + r"(?:open|show\s+me|show|bring\s+up|pull\s+up)\s+(?:the\s+)?(.+?)" + COMMAND_TAIL, re.I
        ),
        open_section=re.compile(
            lead + _OPEN_JUNK + _SECTION_VERBS + r"(?:(?<=\s)|\s+)(?:the\s+)?(.+?)" + COMMAND_TAIL, re.I
        ),
        # "OpenAI" as the whole command: speech writes "open AI" as one word (AI section, A2)
        open_ai=re.compile(lead + r"open\s*a\.?\s*i\.?" + COMMAND_TAIL, re.I),
        rotate=re.compile(
            lead + r"(?:rotate|shuffle|scramble|mix\s+up|swap)\s+(?:the\s+)?satellite(?:'?s)?(?:\s+around)?" + COMMAND_TAIL, re.I
        ),
    )


_compiled = {"address": None, "patterns": None}


def _patterns():
    address = address_pattern()
    if _compiled["address"] != address:
        _compiled["address"], _compiled["patterns"] = address, _compile(address)
    return _compiled["patterns"]


# "open <node>" spoken aloud. graph-nodes.js stays the ONE node registry, so the server keeps no list of its own:
# the page sends what it drew on connect (routes\ws.py, type "nodes") and this matches against that. A phrase naming
# no node returns None and the message carries on to the model, so ordinary sentences with "open" in them still reach it
# (and a website asked for in other words, "open the Claude website", reaches the model's OPEN action). An exact website
# shortcut name is claimed earlier, by match_open_shortcut().
# Speech recognition also garbles the name it was addressed by ("I'm great you open ..."): up to four words ending in "you" may come
# before the verb. That cannot claim a stray sentence, because the rest must still name a node the page drew. The pattern itself
# is _patterns().open_node.
_OPEN_JUNK = r"(?:(?:[\w']+\s+){0,4}?you\s+)?"

# A request at the END of a longer sentence ("while I'm talking about this, can you open the local news"). It needs a
# spoken request ("can/could/would/will you", or "please") right before the verb, and the rest must still name a node the
# page drew, so ordinary talk containing the word "open" is not claimed. Tried only after the plain pattern above misses.
CMD_OPEN_NODE_LATE = re.compile(
    r"^\s*\S.*?[\s,;:.!?]+(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?|please\s+)"
    r"(?:open|show\s+me|show|bring\s+up|pull\s+up)\s+(?:the\s+)?(.+?)" + COMMAND_TAIL,
    re.I,
)

_OPEN_STRIP = re.compile(r"[^a-z0-9 ]+")
# The two open patterns back-track badly on a long run of spaces or punctuation (time grows with the square of the length:
# 8,000 such characters took seconds on the event loop). At this cap the worst case is a fraction of a second, and a long
# spoken sentence that ends in an open request ("... so can you open the local news") still fits; longer text goes to the model.
_OPEN_MAX_CHARS = 2000

# "open <section>": a section of the page's left menu (Home, a group, Calendar, Tasks, WhatsApp), by its exact name. The page sends its
# sections with its nodes (page_sections), so this keeps no list of its own. Tried before the node match, because a group's name
# ("Local") is only part of its nodes' names and would otherwise be "more than one node". Saying "section", "screen", "page",
# "tab" or "menu" after the name makes it a section for certain, so "open the Claude section" works although "open Claude" is
# the website (match_open_shortcut claims that first). The pattern itself is _patterns().open_section.
_SECTION_VERBS = r"(?:open|show\s+me|show|bring\s+up|pull\s+up|go\s+(?:back\s+)?(?:to\s+)?|take\s+me\s+(?:back\s+)?(?:to\s+)?|navigate\s+to)"
CMD_OPEN_SECTION_LATE = re.compile(
    r"^\s*\S.*?[\s,;:.!?]+(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?|please\s+)" + _SECTION_VERBS + r"(?:(?<=\s)|\s+)(?:the\s+)?(.+?)" + COMMAND_TAIL,
    re.I,
)
_SECTION_WORDS = {"section", "screen", "page", "tab", "menu", "view"}
# A renamed section still answers to its former name, by its hidden id (AI section spec A2, D3):
# "open the Claude section" opens AI and "open Drone" opens Drone Ops & Editing.
_FORMER_SECTION_NAMES = {"claude": "claude", "drone": "drone"}


def _section_key(text):
    """Spaces and a final s compared away: "whats app" is WhatsApp, "task" is Tasks."""
    return text.replace(" ", "").rstrip("s")


def _section_name(text):
    """A section name as words, with "&" said as "and" ("Drone Ops & Editing")."""
    return plain_words(text.replace("&", " and "))


def match_open_section(text):
    """{"id": <section id>, "line": <spoken line>} when text asks for exactly one of the page's menu sections, else None (so the
    message carries on to the node match and the model)."""
    if len(text) > _OPEN_MAX_CHARS or not page_sections:
        return None
    if _patterns().open_ai.match(text):
        text = "open AI"
    m = _patterns().open_section.match(text) or CMD_OPEN_SECTION_LATE.match(text)
    if not m:
        return None
    words = _section_name(m.group(1)).split()
    explicit = bool(words) and words[-1] in _SECTION_WORDS
    if explicit:
        words = words[:-1]
    said = " ".join(words)
    if not said:
        return None
    if not explicit and said in settings.OPEN_SHORTCUTS:
        return None  # "open Claude" is the website
    key = _section_key(said)
    for sec in page_sections:
        label = _section_name(sec.get("label") or "")
        if label and _section_key(label) == key:
            return {"id": sec["id"], "line": f"Opening {sec['label']}."}
    for sec in page_sections:
        former = _FORMER_SECTION_NAMES.get(sec.get("id"))
        if former and _section_key(former) == key:
            return {"id": sec["id"], "line": f"Opening {sec['label']}."}
    return None


# "rotate satellites": The City has no satellites and nothing on it moves for this command, so she says plainly that there is
# nothing to rotate. It needs no node list, so it is a pattern of its own (_patterns().rotate); chat.py sends the reply.


def match_rotate_satellites(text):
    """The spoken line when text is the "rotate satellites" command, else None."""
    if _patterns().rotate.match(" ".join(text.split())):
        return "There is nothing to rotate on The City."
    return None


def plain_words(text):
    """Lower-cased words only: speech recognition punctuates unpredictably and node labels carry none."""
    return " ".join(_OPEN_STRIP.sub(" ", text.lower()).split())


def _spoken_names(node):
    """The names a node answers to: its label, and its id read aloud ("storage-auditor" is "storage auditor"), which is what
    a node gets called when the label on screen says something else. The placeholders, and a node whose group is switched
    off in config.json, answer to nothing."""
    label = plain_words(node.get("label") or "")
    if not label or label == "tbu" or not features.node_enabled(node.get("id")):
        return []
    names = [label]
    node_id = str(node.get("id") or "")
    if not node_id.startswith("tbu"):
        alias = plain_words(node_id.replace("-", " "))
        if alias and alias != label:
            names.append(alias)
    return names


def _name_hit(said, said_words, name):
    # Spaces are compared away as well as matched on: a label written as one word is spoken as two
    # ("Webull" is heard as "web bull"), and the reverse happens just as often.
    tight, tight_said = name.replace(" ", ""), said.replace(" ", "")
    return (
        said == name
        or tight_said == tight
        or (len(tight_said) >= 3 and (tight_said in tight or tight in tight_said))
        or all(w in name.split() for w in said_words)
    )


def _sound_key(text):
    """A rough way of writing a name as it sounds: soft c as s, hard c/q as k, doubled letters once, and every vowel after
    the first letter dropped. "Web Bull" and "Webull" both come out as "wbl"."""
    s = plain_words(text).replace(" ", "")
    s = s.replace("ph", "f").replace("ck", "k")
    s = re.sub(r"c(?=[eiy])", "s", s)
    s = s.replace("c", "k").replace("q", "k").replace("x", "ks").replace("z", "s")
    s = re.sub(r"(.)\1+", r"\1", s)
    return s[:1] + re.sub(r"[aeiouy]", "", s[1:])


def _closeness(said, name):
    """0 to 1: how near a spoken name is to a node name, by spelling or by sound, whichever is nearer."""
    spelled = difflib.SequenceMatcher(None, said.replace(" ", ""), name.replace(" ", "")).ratio()
    said_key, name_key = _sound_key(said), _sound_key(name)
    if min(len(said_key), len(name_key)) < 4:  # too short to compare by sound
        return spelled
    return max(spelled, difflib.SequenceMatcher(None, said_key, name_key).ratio())


def _closest_node(said):
    """The one node the spoken name is clearly closest to, or None. This is only tried after the exact rules found nothing,
    so it can only turn a miss into an open, never change a match that already worked; a near-tie is left to the model."""
    if len(said.replace(" ", "")) < 5:
        return None
    scored = []
    for node in page_nodes:
        names = _spoken_names(node)
        if names:
            scored.append((max(_closeness(said, name) for name in names), node))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    if not scored or scored[0][0] < settings.OPEN_NODE_FUZZY_MIN:
        return None
    if len(scored) > 1 and scored[0][0] - scored[1][0] < settings.OPEN_NODE_FUZZY_MARGIN:
        return None
    return scored[0][1]


def _maybe_nodes(said):
    """Up to three nodes the assistant should ask about instead of guessing, or []. Either the spoken name is nearly one node's (at least
    OPEN_NODE_ASK_MIN) with a clear lead over the runner-up, or two or three nodes are too close to tell apart. Only tried after
    _closest_node found nothing to open; a name under five letters asks nothing, and an ordinary phrase scores too low to start a question."""
    if len(said.replace(" ", "")) < 5:
        return []
    scored = []
    for node in page_nodes:
        names = _spoken_names(node)
        if names:
            scored.append((max(_closeness(said, name) for name in names), node))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    if not scored or scored[0][0] < settings.OPEN_NODE_ASK_MIN:
        return []
    best = scored[0][0]
    close = [node for score, node in scored if best - score < settings.OPEN_NODE_FUZZY_MARGIN][:3]
    if len(close) > 1:
        return close
    if len(scored) > 1 and best - scored[1][0] < settings.OPEN_NODE_ASK_LEAD:
        return []
    return close


def _offer(nodes, which_one=False):
    """What match_open_node hands back when it should ask: the line to speak, and the nodes it is offering (chat.py keeps them
    until the person answers). which_one is the older wording for a phrase that matched several nodes by their letters."""
    offered = [{"id": n.get("id"), "label": n.get("label") or "that node", "voice": n.get("voice", True)} for n in nodes]
    labels = [o["label"] for o in offered]
    if len(offered) == 1:
        line = f"Did you mean {labels[0]}?"
    elif which_one:
        line = f"That matches more than one node: {', '.join(labels)}. Which one?"
    else:
        line = f"Did you mean {', '.join(labels[:-1])} or {labels[-1]}?"
    return {"id": None, "line": line, "ask": offered}


# A no is only a no when nothing else is said: "no", "no thanks", "never mind that". "no what's the weather" is a new request.
_PICK_NO_STARTS = {"no", "nope", "nah", "not", "cancel", "never", "nevermind", "forget", "stop", "nothing", "none"}
_PICK_NO_WORDS = _PICK_NO_STARTS | {"thanks", "thank", "you", "that", "this", "one", "not", "it", "mind", "please"}
_PICK_YES_WORDS = {"yes", "yeah", "yep", "yup", "correct", "right", "sure", "ok", "okay", "please", "do", "it", "open", "that", "one", "thats", "exactly"}
_PICK_ORDINALS = {"first": 0, "1st": 0, "1": 0, "second": 1, "2nd": 1, "2": 1, "third": 2, "3rd": 2, "3": 2, "last": -1}
_PICK_FILLER = {"the", "one", "ones", "please", "open", "that", "it", "yes", "yeah", "yep", "i", "meant", "mean", "said", "uh", "um", "er", "hmm", "with", "number"}


def parse_pick(text, offered):
    """The person's answer to "Did you mean X?" or "Which one?": the node (one of `offered`) picked, "cancel" for a no, "unclear" for a yes
    when several were offered or words that fit more than one of them, or None when it is not an answer at all (the message then
    carries on as a normal one). A name, a part of a name, "the second one" or "the last one" picks; a bare yes picks only a single offer."""
    said = plain_words(text)
    words = said.split()
    if not words or len(words) > 6:  # an answer is a few words; a longer sentence is a new message, even if it holds a "2"
        return None
    if words[0] in _PICK_NO_STARTS and all(w in _PICK_NO_WORDS for w in words):
        return "cancel"
    named = [w for w in words if w not in _PICK_FILLER]
    if len(named) == 1 and named[0] in _PICK_ORDINALS:  # "the second one", "last", "number 2" only: never a digit or "last" inside a request
        i = _PICK_ORDINALS[named[0]]
        return offered[i] if -len(offered) <= i < len(offered) else "unclear"
    if named:
        phrase = " ".join(named)
        hits = [o for o in offered if any(_name_hit(phrase, named, name) for name in _spoken_names(o))]
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            return "unclear"
    if all(w in _PICK_YES_WORDS for w in words):
        return offered[0] if len(offered) == 1 else "unclear"
    return None


def match_open_shortcut(text):
    """The website shortcut name when text is an open command for exactly a shortcut's name ("open Claude", "open Anthropic
    console"; also at the end of a longer request, as for nodes) and no node on the page carries that exact name; else None.
    Tried before the node match, so "open Claude" opens claude.ai instead of the Claude Usage node, whose name only contains
    the word; "open Claude Usage" still opens the node."""
    if len(text) > _OPEN_MAX_CHARS:
        return None
    m = _patterns().open_node.match(text) or CMD_OPEN_NODE_LATE.match(text)
    if not m:
        return None
    said = plain_words(m.group(1))
    if said not in settings.OPEN_SHORTCUTS:
        return None
    if any(said in _spoken_names(node) for node in page_nodes):
        return None  # a node with exactly this name wins
    return said


def match_open_node(text):
    """Returns None when this is not an open command or names no node the page drew, so the message still reaches
    the model. Otherwise {"id": <node id>, "line": <spoken line>}, with id None when there is nothing to open and
    the line says why (a node the browser will not let voice open). A phrase matching several nodes, or nearly one, also has id None
    and an "ask" list: the line is the question and chat.py waits for the answer (parse_pick)."""
    if len(text) > _OPEN_MAX_CHARS:
        return None
    m = _patterns().open_node.match(text) or CMD_OPEN_NODE_LATE.match(text)
    if not m:
        return None
    said = plain_words(m.group(1))
    if not said:
        return None
    said_words = said.split()
    hits = []
    exact = []
    for node in page_nodes:
        names = _spoken_names(node)
        if any(_name_hit(said, said_words, name) for name in names):
            hits.append(node)
            if said in names:
                exact.append(node)
    if exact:
        hits = exact[:1]
    if not hits:
        close = _closest_node(said)  # a mishear ("Network Mopper") or another spelling
        if close is None:
            maybe = _maybe_nodes(said)  # nearly a node's name, or two nearly tied: ask instead of guessing or going quiet
            return _offer(maybe) if maybe else None
        hits = [close]
    if len(hits) > 1:
        return _offer(hits[:3], which_one=True)
    node = hits[0]
    label = node.get("label") or "that node"
    if not node.get("voice", True):
        return {"id": None, "line": f"I cannot open {label} by voice. You have to select it with the mouse."}
    return {"id": node.get("id"), "line": f"Opening {label}."}


def handle_command(text):
    """Python-only voice commands. Returns the spoken line, or None if text is not a command."""
    text = " ".join(text.split())  # a gap of thousands of spaces kept the patterns busy for seconds
    cmd = _patterns()
    haiku = cmd.haiku.match(text) or (is_template(settings.config) and cmd.claude.match(text))
    if (cmd.sonnet.match(text) or cmd.opus.match(text) or haiku) and not settings.ANTHROPIC_API_KEY:
        return "Claude is not set up yet. It needs an Anthropic key."
    if cmd.sonnet.match(text):
        routing["active"] = "sonnet"
        return "Switched to Sonnet."
    if cmd.opus.match(text):
        routing["active"] = "opus"
        return "Switched to Opus."
    if haiku:
        routing["active"] = "haiku"
        return "Switched to Haiku."
    if cmd.gemini.match(text):
        if not settings.GEMINI_API_KEY:
            return "Gemini is not set up yet. It needs a Gemini key."
        routing["active"] = "gemini"
        return "Switched to Gemini."
    for ai_id, pattern in cmd.more:
        if pattern.match(text):
            ai = openai_style.BY_ID[ai_id]
            if not settings.MORE_AI_KEYS.get(ai_id):
                return f"{ai.name} is not set up yet. It needs {ai.key_words}."
            routing["active"] = ai_id
            return f"Switched to {ai.name}."
    if cmd.other.match(text):
        names = ["Haiku", "Sonnet", "Opus", "Gemini", *openai_style.NAMES.values()]
        return f"Only {', '.join(names[:-1])} and {names[-1]} are available."
    m = cmd.auto.match(text)
    if m:
        routing["auto"] = m.group(1).lower() == "on"
        return f"Model routing {m.group(1).lower()}."
    if cmd.which.match(text):
        act = routing["active"]
        if act == "sonnet":
            model = f"Sonnet at {SONNET_EFFORT} effort"
        elif act == "opus":
            model = f"Opus at {SONNET_EFFORT} effort"
        elif act == "gemini":
            model = "Gemini"
        elif act in openai_style.NAMES:
            model = openai_style.NAMES[act]
        else:
            model = "Haiku"
        return f"Active model: {model}. Model routing is {'on' if routing['auto'] else 'off'}."
    if cmd.time.match(text):
        return f"It's {clock_style.clock(datetime.now())}."  # the clock chosen at setup
    if cmd.version.match(text):
        return f"I'm version {settings.VERSION}, built since {settings.BUILD_START_DATE}."
    if cmd.features.match(text):
        counts = feature_counts()
        if counts is None:
            return "I can't count my features right now, because my features page is not there."
        total, groups = counts
        said = f"I have {total} features"
        if groups:
            said += f" in {len(groups)} group{'s' if len(groups) != 1 else ''}. " + " ".join(
                f"{name}: {rows}." for name, rows in groups
            )
        return said if groups else said + "."
    return None
