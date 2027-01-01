"""The one check a feed from outside passes before it is read as XML."""

import xml.etree.ElementTree as ET


def refuse_entities(feed):
    """ValueError when a feed (text or bytes) declares entities, which can swell without limit
    when read."""
    if isinstance(feed, str):
        found = "<!ENTITY" in feed
    else:
        found = b"<!ENTITY" in feed.replace(b"\x00", b"")  # UTF-16 and UTF-32 pad with zeros
    if found:
        raise ValueError("a feed may not declare entities")


def read_xml(feed):
    """The root element of a feed (text or bytes), checked first.

    ValueError when it declares entities, ET.ParseError when it is not XML.
    """
    refuse_entities(feed)
    return ET.fromstring(feed)
