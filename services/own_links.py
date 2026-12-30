"""The person's own links on the home page: single links in a ready section, and whole sections.

Setup saves them in config.json as "own_nodes" {section id: [{"name", "url"}]} and "own_sections"
[{"name", "nodes": [{"name", "url"}]}]. They are cleaned here again, because the file can be edited
by hand: only http and https addresses are kept, and an entry of another shape is left out. An
address is cleaned first and checked after that, so a mark nobody can see never keeps a good link
off the page or brings a bad one onto it. The file itself is not changed.
"""

import re
import unicodedata

from util.plain_text import is_id, plain

NAME_MAX = 60  # letters kept of a link's name (Setup itself stops earlier)
SECTION_NAME_MAX = 40  # letters kept of a section's name (Setup itself stops earlier)
# the site, then the rest; a sign-in (name@) is refused
WEB_ADDRESS = re.compile(r"https?://([^\s/?#@]+)(?:[/?#]\S*)?", re.I)
# Control and direction marks, and all that Setup takes out (setup_basics.py no_hidden). Not a tab
# or a line end: the check refuses those; taking them out would join two addresses into one.
_MARKS = re.compile("[\x00-\x08\x0e-\x1b\x7f\u061c\u200b\u200e\u200f\u202a-\u202e\u2060"
                    "\u2066-\u2069\ufeff]")
_JOINERS = {"\u200c": "%E2%80%8C", "\u200d": "%E2%80%8D"}  # needed, so written as a browser does


def _address(raw):
    """Return a saved web address, cleaned and then checked; "" when it is none."""
    if not isinstance(raw, str):
        return ""
    url = _MARKS.sub("", raw)
    for joiner, written in _JOINERS.items():
        url = url.replace(joiner, written)
    url = url.strip()
    return url if WEB_ADDRESS.fullmatch(url) and plain(url, len(url)) == url else ""


def _seen(char):
    """Tell whether a person sees this character when it stands alone."""
    return (unicodedata.category(char) not in ("Cc", "Cf", "Mn", "Zl", "Zp", "Zs")
            and not unicodedata.name(char, "").endswith((" FILLER", "PATTERN BLANK")))


def _name(saved, most, url):
    """Return a saved name, cleaned; the address's site when nothing to see is left of it."""
    name = plain(saved, most)
    if url and isinstance(saved, str) and saved.strip() and not any(map(_seen, name)):
        name = plain(WEB_ADDRESS.match(url)[1], most)
    return name


def _links(raw):
    """Return the entries of a list that have a name and a web address, cleaned."""
    out = []
    for entry in raw if isinstance(raw, list) else []:
        url = _address(entry.get("url")) if isinstance(entry, dict) else ""
        name = _name(entry.get("name"), NAME_MAX, url) if url else ""
        if name:
            out.append({"name": name, "url": url})
    return out


def nodes(cfg):
    """Return the own links by ready section: {section id: [{"name", "url"}]}."""
    raw = cfg.get("own_nodes")
    out = {}
    for section, links in raw.items() if isinstance(raw, dict) else ():
        kept = _links(links)
        if is_id(section) and kept:
            out[section] = kept
    return out


def _own_sections(cfg):
    """Return each own section that is shown as [its saved name, its name on the page, its links].

    One without a link is not shown, so it takes no name from the others. A name that the
    cleaning changed gets a number when another section has it.
    """
    raw, found = cfg.get("own_sections"), []
    for section in raw if isinstance(raw, list) else []:
        kept = _links(section.get("nodes")) if isinstance(section, dict) else []
        name = _name(section.get("name"), SECTION_NAME_MAX, kept[0]["url"]) if kept else ""
        if name:
            found.append([section["name"], name, kept])
    taken = {name.casefold() for saved, name, _ in found if name == saved}
    given = {}  # the same saved name twice stays one name
    for section in found:
        saved, name, _ = section
        if name != saved:
            if (saved, name) not in given:
                given[saved, name] = _free(name, taken)
                taken.add(given[saved, name].casefold())
            section[1] = given[saved, name]
    return found


def _free(name, taken):
    """Return the name, with the first number behind it that makes it free when it is taken."""
    free, number = name, 1
    while free.casefold() in taken:
        number += 1
        free = f"{name[:SECTION_NAME_MAX - len(str(number)) - 1].rstrip()} {number}"
    return free


def sections(cfg):
    """Return the person's own sections: [{"name", "nodes": [{"name", "url"}]}]."""
    return [{"name": name, "nodes": kept} for _, name, kept in _own_sections(cfg)]


def section_names(cfg):
    """Return the name the page is told for each own section it shows, by its saved name."""
    return {saved: name for saved, name, _ in _own_sections(cfg)}
