"""Names, words and ids from the settings made safe for the home page.

Setup's page cleans names by the same rule (settings_page/page/choices_text.py short_words),
as it can run before the app is there; a test keeps them equal.
"""

import re

# control characters, invisible and direction marks, and what could start or end HTML; the two
# joining marks (U+200C-D) stay between letters: emoji and some languages need them
_DROP = re.compile("[\x00-\x1f\x7f\u200b\u200e\u200f\u202a-\u202e\u2066-\u2069<>\"`]")
_ID = re.compile(r"[a-z0-9-]{1,60}")


def plain(text, most):
    """Return the text as one line of plain letters, at most `most` long; "" when it is no text."""
    if not isinstance(text, str):
        return ""
    return " ".join(_DROP.sub("", text).split())[:most].strip(" \u200c\u200d")


def is_id(text):
    """Return True for the id of a node, a section or a place: small letters, digits, dashes."""
    return isinstance(text, str) and _ID.fullmatch(text) is not None
