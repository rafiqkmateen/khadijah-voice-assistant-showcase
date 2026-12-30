"""Reading model responses."""


def response_text(resp):
    """Join only the text blocks; thinking blocks are never read, spoken or shown."""
    return "".join(b.text for b in resp.content if b.type == "text").strip()
