"""Allow-list HTML cleaner for portfolio script output, plus failure detection and error notes."""

from html import escape as html_escape
from html.parser import HTMLParser
import logging
import re

from market.mask import mask_account_text
from settings import (
    MARKET_ERROR_MARKERS,
    MARKET_ERROR_NOTE_CHARS,
    MARKET_MAX_HTML_CHARS,
    MARKET_MAX_OUTPUT_CHARS,
    MARKET_MAX_RAW_CHARS,
    MARKET_MIN_OUTPUT_CHARS,
)
from util.logutil import warn_once

log = logging.getLogger("assistant")


MARKET_HTML_RE = re.compile(r"<\s*(?:table|div|html|body|h[1-4]|p|ul)\b", re.I)

MARKET_ALLOWED_TAGS = {
    "div",
    "span",
    "p",
    "br",
    "hr",
    "h1",
    "h2",
    "h3",
    "h4",
    "table",
    "thead",
    "tbody",
    "tfoot",
    "tr",
    "th",
    "td",
    "ul",
    "ol",
    "li",
    "strong",
    "b",
    "em",
    "i",
    "small",
    "code",
    "pre",
    "style",
}

MARKET_VOID_TAGS = {"br", "hr"}
MARKET_DROP_WITH_CONTENT = {"script", "iframe", "object", "form", "button", "svg", "video", "audio", "title"}
MARKET_DROP_VOID = {"link", "meta", "base", "input", "img", "embed"}  # no content, so only the tag goes
MARKET_BLOCK_TAGS = {"div", "p", "h1", "h2", "h3", "h4", "table", "tr", "li", "pre"}
MARKET_CSS_BAD = ("url(", "image-set(", "@import", "expression(", "javascript:")
MARKET_MAX_OPEN_TAGS = 200


