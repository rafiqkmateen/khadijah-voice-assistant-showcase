"""Turning an answer into its value (check), asking one question (ask_one) and the answers file."""

import json
import os
import re
import shutil

from setup_basics import NO, YES, BadAnswer, check_number, no_hidden, plain_value, web_address
from setup_cinemas import check_cinemas
from setup_city_lookup import NEWSPAPERS_MAX
from setup_questions import FRAMED_HELP, NOTICE_RULE, QUESTIONS, RETIRED_ANSWERS, SECRET_IDS
from setup_screens import ask_screens, check_screens
from setup_sports_lists import SPORTS_LEAGUES, check_leagues, check_teams

# The person's own GitHub page, as services/city_template.py takes it (nothing else is kept)
GITHUB_PAGE = re.compile(
    r"^https://github\.com/[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})(?:/[A-Za-z0-9._-]{1,100})?$")


def check(q, raw):
    """Turn a typed or file answer into its value; None means skipped. Raises BadAnswer."""
    if isinstance(raw, str):
        raw = no_hidden(raw).strip()
    elif isinstance(raw, list):
        raw = [no_hidden(x) if isinstance(x, str) else x for x in raw]
    if raw is None or (isinstance(raw, str) and raw.lower() in ("skip", "")):
        if not q["optional"]:
            raise BadAnswer("This one is needed; it cannot be skipped.")
        return None
    kind = q["kind"]
    if kind == "yesno":
        if isinstance(raw, bool):
            return raw
        word = str(raw).lower()
        if word in YES or word in NO:
            return word in YES
        raise BadAnswer("Please answer yes or no.")
    if kind == "number":
        try:
            number = int(raw)
        except (TypeError, ValueError):
            raise BadAnswer("Please type a whole number.") from None
        if number < 0:
            raise BadAnswer("Please type a number of 0 or more.")
        return number
    if kind == "choice":
        word = str(raw).strip().lower()
        values = q.get("values", {})  # plain name -> the value the app reads
        if word not in q["choices"] and word not in values and word not in values.values():
            raise BadAnswer("Please pick one of: " + ", ".join(q["choices"]) + ".")
        return values.get(word, word)
    if kind == "float":
        number = check_number(raw, -q["limit"], q["limit"])
        return number
    if kind == "screens":
        return check_screens(raw)
    if kind == "labels":
        return check_labels(raw)
    if kind == "keyfile":
        if not os.path.isfile(str(raw)):
            raise BadAnswer("That file does not exist.")
        return str(raw)
    if kind == "path":
        if not os.path.isdir(str(raw)):
            raise BadAnswer("That folder does not exist.")
        return str(raw)
    if kind == "list":
        if isinstance(raw, list):
            return [str(x).strip() for x in raw if str(x).strip()]
        return [part.strip() for part in str(raw).split(",") if part.strip()]
    if kind == "url":
        if q.get("can_be_none") and str(raw).lower() == "none":
            return ""  # the saved one is taken out
        address = web_address(raw)
        if q.get("github") and (not GITHUB_PAGE.match(address) or re.search(r"/\.\.?$", address)):
            raise BadAnswer("Please type your GitHub page address, for example "
                            "https://github.com/your-name")
        return address
    if kind == "currency":
        code = str(raw).strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", code):
            raise BadAnswer("Please type a three-letter currency code, for example EUR.")
        return code
    if kind == "code2":
        code = str(raw).strip().upper()
        if not re.fullmatch(r"[A-Z]{2}", code):
            raise BadAnswer("Please type a two-letter country code, for example GB.")
        return code
    if kind == "papers":
        return check_papers(raw)
    if kind == "leagues":
        return check_leagues(raw)
    if kind == "teams":
        return check_teams(raw)
    if kind == "cinemas":
        return check_cinemas(raw)
    return str(raw)


def folder_path(raw):
    """Return a typed path as a full path (quotes, ~ and %NAME% allowed); never looks in it."""
    text = str(raw).strip().strip('"').strip()
    return os.path.abspath(os.path.expandvars(os.path.expanduser(text)))


