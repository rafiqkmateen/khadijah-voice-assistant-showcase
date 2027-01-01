"""The small helpers every part of Setup shares (first_run.py's helpers, split by job).

Hidden characters, the answer that does not fit, a number or a web address checked, a
saved value shown in words, dotted keys of the settings, and the settings file itself.
This file imports no other part of Setup.
"""

import json
import math
import os
import re

YES = {"y", "yes"}
NO = {"n", "no"}


# Hidden direction and zero-width characters (U+200B, U+200E-F, U+202A-E, U+2060, U+2066-9,
# U+061C, U+FEFF): pasted or looked-up text can carry them, and they flip or hide words on a
# card, so every typed answer and looked-up name loses them. The zero-width joiners U+200C-D
# are kept: some scripts and emoji need them.
_HIDDEN = re.compile("[؜​‎‏‪-‮⁠⁦-⁩﻿]")


def no_hidden(text):
    """Return the text without hidden direction or zero-width characters."""
    return _HIDDEN.sub("", text)


def typed_plain(input_fn):
    """Wrap an input function so every typed line loses its hidden characters."""
    def ask_plain(prompt=""):
        return no_hidden(str(input_fn(prompt)))
    return ask_plain


class BadAnswer(ValueError):
    """An answer that does not fit its question."""


def check_number(raw, low, high, whole=False):
    """Return raw as a number from low to high (a whole number when asked), or raise BadAnswer."""
    try:
        number = float(raw)
    except (TypeError, ValueError):
        raise BadAnswer("Please type a number.") from None
    except OverflowError:  # a whole number too large for a float is in no range
        number = math.inf
    if isinstance(raw, bool) or not low <= number <= high:
        raise BadAnswer(f"Please type a number from {low:g} to {high:g}.")
    if whole:
        if number != int(number):
            raise BadAnswer("Please type a whole number.")
        return int(number)
    return number


def finite_number(value):
    """Return value when it is a finite number, else None (true, a text, NaN, 1e999 are none)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        return value if math.isfinite(value) else None
    except OverflowError:  # a whole number too large for a float
        return None


def on_globe(latitude, longitude):
    """Return (latitude, longitude) as numbers when they are a place on the globe, else None."""
    lat, lon = finite_number(latitude), finite_number(longitude)
    if lat is None or lon is None or abs(lat) > 90 or abs(lon) > 180:
        return None
    return float(lat), float(lon)


def web_address(raw):
    """Return an http(s) web address, or raise BadAnswer."""
    text = no_hidden(str(raw)).strip()
    if not re.match(r"^https?://[^\s/]+\.[^\s/]+", text) or any(c.isspace() for c in text):
        raise BadAnswer("Please type a web address starting with https://")
    return text


def show_value(value):
    """Return a saved value in words: yes or no, a list's names, or key=value pairs."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return ", ".join((v.get("label") or v.get("name") or "?") if isinstance(v, dict)
                         else str(v) for v in value)
    if isinstance(value, dict):
        return ", ".join(f"{k}={v}" for k, v in value.items())
    return str(value)


def plain_value(q, value):
    """Return a saved value in the words the person types ("omni" is typed as "local")."""
    shown = q.get("shown", {})  # what a saved value means, when no listed choice says it
    if isinstance(value, str) and value in shown:
        return shown[value]
    for plain, stored in q.get("values", {}).items():
        if value == stored:
            return plain
    return show_value(value)


def print_list(print_fn, title, items):
    """Print a title and one item per line, or 'title: nothing'."""
    if not items:
        print_fn(f"{title}: nothing")
        return
    print_fn(f"{title}:")
    for item in items:
        print_fn(f"  - {item}")


def get_dotted(cfg, dotted):
    """Return the value at a dotted config.json key, or None when it is not there."""
    node = cfg
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def put_dotted(cfg, dotted, value):
    """Set the value at a dotted config.json key, making the objects on the way."""
    parts = dotted.split(".")
    node = cfg
    for part in parts[:-1]:
        if not isinstance(node.get(part), dict):
            node[part] = {}
        node = node[part]
    node[parts[-1]] = value


def drop_dotted(cfg, dotted):
    """Remove one dotted config.json key when it is there."""
    *parents, last = dotted.split(".")
    node = cfg
    for part in parents:
        node = node.get(part) if isinstance(node, dict) else None
    if isinstance(node, dict):
        node.pop(last, None)


def load_json(path, fallback):
    """Return the JSON file's content, or `fallback` when there is no such file."""
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    return fallback


def tasks_file(folder):
    """Leave an empty Tasks.md in an existing tasks folder that has none (R-INS-42).

    A fresh install's app otherwise logs that it could not read the file. One already there is
    never opened or changed, and a folder that does not exist is not made here.
    """
    if not (isinstance(folder, str) and folder.strip() and os.path.isdir(folder)):
        return
    try:
        with open(os.path.join(folder, "Tasks.md"), "x", encoding="utf-8"):
            pass  # "x": made only when missing, so an existing list is never touched
    except OSError:  # already there, or the folder refuses: the app copes as before
        pass


def write_json(path, data):
    """Write the JSON file whole (a temporary file first), making its folder."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)
