"""Reply checker: a Claude Code "Stop" hook that sends a reply back when it contains codes.

The owner's rule (2026-11-05): nothing written to him may contain codes: no R-, T- or CL- numbers,
no commit ids and no standard numbers. Claude Code runs this script when a reply ends. If the
reply broke the rule, the script answers with a block and a plain reason, and Claude says in one
short sentence which rule it missed. It does not write the reply again, because the reply is
already on the owner's screen and he would read it twice. On the second try the reply is always let
through, so it can never loop. Any error
lets the reply through: the checker must never break a session.

Each rule has an off switch in ``reply_rules.json`` next to this file.

    reply_rules.py                 run as the hook (reads the hook's JSON from standard input)
    reply_rules.py off no_codes    turn a rule off
    reply_rules.py on no_codes     turn a rule on
    reply_rules.py install         add the hook to ~/.claude/settings.json (the old file is kept)
    reply_rules.py uninstall       take the hook out again
"""

import json
import re
import sys
import unicodedata
from pathlib import Path

RULES_FILE = Path(__file__).with_name("reply_rules.json")
SETTINGS_FILE = Path.home() / ".claude" / "settings.json"
SETTINGS_BACKUP_SUFFIX = ".before-reply-rules"
DEFAULT_RULES = {
    "no_codes": True,
    "military_time": True,
    "imperial_units": True,
    "one_question": True,
    "no_question_after_wrap": True,
    "matrix_last": True,
}

# A commit id: hex letters and digits (at least one of each), not part of a longer name or path.
_EDGE_BEFORE = r"(?<![\w./\\-])"
_EDGE_AFTER = r"(?![\w/\\-])(?!\.\w)"
CODE_PATTERNS = [
    re.compile(r"\b(?:R|T|D)-[A-Z]{2,4}-\d{1,3}[a-z]?\b"),  # requirement and test numbers
    re.compile(r"\bCL-\d{2,4}\b"),  # change-list numbers
    re.compile(
        _EDGE_BEFORE + r"(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}" + _EDGE_AFTER
    ),  # commit ids
    re.compile(r"\b(?:ISO|IEC|IEEE|PEP)\b[ /A-Z]*\d{1,5}\b"),  # standard numbers
]


def find_codes(text):
    """Return every code found in ``text``, in order, each once."""
    found = []
    for pattern in CODE_PATTERNS:
        for match in pattern.finditer(text or ""):
            if match.group(0) not in found:
                found.append(match.group(0))
    return found


TWELVE_HOUR_PATTERNS = [
    re.compile(r"\b\d{1,2}:\d{2}\s?[AaPp](?:\.[Mm]\.?|[Mm])(?![A-Za-z])"),  # 8:04 PM, 10:30 a.m.
    re.compile(r"(?<![:\d])\b\d{1,2}\s?[AaPp][Mm]\b"),  # 3 pm, 11PM, 7 AM
]
METRIC_PATTERNS = [
    re.compile(
        r"\b\d[\d,.]*\s?(?:kms?|kilomet(?:er|re)s?|meters?|metres?|kgs?|kilograms?|cm|mm"
        r"|centimet(?:er|re)s?|millimet(?:er|re)s?|liters?|litres?)\b",
        re.I,
    ),
    re.compile(r"\d\s?°\s?C\b|\d\s?(?:degrees\s)?celsius\b", re.I),
]
_PASTE_BLOCK = re.compile(r"```text\n.*?\n```", re.S)
_QUOTED = re.compile(
    r'(?<!\d)"[^"\n]*"|“[^”\n]*”|`[^`\n]*`'
)  # an example in quotes is not a time he is shown; a " after a digit is an inch mark
_QUESTION = re.compile(r"\?(?=\s|$|[|)\]*_]|<[A-Za-z/])")  # "<" only as markup: <br>, </td>
# The reply is read as Markdown by a proven reader (markdown-it-py, CommonMark with tables),
# so headings, quoted lines, code and bold follow the real rules rather than hand-built ones.
_MARKDOWN = []  # the reader, made on first use
_ASIDE = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")
_BREAKS = ("softbreak", "hardbreak")
# A quoted line, at any depth: code by indent is switched off, so a deep > in a list is a quote.
_QUOTE_LINE = re.compile(r"\s*(?:(?:[-*+]|\d{1,9}[.)])\s+)*>")
_LABEL_MAX_WORDS = 60  # a longer bold or italic run is a paragraph, not a label
# A closing fence line, inside a list or quote too (any indent, > marks, Windows line ends).
_FENCE_CLOSE = r"[\s>]*{mark}{{{n},}}\s*$"