def _voice_file(q, keep_hint, input_fn, print_fn):
    """Ask for one voice file until it exists; "" is Enter, None is skip."""
    print_fn(f"\n{q['why']}")
    while True:
        raw = input_fn(f"{q['prompt']}{keep_hint} (or skip): ").strip()
        if raw == "" or raw.lower() == "skip":
            return "" if raw == "" else None
        path = folder_path(raw)  # quotes, ~ and %NAME% allowed, as for a folder
        if not os.path.isfile(path):
            print_fn("That file does not exist. Type the file's full path, or skip.")
        elif q["copy_as"].endswith(".wav") and not path.lower().endswith(".wav"):
            print_fn("The recording must be a .wav file. Type its full path, or skip.")
        else:
            return path


def ask_voice_files(sample_q, words_q, folder, input_fn, print_fn):
    """Ask for the local voice's recording and its words and copy both in.

    Returns "copied", "kept" (Enter kept the two files already in place) or None (the voice is
    silent until both are there). Both are copied or neither, so a new recording never sits
    beside the words of an old one. The person's own files are copied, never moved.
    """
    voice_dir = os.path.join(folder, "voice", "personal-voice")
    have = all(os.path.isfile(os.path.join(voice_dir, q["copy_as"]))
               for q in (sample_q, words_q))
    silent = ("Without both files the local voice is silent. Later, put the recording in the "
              "app's folder, under voice\\personal-voice, as sample.wav, with its words in "
              "sample.txt beside it, or run Setup again.")
    recording = _voice_file(sample_q, " [Enter keeps the one already saved]" if have else "",
                            input_fn, print_fn)
    if recording == "" and have:
        return "kept"
    if not recording:
        print_fn(silent)
        return None
    words = _voice_file(words_q, "", input_fn, print_fn)
    if not words:
        print_fn(silent)
        return None
    try:
        os.makedirs(voice_dir, exist_ok=True)
        for source, q in ((recording, sample_q), (words, words_q)):
            shutil.copyfile(source, os.path.join(voice_dir, q["copy_as"]))
    except OSError:
        print_fn("The files could not be copied. " + silent)
        return None
    print_fn("Copied the recording and its words into the app's folder, under "
             "voice\\personal-voice.")
    return "copied"


def check_labels(raw):
    """Group names as features.py reads them: {"<group>": "<text>"}."""
    if isinstance(raw, dict):
        pairs = list(raw.items())
    else:
        pairs = []
        for part in str(raw).split(","):
            if part.strip():
                if "=" not in part:
                    raise BadAnswer("Please type group=name pairs, for example money=Wallet.")
                pairs.append(part.split("=", 1))
    out = {}
    for key, text in pairs:
        key, text = " ".join(str(key).split()).lower(), " ".join(str(text).split())[:40]
        if not key or not text:
            raise BadAnswer("Each pair needs a group and a name, for example money=Wallet.")
        out[key] = text
    return out


def check_papers(raw):
    """Newspapers as [{"name", "url"}], three at most (an answers file gives this list)."""
    if not isinstance(raw, list):
        raise BadAnswer("Newspapers must be a list of name and web address blocks.")
    if len(raw) > NEWSPAPERS_MAX:
        raise BadAnswer(f"Please name {NEWSPAPERS_MAX} newspapers at most.")
    out = []
    for entry in raw:
        if not isinstance(entry, dict):
            raise BadAnswer("Each newspaper must be a block of name and web address.")
        name = " ".join(no_hidden(str(entry.get("name") or "")).split())[:40]
        if not name:
            raise BadAnswer("Each newspaper needs a name.")
        out.append({"name": name, "url": web_address(entry.get("url") or "")})
    return out


def ask_paper(n, input_fn, print_fn):
    """Ask one newspaper's name and web address; None when either is skipped (skip or Enter)."""
    name = " ".join(input_fn(f"Newspaper {n} name (or skip): ").split())[:40]
    if name.lower() in ("", "skip"):
        print_fn(f"Newspaper {n} skipped.")
        return None
    while True:
        raw = input_fn(f"Newspaper {n} web address (or skip): ").strip()
        if raw.lower() in ("", "skip"):
            print_fn(f"Newspaper {n} skipped.")
            return None
        try:
            return {"name": name, "url": web_address(raw)}
        except BadAnswer as problem:
            print_fn(str(problem))


