"""The one web read the lookups share: an http(s) address in, its bytes out.

The city lookup, a newspaper's page, the cinema search and the city finders all read through
fetch, looked up here when called, so one stand-in put on this module stops them all.
"""

import re
import urllib.parse
import urllib.request

FETCH_TIMEOUT = 8  # seconds for one lookup or one newspaper page
NEWSPAPER_SEARCH_TIMEOUT = 60  # seconds for the Wikidata newspaper search (33 seen live)
FETCH_MAX_BYTES = 2_000_000
USER_AGENT = "PersonalAssistantSetup/1.0"


def fetch(url, timeout=FETCH_TIMEOUT):
    """Return the bytes at an http(s) address (the city lookup and newspaper pages use it)."""
    if not re.match(r"^https?://", url):
        raise ValueError("only web addresses are read")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as answer:  # noqa: S310 - http(s) only
        return answer.read(FETCH_MAX_BYTES)


def finder_fetch(url):
    """Fetch for the city finders: the Wikidata newspaper search gets NEWSPAPER_SEARCH_TIMEOUT.

    A big city's search took 33 seconds live; every other address keeps FETCH_TIMEOUT.
    """
    slow = (urllib.parse.urlsplit(url).hostname or "").lower() == "query.wikidata.org"
    return fetch(url, timeout=NEWSPAPER_SEARCH_TIMEOUT if slow else FETCH_TIMEOUT)