def _markdown():
    """Return the Markdown reader, made once.

    Raw HTML is read as plain text and an indented paragraph stays a paragraph: in a chat
    reply both are words he reads, not hidden markup or a code box.
    """
    if not _MARKDOWN:
        from markdown_it import MarkdownIt

        reader = MarkdownIt("commonmark", options_update={"html": False})
        _MARKDOWN.append(reader.enable("table").disable("code"))
    return _MARKDOWN[0]


def _end_quotes(text):
    """Put a blank line after a quoted (>) line that runs straight into an unquoted one.

    Markdown would fold the unquoted line into the quote; in a reply it is Claude's own.
    """
    lines = text.split("\n")
    out = []
    for i, line in enumerate(lines):
        out.append(line)
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if _QUOTE_LINE.match(line) and nxt.strip() and not _QUOTE_LINE.match(nxt):
            out.append("")
    return "\n".join(out)


def _next_type(children, i):
    """Return the type of the first token after ``i`` that is not empty text."""
    for tok in children[i + 1 :]:
        if tok.type != "text" or tok.content:
            return tok.type
    return ""


def _is_real_text(after):
    """Say whether ``after`` holds real text, not just a bracketed aside or punctuation.

    "Yes." is real text; "(yes/no).", "[yes/no]" and "." are not, so a bold question
    followed only by them is still a question.
    """
    return any(
        ch.isalnum() or unicodedata.category(ch) == "So" for ch in _ASIDE.sub("", after)
    )  # a word, or a symbol such as a check mark


def _close_index(children, start):
    """Return the index of the token that closes the one opened at ``start``."""
    depth = 0
    for i in range(start, len(children)):
        depth += children[i].nesting
        if depth == 0:
            return i
    return len(children) - 1


def _rest_of_line(children, start):
    """Return the plain text and inline code from ``start`` to the end of its line."""
    words = []
    for tok in children[start:]:
        if tok.type in _BREAKS:
            break
        if tok.type in ("text", "code_inline"):
            words.append(tok.content)
    return "".join(words)


def _text_between(children, start, end):
    """Return the plain text of the tokens from ``start`` to ``end``."""
    return "".join(t.content for t in children[start : end + 1] if t.type == "text")


def _opens_bold(children, i, stray=False):
    """Say whether the token at ``i`` opens bold.

    *** can read as italics around bold, and an unclosed ** as a star and italics.
    """
    tok = children[i]
    return tok.type == "strong_open" or (
        tok.type == "em_open" and (stray or _next_type(children, i) == "strong_open")
    )


def _word_count(children, start, end):
    """Return how many words the text tokens from ``start`` to ``end`` hold."""
    return sum(len(t.content.split()) for t in children[start : end + 1] if t.type == "text")


def _bold_run(children, start):
    """Return the closing index of each bold span in the run opened at ``start``.

    Bold spans with only spaces between them are one run (two labels in a row). A span of
    more than ``_LABEL_MAX_WORDS`` words is a paragraph: the first one gives an empty list, a
    later one ends the run.
    """
    end = _close_index(children, start)
    if _word_count(children, start, end) > _LABEL_MAX_WORDS:
        return []
    ends = [end]
    while True:
        j = end + 1
        while j < len(children) and children[j].type == "text" and not children[j].content.strip():
            j += 1
        if j >= len(children) or not _opens_bold(children, j):
            return ends
        end = _close_index(children, j)
        if _word_count(children, j, end) > _LABEL_MAX_WORDS:
            return ends
        ends.append(end)


def _answer_on_next_line(children, start):
    """Say whether the line after the one holding ``start`` is a plain answer.

    It is when it holds real text and does not open with bold ("**Can it fly?**" then
    "No, it cannot." on the next line): the bold line above it repeats his question.
    """
    for i in range(start, len(children)):
        if children[i].type in _BREAKS:
            k = i + 1
            while (
                k < len(children)
                and children[k].type == "text"
                and not children[k].content.strip()
            ):
                k += 1
            if k >= len(children) or _opens_bold(children, k):
                return False
            return _is_real_text(_rest_of_line(children, k))
    return False