def _css_strip_comments(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _css_is_bad(css):
    """True for CSS with a network, script or escape trick. Checked with comments and spaces removed."""
    flat = re.sub(r"\s+", "", _css_strip_comments(css).lower())
    return any(bad in flat for bad in MARKET_CSS_BAD) or "\\" in flat or "<" in flat


def _css_clean_rules(css):
    """A style element's rules, minus any rule that is bad."""
    kept = []
    for chunk in _css_strip_comments(css).split("}"):
        if "{" in chunk and not _css_is_bad(chunk):
            kept.append(chunk.strip() + "}")
    return "\n".join(kept)


class _MarketSanitizer(HTMLParser):
    """Allow-list HTML cleaner. Text nodes are masked with mask_account_text; tags, attributes and style
    elements never are. self.out is the cleaned HTML, self.plain the unmasked text for the fallback."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.plain = []
        self.open = []
        self.skip_tag = None
        self.skip_depth = 0
        self.in_style = False

    def handle_starttag(self, tag, attrs):
        if self.skip_tag:
            if tag == self.skip_tag:
                self.skip_depth += 1
            return
        if tag in MARKET_DROP_WITH_CONTENT:
            self.skip_tag, self.skip_depth = tag, 1
            return
        if tag in MARKET_DROP_VOID or tag not in MARKET_ALLOWED_TAGS:
            return  # the tag goes, its text stays
        if tag == "style":
            self.in_style = True
            self.out.append("<style>")
            return
        attr_text = ""
        for name, value in attrs:
            if name not in ("class", "colspan", "rowspan", "style") or value is None:
                continue
            value = value.strip()
            if name == "style":
                value = _css_strip_comments(value)
                if _css_is_bad(value):
                    continue
            elif name == "class":
                if not re.fullmatch(r"[A-Za-z0-9_ \-]{1,100}", value):
                    continue
            elif not re.fullmatch(r"\d{1,3}", value):
                continue
            attr_text += f' {name}="{html_escape(value, quote=True)}"'
        if tag in MARKET_VOID_TAGS:
            self.out.append(f"<{tag}>")
            self.plain.append("\n")
        elif len(self.open) < MARKET_MAX_OPEN_TAGS:
            self.open.append(tag)
            self.out.append(f"<{tag}{attr_text}>")

    def handle_endtag(self, tag):
        if self.skip_tag:
            if tag == self.skip_tag:
                self.skip_depth -= 1
                if self.skip_depth == 0:
                    self.skip_tag = None
            return
        if tag == "style":
            if self.in_style:
                self.in_style = False
                self.out.append("</style>")
            return
        if tag in self.open:
            while self.open:
                self._close_top()
                if self.out[-1] == f"</{tag}>":
                    break

    def _close_top(self):
        tag = self.open.pop()
        self.out.append(f"</{tag}>")
        if tag in MARKET_BLOCK_TAGS:
            self.plain.append("\n")
        elif tag in ("td", "th"):
            self.plain.append("  ")

    def handle_data(self, data):
        if self.skip_tag:
            return
        if self.in_style:
            self.out.append(_css_clean_rules(data))
            return
        self.plain.append(data)
        self.out.append(html_escape(mask_account_text(data), quote=False))

    def finish(self):
        self.close()
        if self.in_style:
            self.in_style = False
            self.out.append("</style>")
        while self.open:
            self._close_top()


def clean_market_output(raw):
    """Script output without control characters and '[Assistant]' progress lines."""
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", raw)[:MARKET_MAX_RAW_CHARS]
    return "\n".join(line for line in text.split("\n") if not line.lstrip().startswith("[Assistant]")).strip()


def market_output_failure(cleaned):
    """(failed, first_line). Failed: too short, first non-empty line starts with an error marker, or no digits.
    Tags are ignored for the marker and digit checks so an HTML error page can't pass on '<h1>'."""
    visible = re.sub(r"<[^>]*>", " ", cleaned)
    first_line = next((ln.strip() for ln in visible.split("\n") if ln.strip()), "")
    failed = (
        len(cleaned) < MARKET_MIN_OUTPUT_CHARS
        or first_line.lower().startswith(MARKET_ERROR_MARKERS)
        or not any(ch.isdigit() for ch in visible)
    )
    return failed, first_line


def build_market_error_html(first_line):
    """Small error note for the report panel: first output line (masked, capped) plus a hint, as escaped text."""
    first_line = mask_account_text(first_line)[:MARKET_ERROR_NOTE_CHARS].strip()
    hint = "If this keeps happening, the site may need you to sign in again."
    note = (first_line + "\n\n" if first_line else "") + hint
    return f"<pre>{html_escape(note, quote=False)}</pre>"


def market_report_or_error(raw):
    """(html, ok): the cleaned report, or the error card when the output looks like a failure (never cached)."""
    failed, first_line = market_output_failure(clean_market_output(raw))
    report_html = "" if failed else build_market_report_html(raw)
    if report_html:
        return report_html, True
    return build_market_error_html(first_line), False


def build_market_report_html(raw):
    """Untrusted script output to the HTML shown in the sandboxed report panel, or "" if nothing is left.
    '[Assistant]' log lines are dropped. HTML is sanitized (text nodes masked); anything else, or HTML that
    is too large or empty after cleaning, becomes masked, escaped plain text in a <pre>."""
    text = clean_market_output(raw)
    if not text:
        return ""
    plain = text
    if MARKET_HTML_RE.search(text):
        try:
            cleaner = _MarketSanitizer()
            cleaner.feed(text)
            cleaner.finish()
            cleaned = "".join(cleaner.out).strip()
            plain = "".join(cleaner.plain)
            if plain.strip() and len(cleaned) <= MARKET_MAX_HTML_CHARS:
                return cleaned
        except Exception as e:  # untrusted script output: whatever the parser trips on, fall back to plain text
            warn_once(log, "market report sanitizer", e)
            plain = re.sub(r"<[^>]*>", " ", text)
    plain = re.sub(r"\n{3,}", "\n\n", "\n".join(line.rstrip() for line in plain.split("\n"))).strip()
    plain = mask_account_text(plain)[:MARKET_MAX_OUTPUT_CHARS].strip()
    return f"<pre>{html_escape(plain, quote=False)}</pre>" if plain else ""
