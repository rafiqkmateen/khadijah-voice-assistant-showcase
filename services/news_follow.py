"""Writes the Google News follow file from the setup answers in config.json (the google_news key).

The Google News card reads data/google-news-follow.json (settings.GOOGLE_NEWS_FOLLOW_FILE) on every request. That file is
not shipped, so it is made here from the config the setup saved: google_news_follow_from_config(cfg). It writes the file
only when it is missing, unreadable, or was made from different answers; a file the person edited by hand is kept as long
as the answers in config.json have not changed. Entries without an id are allowed: the card finds them with a name search.

Standard library only. Never raises: any problem gives False and the card simply shows an empty Following page."""

import hashlib
import json
import logging
import os
import re
import tempfile

log = logging.getLogger("assistant.news_follow")

FOLLOW_MAX = 50  # entries kept per list
NAME_MAX = 60
QUERY_MAX = 100
_ID_RE = re.compile(r"^[A-Za-z0-9_-]{10,120}$")
_SITE_RE = re.compile(r"^(?=.{3,100}$)([a-z0-9-]+\.)+[a-z]{2,}$")
_HOW = (
    "The Google News card's Following page and its 'From your topics' tab. Made from the answers in config.json; "
    "to follow something else, edit it here or run the setup again. A topic needs a name, and an id from "
    "news.google.com/topics/<id> if you have one; without an id the name is searched. The file is read on every request."
)


def _name(value):
    return " ".join(str(value or "").split())[:NAME_MAX]


def clean_topics(raw):
    """[{name} or {name, id}]: bad entries skipped, id left out when it is not a valid one."""
    out = []
    for item in raw if isinstance(raw, list) else []:
        name = _name(item.get("name")) if isinstance(item, dict) else ""
        if not name:
            continue
        entry = {"name": name}
        topic_id = str(item.get("id") or "").strip()
        if _ID_RE.match(topic_id):
            entry["id"] = topic_id
        out.append(entry)
    return out[:FOLLOW_MAX]


def clean_sources(raw):
    """[{name, site}]: an entry without a valid domain is skipped; the name defaults to the domain."""
    out = []
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        site = str(item.get("site") or "").strip().lower()
        if _SITE_RE.match(site):
            out.append({"name": _name(item.get("name")) or site, "site": site})
    return out[:FOLLOW_MAX]


def clean_searches(raw):
    out = []
    for item in raw if isinstance(raw, list) else []:
        text = " ".join(item.split())[:QUERY_MAX] if isinstance(item, str) else ""
        if text:
            out.append(text)
    return out[:FOLLOW_MAX]


def cleaned_block(block):
    """The four lists of a google_news block, checked entry by entry."""
    block = block if isinstance(block, dict) else {}
    return {
        "topics": clean_topics(block.get("topics")),
        "local": clean_topics(block.get("local")),
        "sources": clean_sources(block.get("sources")),
        "searches": clean_searches(block.get("searches")),
    }


def seed_of(lists):
    text = json.dumps(lists, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _write_atomic(path, text):
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix="google-news-follow.", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp_path, path)
    except BaseException:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def google_news_follow_from_config(cfg):
    """Writes settings.GOOGLE_NEWS_FOLLOW_FILE from cfg["google_news"]. True only when the file was written; False when
    the feature is off, there is nothing to follow, the file is already current, or anything went wrong. Never raises."""
    try:
        import settings

        block = cfg.get("google_news") if isinstance(cfg, dict) else None
        if not isinstance(block, dict) or block.get("enabled") is not True:
            return False
        lists = cleaned_block(block)
        if not any(lists.values()):
            return False
        seed = seed_of(lists)
        path = settings.GOOGLE_NEWS_FOLLOW_FILE
        try:
            with open(path, "r", encoding="utf-8-sig") as fh:
                current = json.load(fh)
            if isinstance(current, dict) and current.get("_seed") == seed:
                return False
        except (OSError, ValueError):
            pass  # missing or broken: written below
        text = json.dumps({"_how": _HOW, "_seed": seed, **lists}, indent=1, ensure_ascii=False) + "\n"
        _write_atomic(path, text)
        return True
    except Exception as exc:  # the promise is "never raises": the card just shows an empty Following page
        log.warning("Could not write the Google News follow file (%s)", type(exc).__name__)
        return False