def _labels_end(children, start):
    """Return the index after the bold labels that open a line at ``start``, or None.

    The labels are the whole run when real text follows it, on its line or as the next
    line. When nothing follows, the last span may be a bold answer ("**Can it fly?**
    **No.**"): the spans before it are labels.
    """
    ends = _bold_run(children, start)
    if not ends:
        return None
    if _is_real_text(_rest_of_line(children, ends[-1] + 1)):
        return ends[-1] + 1
    if _answer_on_next_line(children, ends[-1] + 1):
        return ends[-1] + 1
    if len(ends) > 1 and "?" not in _text_between(children, ends[-2] + 1, ends[-1]):
        return ends[-2] + 1
    return None


def _escape_open_fence(text, tokens):
    """Return ``text`` with an unclosed code fence's opening marks escaped, or None.

    An unclosed fence would hide every line after it from the checker; read as plain text,
    the questions after it count.
    """
    lines = text.split("\n")
    last = len(lines)
    while last and not lines[last - 1].strip():
        last -= 1
    for tok in tokens:
        if tok.type != "fence" or not tok.map:
            continue
        start, end = tok.map
        if end < last:  # it ends before the reply does: the reader closed it
            continue
        mark = tok.markup
        closer = re.compile(_FENCE_CLOSE.format(mark=re.escape(mark[0]), n=len(mark)))
        if end - 1 > start and closer.match(lines[end - 1]):
            continue
        line = lines[start]
        k = line.find(mark)
        if k < 0:
            return None
        lines[start] = line[:k] + "".join("\\" + ch for ch in mark) + line[k + len(mark) :]
        return "\n".join(lines)
    return None


def _paragraph_text(children):
    """Return the text of one paragraph or table cell, with bold labels left out.

    A bold label opens a line and has real text after it on its closing line; it repeats
    his question rather than asking one. Inline code is left out too.
    """
    kept = []
    i, line_start, stray = 0, True, False
    while i < len(children):
        tok = children[i]
        if tok.type in _BREAKS:
            kept.append("\n")
            line_start, stray = True, False
        elif line_start and tok.type == "text" and tok.content.lstrip().startswith(">"):
            # a quoted line too deep for the reader to call a quote is still his words
            while i + 1 < len(children) and children[i + 1].type not in _BREAKS:
                i += 1
            line_start = False
        elif line_start and tok.type == "text" and not tok.content.strip("*_"):
            stray = stray or bool(tok.content)  # a stray star before the bold, or nothing
        else:
            if line_start and _opens_bold(children, i, stray):
                after = _labels_end(children, i)
                if after is not None:
                    i, line_start = after, False
                    continue
            if tok.type == "text":
                kept.append(tok.content)
            line_start = False
        i += 1
    return " ".join(kept)


def _questions_text(text):
    """Return the parts of a reply that can hold his questions being asked.

    Headings, quoted (>) lines, code boxes and bold labels are left out.
    """
    parts, skipping = [], 0
    source = _end_quotes(text.replace("\r\n", "\n").replace("\r", "\n"))
    tokens = _markdown().parse(source)
    for _ in range(3):  # each pass escapes one unclosed fence; deeper nesting stays hidden
        fixed = _escape_open_fence(source, tokens)
        if fixed is None:
            break
        source, tokens = fixed, _markdown().parse(fixed)
    for tok in tokens:
        if tok.type in ("heading_open", "blockquote_open"):
            skipping += 1
        elif tok.type in ("heading_close", "blockquote_close"):
            skipping -= 1
        elif tok.type == "inline" and not skipping:
            parts.append(_paragraph_text(tok.children or []))
    return "\n".join(parts)


def _find_all(patterns, text):
    """Return what any pattern matches in ``text``, in order, each once."""
    found = []
    for pattern in patterns:
        for match in pattern.finditer(text or ""):
            if match.group(0) not in found:
                found.append(match.group(0))
    return found