def ask_papers(q, default, input_fn, print_fn):
    """How many local newspapers, then each one's name and web address.

    Every question can be skipped: skip (or Enter) at a name or a web address skips that
    newspaper. A count of 0 saves none; a count whose newspapers were all skipped counts as
    skipping the question (None), so the newspapers saved before are kept.
    """
    hint = " [keep the newspapers set before]" if default else ""
    while True:
        raw = input_fn(f"{q['prompt']}{hint} (or skip): ").strip()
        if raw == "" and default:
            return default
        if raw.lower() in ("", "skip"):
            return None
        try:
            count = check_number(raw, 0, NEWSPAPERS_MAX, whole=True)
            break
        except BadAnswer as problem:
            print_fn(str(problem))
    papers = [p for p in (ask_paper(n, input_fn, print_fn) for n in range(1, count + 1)) if p]
    return papers if papers or count == 0 else None


def ask_one(q, default, input_fn=input, print_fn=print, finder=None):
    """Ask one question until the answer fits; Enter keeps `default` when there is one.

    `finder` (screen_detect, or None) reads the screens for the screens question; the caller
    passes the one it holds, so a stand-in put there is the one used.
    """
    if q["id"] in FRAMED_HELP:  # a notice: rule lines round it, its title in capitals
        title, *rest = q["why"].split("\n")
        print_fn("\n" + "\n".join([NOTICE_RULE, title.upper(), *rest, NOTICE_RULE]))
    else:
        print_fn(f"\n{q['why']}")
    if q["kind"] == "screens":
        return ask_screens(q, default, input_fn, print_fn, finder)
    if q["kind"] == "papers":
        return ask_papers(q, default, input_fn, print_fn)
    if q["kind"] == "leagues":
        for num, lg in enumerate(SPORTS_LEAGUES, 1):
            print_fn(f"  {num}. {lg['name']}")
    # Tell the person what they can type: the choices, or yes or no.
    options = ""
    if q["kind"] == "choice":
        options = " (" + " or ".join(q["choices"]) + ")"
    elif q["kind"] == "yesno":
        options = " (yes or no)"
    hint = options
    hint += f" [{plain_value(q, default)}]" if default not in (None, "", []) else ""
    hint += " (or skip)" if q["optional"] else ""
    while True:
        raw = input_fn(f"{q['prompt']}{hint}: ")
        if raw.strip() == "" and default not in (None, "", []):
            return default
        try:
            return check(q, raw)
        except BadAnswer as problem:
            print_fn(str(problem))


def read_answers(path):
    """Return the answers file's checked values, or an error message (never its contents)."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None, "The answers file cannot be read as JSON."
    if not isinstance(data, dict):
        return None, "The answers file must hold one JSON object."
    by_id = {q["id"]: q for q in QUESTIONS}
    checked = {}
    for qid, raw in data.items():
        if qid in SECRET_IDS:
            return None, f"Keys are never read from a file; remove '{qid}' and type it at setup."
        if qid in RETIRED_ANSWERS:
            continue  # a question Setup no longer asks: an older file still reads
        if qid not in by_id:
            return None, f"The answers file names an unknown question: '{qid}'."
        if by_id[qid].get("typed_only") and by_id[qid]["kind"] == "voicefile":
            return None, (f"'{qid}' is asked only when Setup is typed; put the recording and "
                          "its words in the app's voice\\personal-voice folder as sample.wav "
                          "and sample.txt instead.")
        if by_id[qid].get("typed_only"):
            return None, (f"'{qid}' is chosen by typing at setup; an answers file uses "
                          "cinema_mode, cinema_name, cinema_theater_url or cinema_theaters.")
        try:
            checked[qid] = check(by_id[qid], raw)
        except BadAnswer as problem:
            return None, f"Answer to '{qid}': {problem}"
    return checked, None
