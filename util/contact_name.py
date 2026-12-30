"""What of a typed WhatsApp contact name is saved (R-WA-10, services/whatsapp.py rename_contact)."""

import unicodedata

NAME_MAX = 40  # letters of a name that are kept
_SIGNS = " .'-_"  # the signs a name may hold
# Korean letters and Egyptian blanks that show nothing: no letters here
_FILLERS = "\u115f\u1160\u3164\uffa0\U00013441\U00013442"
_JOINERS = "\u200c\u200d\u034f"  # invisible, between two characters of one word: never saved
_VIRAMA = 9  # the combining class of the sign that ties a letter to the next one


def _shows(mark):
    """Whether a combining mark is an accent or a vowel sign. The ones that choose how a picture is
    drawn or frame a character show nothing of their own beside a letter."""
    if unicodedata.category(mark) not in ("Mn", "Mc"):  # Me: a frame, such as the one of a keycap
        return False
    name = unicodedata.name(mark, "")
    return not ("VARIATION SELECTOR" in name or name.startswith("KHMER VOWEL INHERENT"))


def clean_name(typed):
    """Return the name to save: letters and numbers of any script, the marks on its letters and a
    few signs, 40 at the most and no space at the ends. "" when no letter or number is in those.

    A mark is kept only right behind a letter or another kept mark: what follows a picture goes
    with the picture. A name that is too long ends with a whole letter, its marks included; only
    when that leaves no letter or number is it cut at 40 as it stands."""
    kept, on_letter = [], False
    for c in typed:
        if c in _JOINERS:
            continue
        letter = c.isalnum() and c not in _FILLERS
        on_letter = letter and c.isalpha() or on_letter and _shows(c)
        if letter or on_letter or c in _SIGNS:
            kept.append(c)
    name = "".join(kept).strip()
    end = min(len(name), NAME_MAX)
    while 0 < end < len(name) and (_shows(name[end])
                                   or unicodedata.combining(name[end - 1]) == _VIRAMA):
        end -= 1
    for cut in (name[:end].strip(), name[:NAME_MAX].strip()):
        if any(c.isalnum() for c in cut):
            return cut
    return ""