def find_twelve_hour_times(text):
    """Return every 12-hour time (8:04 PM, 3 pm) in ``text``, quoted examples left out."""
    return _find_all(TWELVE_HOUR_PATTERNS, _QUOTED.sub("", text or ""))


def find_metric_units(text):
    """Return every metric measure (3 km, 2.5 kg, 30 °C) in ``text``, quoted examples left out."""
    return _find_all(METRIC_PATTERNS, _QUOTED.sub("", text or ""))


def count_questions(text):
    """Count the questions Claude asks.

    Left out: quotes, backticks, code boxes, heading lines (# and underlined), quoted (>)
    lines and a bold label (or a run of them) that opens a line, since those repeat his
    questions rather than ask new ones. If the Markdown reader fails, the answer is 0: a
    check that cannot read the reply lets it through rather than block a good one.
    """
    try:
        text = _questions_text(text or "")
    except Exception:  # noqa: BLE001  the checker must never break a session
        return 0
    return len(_QUESTION.findall(_QUOTED.sub("", text)))


def question_after_paste_block(text):
    """Say whether a question follows the last paste block (the ```text box of a wrap)."""
    blocks = list(_PASTE_BLOCK.finditer(text or ""))
    return bool(blocks) and "?" in text[blocks[-1].end() :]


def text_after_matrix(text):
    """Say whether anything is written below the matrix (the last table headed # and What)."""
    lines = (text or "").splitlines()
    end = None
    for i, line in enumerate(lines):
        header = line.strip().startswith("|") and "#" in line and "What" in line
        if header:
            j = i
            while j + 1 < len(lines) and lines[j + 1].strip().startswith("|"):
                j += 1
            end = j
    return end is not None and any(line.strip() for line in lines[end + 1 :])


def _is_prompt(row):
    """Say whether a row is the owner's own message and not a tool result handed back to Claude."""
    if row.get("type") != "user":
        return False
    content = (row.get("message") or {}).get("content")
    if isinstance(content, str):
        return True
    return isinstance(content, list) and any(
        b.get("type") == "text" for b in content if isinstance(b, dict)
    )


def this_turns_text(transcript_path):
    """Return Claude's words since the owner's last message (no thinking, no tool calls)."""
    return "\n".join(this_turns_messages(transcript_path))


