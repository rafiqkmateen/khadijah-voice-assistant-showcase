"""Masking of account identifiers in anything shown or spoken."""

import re


ACCOUNT_OPTION_RE = re.compile(r"[A-Z]{1,6}\d{6}[CP]\d{8}")  # option contract symbol, e.g. AAPL251219C00200000
ACCOUNT_LABEL_RE = re.compile(r"[A-Z]{2,10}\d{1,4}")  # all-caps label, e.g. NASDAQ100


def _mask_long_token(match):
    """Long letters-and-digits token: kept when it is an option symbol or an all-caps label, else masked."""
    token = match.group(0)
    if ACCOUNT_OPTION_RE.fullmatch(token) or ACCOUNT_LABEL_RE.fullmatch(token):
        return token
    return "account"


# (pattern, replacement) in order. The long-token rule skips a token that is part of a number with a
# decimal point or a comma (the lookbehind and lookahead on a digit plus "." or ",").
ACCOUNT_RULES = [
    (re.compile(p), r)
    for p, r in (
        # prefix rules first, so the prefix is masked together with the ellipsis and the digits after it
        (r"\b[A-Z]{8,}(?:…|\.{3})[A-Za-z0-9]*", "account"),
        (r"(?<=Webull )\S*?(?:…|\.{3})[A-Za-z0-9]*", "account"),
        (r"(?<=IBKR )\S*?(?:…|\.{3})[A-Za-z0-9]*", "account"),
        (r"(?:…|\.{3})[A-Za-z0-9]+(?:…|\.{3})?", "account"),
        (r"\b(?<!\d[.,])(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[A-Za-z])[A-Za-z0-9]{8,}\b(?![.,]\d)", _mask_long_token),
        (r"\b[A-Za-z]{1,3}\d{6,10}\b", "account"),
        # digits in groups, as on an account or card: 1234-5678-9012, 1234 5678 9012 3456, 123-4567-89012
        # (a date has two-digit groups, so it is never caught)
        (r"(?<![\d$.,])\d{4}(?:[ -]\d{4}){2,}(?![\d.,]*\d)", "account"),
        (r"(?<![\d$.,])\d{3,6}(?:-\d{3,6}){2,}(?![\d.,]*\d)", "account"),
    )
] + [
    # an all-digit number right after an account word: "Account 87654321", "Acct #87654321",
    # "Webull 87654321". A plain long number elsewhere is left alone, since a coin quantity can be
    # one; a money figure ($, a decimal point or a comma) is never caught.
    (
        re.compile(
            r"(?i)(\b(?:account|acct\.?|a/c|webull|ibkr)(?:\s*(?:no\.?|number|num|id|#))?"
            r"(?:\s+(?:is|ending\s+in|ends\s+in))?[\s:#(-]*)"
            r"(?:\d{3,6}(?:-\d{3,6})+|\d{5,})(?![\d.,]*\d)"
        ),
        r"\1account",
    ),
]


def mask_account_text(text):
    for rule, replacement in ACCOUNT_RULES:
        text = rule.sub(replacement, text)
    return text