def this_turns_messages(transcript_path):
    """Return each separate piece of text Claude wrote since the owner's last message, in order."""
    rows = []
    with open(transcript_path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    start = max((i for i, row in enumerate(rows) if _is_prompt(row)), default=-1) + 1
    parts = []
    for row in rows[start:]:
        if row.get("type") != "assistant":
            continue
        for block in (row.get("message") or {}).get("content") or []:
            if isinstance(block, dict) and block.get("type") == "text" and block.get("text"):
                parts.append(block["text"])
    return parts


def _load_rules(rules_file):
    """Return the rules with their switches; a missing or broken file means the defaults."""
    try:
        return {**DEFAULT_RULES, **json.loads(Path(rules_file).read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULT_RULES)


def _run_hook(stdin, stdout, config, rules_file):
    """Check the finished reply; print a block answer if it holds codes."""
    try:
        data = json.loads(stdin.read())
        rules = {**DEFAULT_RULES, **(config if config is not None else _load_rules(rules_file))}
        if data.get("stop_hook_active"):
            return 0
        problems = find_problems(this_turns_messages(data["transcript_path"]), rules)
        if problems:
            reason = (
                "The owner's rules were broken in this reply. "
                + " ".join(problems)
                + " Do not write the reply again: it is already on his screen and he would read it"
                " twice. Say in one short sentence, in plain words and with no question, which"
                " rule was missed, and follow the rule from now on."
            )
            stdout.write(json.dumps({"decision": "block", "reason": reason}))
    except Exception:  # noqa: BLE001  any error lets the reply through: never break a session
        return 0
    return 0


def _clock_is_24_hour():
    """Say whether the saved clock is the 24-hour one; True when it cannot be read.

    The hook runs as ``python -I``, so the project folder is put on the path here. Only the
    settings file is read, never the credential store, and only when a 12-hour time was found.
    """
    try:
        project = str(Path(__file__).resolve().parents[2])
        if project not in sys.path:
            sys.path.append(project)
        from util import clock_style, personal

        with open(personal.settings_path(project), encoding="utf-8-sig") as handle:
            return bool(clock_style.is_hour24(json.load(handle)))
    except Exception:  # noqa: BLE001  anything wrong keeps the rule on
        return True


def find_problems(messages, rules):
    """Return one plain sentence for each rule the replies broke, for the rules that are on.

    No codes, military time and imperial units look at everything written this turn; one question,
    no question after a wrap and the matrix last look only at the last message the owner reads.
    """
    text = "\n".join(messages)
    last = messages[-1] if messages else ""
    problems = []
    if rules.get("no_codes") and (codes := find_codes(text)):
        problems.append(
            "No codes in anything written to him; this reply contains: "
            + ", ".join(codes)
            + " (no R-, T- or CL- numbers, no commit ids, no standard numbers)."
        )
    times = find_twelve_hour_times(text) if rules.get("military_time") else []
    if times and _clock_is_24_hour():
        problems.append(
            "Write times in military time, four digits and no AM or PM (2004, not 8:04 PM);"
            " found: " + ", ".join(times) + "."
        )
    if rules.get("imperial_units") and (metric := find_metric_units(text)):
        problems.append(
            "Use imperial units (miles, feet, pounds, Fahrenheit), never metric; found: "
            + ", ".join(metric)
            + "."
        )
    questions = count_questions(last)
    if rules.get("one_question") and questions > 1:
        words = {2: "two", 3: "three", 4: "four"}
        problems.append(
            f"The last message asks {words.get(questions, questions)} questions; ask one at a"
            " time, and put anything you need from him in the matrix."
        )
    if rules.get("no_question_after_wrap") and question_after_paste_block(last):
        problems.append("A question comes after the paste block; after a wrap, ask nothing.")
    if rules.get("matrix_last") and text_after_matrix(last):
        problems.append("Text is written below the matrix; the matrix is the last thing.")
    return problems


def _switch(argv, rules_file):
    """Turn a rule on or off in the switch file."""
    name = argv[1] if len(argv) > 1 else ""
    if name not in DEFAULT_RULES:
        print(f"No such rule: {name!r}. Rules: {', '.join(DEFAULT_RULES)}", file=sys.stderr)
        return 1
    rules = _load_rules(rules_file)
    rules[name] = argv[0] == "on"
    Path(rules_file).write_text(json.dumps(rules, indent=2) + "\n", encoding="utf-8")
    print(f"{name}: {'on' if rules[name] else 'off'}")
    return 0


def _command():
    """Return the shell line Claude Code runs for this hook."""
    python = Path(sys.executable).as_posix()
    script = Path(__file__).resolve().as_posix()
    return f'"{python}" -I "{script}"'


def _hook_groups(settings):
    """Return the Stop hook groups of a settings dict, creating them when missing."""
    return settings.setdefault("hooks", {}).setdefault("Stop", [])


def _without_ours(group):
    """Return the group without this script's hooks; None when it held nothing else."""
    hooks = group.get("hooks", [])
    kept = [h for h in hooks if "reply_rules.py" not in h.get("command", "")]
    if kept == hooks:
        return group
    return {**group, "hooks": kept} if kept else None


def _edit_settings(settings_file, add):
    """Add or remove this hook in the settings file; the first change keeps the old file."""
    path = Path(settings_file)
    settings = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    backup = path.with_name(path.name + SETTINGS_BACKUP_SUFFIX)
    if path.exists() and not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    groups = [g for g in map(_without_ours, _hook_groups(settings)) if g is not None]
    if add:
        groups.append({"hooks": [{"type": "command", "command": _command()}]})
    settings["hooks"]["Stop"] = groups
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{'installed in' if add else 'removed from'} {path}")
    return 0


def main(argv, stdin=None, stdout=None, config=None, rules_file=None, settings_file=None):
    """Run the hook, or one of the commands (off, on, install, uninstall); return the exit code."""
    rules_file = rules_file or RULES_FILE
    if argv and argv[0] in ("on", "off"):
        return _switch(argv, rules_file)
    if argv and argv[0] in ("install", "uninstall"):
        return _edit_settings(settings_file or SETTINGS_FILE, argv[0] == "install")
    return _run_hook(stdin or sys.stdin, stdout or sys.stdout, config, rules_file)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
