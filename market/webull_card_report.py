"""
Real, read-only Webull OpenAPI data for the Webull Main / Webull Crypto graph cards.
07-OCT-26: replaces the Playwright/claude.ai-chat-automation path that claude_market_query.py
used for these two accounts (Guide section 5.10).

READ-ONLY ONLY, STANDING REQUIREMENT: this file must never call anything that places, modifies,
or cancels an order. The rest of the file is handed ReadOnlyAccounts, a wrapper that exposes only
get_account_list / get_account_balance / get_account_position / get_order_history (a read of past orders),
so a call that places, changes or cancels an order cannot be made from here. Informational purposes only.

Account split: Webull's get_account_list() returns an "account_class" field -- "CRYPTO" for the
crypto account, something else (observed: "INDIVIDUAL_CASH") for the stock account. Confirmed
against real account data 07-OCT-26 (see results.txt from that session's diagnostic run) rather
than assumed.

Usable two ways:
  - As a script: `py -3.12 webull_card_report.py <timeframe> --account stock|crypto|all`
    ("all", or no --account, adds up every Webull account and says that Interactive Brokers is left out;
    timeframe is accepted for call-signature compatibility with claude_market_query.py /
    server.py's run_market_script, but isn't used -- this is always a live snapshot.)
  - As a module: `from webull_card_report import build_result` -- used by
    claude_market_query.py's own combined "all" check to fold real Webull data in alongside
    its Playwright-sourced IBKR card.
"""

import sys
import io
import os
import contextlib
import logging
import json
import re
import socket
import threading
import time
import traceback
import urllib.parse
import urllib.request
from datetime import date, datetime
from html import escape

# This file is run as its own subprocess (market/runner.py), not imported, so Python only ever puts this file's own
# folder (market\) on its import path -- never the install folder, so `util.config_loader` could not be found on its
# own. The install folder is added here so the script finds util\ however and from wherever it is run.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from webull.core.client import ApiClient  # noqa: E402
from webull.trade.request.v2.get_order_history_request import OrderHistoryRequest  # noqa: E402
from webull.trade.trade_client import TradeClient  # noqa: E402
from util.config_loader import load_config  # noqa: E402

STRONG, WEAK, CRITICAL = 10.0, -10.0, -35.0  # tier cutoffs, in percent (matches webull_report.py)
EXPIRY_FLAG_DAYS = 7

TITLES = {"stock": "Webull Main", "crypto": "Webull Crypto"}

_client = None
_trade = None
_trade_lock = threading.Lock()


class ReadOnlyAccounts:
    """The only Webull handle the rest of this file gets: the four reads and nothing else.
    It keeps the SDK's account object private and has no __getattr__, so no order method and no
    other SDK method is an attribute of it. Each method returns the SDK's response untouched."""

    __slots__ = ("_account", "_client")

    def __init__(self, trade_client):
        self._account = trade_client.account_v2
        self._client = trade_client.account_v2.client  # the signed web client, used for one GET request below

    def get_account_list(self):
        return self._account.get_account_list()

    def get_account_balance(self, account_id):
        return self._account.get_account_balance(account_id)

    def get_account_position(self, account_id):
        return self._account.get_account_position(account_id)

    def get_order_history(
        self,
        account_id,
        start_date=None,
        end_date=None,
        page_size=None,
        last_client_order_id=None,
        last_order_id=None,
    ):
        """Read one page of past orders: one GET request of the SDK's history request class, nothing that orders."""
        request = OrderHistoryRequest()
        request.set_account_id(account_id)
        if page_size:
            request.set_page_size(page_size)
        if last_client_order_id:
            request.set_last_client_order_id(last_client_order_id)
        if last_order_id:
            request.set_last_order_id(last_order_id)
        if start_date:
            request.set_start_date(start_date)
        if end_date:
            request.set_end_date(end_date)
        return self._client.get_response(request)


# The library writes its access token into its info lines ("init_token finished. token:..."); R-SAF-07.
_TOKEN_IN_LINE = re.compile(r"""(token['"]?\s*[:=]\s*['"]?)[^\s,;'"]+""", re.IGNORECASE)


def _traceback_without_messages(exc):
    """A logged error's traceback with every exception's own text left out: only its type and where it was raised.
    An error's text can hold the bare access token (a bad token file line), which no pattern can pick out."""
    chain, seen = [], set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        chain.append(exc)
        exc = exc.__cause__ if exc.__cause__ is not None else (None if exc.__suppress_context__ else exc.__context__)
    parts = []
    for later, e in zip([None] + chain[::-1][1:], chain[::-1]):
        if later is not None:  # `e` comes after the one before it in the printout
            parts.append("\nThe above exception was the direct cause of the following exception:\n\n" if later.__cause__ is not None
                         else "\nDuring handling of the above exception, another exception occurred:\n\n")
        parts.append("Traceback (most recent call last):\n")
        parts.extend(traceback.format_tb(e.__traceback__))
        parts.append(f"{type(e).__module__}.{type(e).__qualname__}: [message hidden]\n")
    return "".join(parts).rstrip("\n")


class _HideSecrets(logging.Filter):
    """Rewrites each line of the Webull library before it is written, so no token, app key or app secret reaches its log
    file or the screen (R-SAF-07). The record itself is changed, so every later handler gets the clean line too. A
    logged error's traceback is written here too, without the errors' own text, so the formatter never writes it."""

    def __init__(self, secrets=()):
        super().__init__()
        self._secrets = [s for s in secrets if s]

    def _clean(self, text):
        for secret in self._secrets:
            text = text.replace(secret, "[hidden]")
        return _TOKEN_IN_LINE.sub(r"\1[hidden]", text)

    def filter(self, record):
        record.msg, record.args = self._clean(record.getMessage()), None
        if record.exc_info and record.exc_info[1] is not None:
            record.exc_text, record.exc_info = self._clean(_traceback_without_messages(record.exc_info[1])), None
        elif record.exc_text:
            record.exc_text = self._clean(record.exc_text)
        if record.stack_info:
            record.stack_info = self._clean(record.stack_info)
        return True


def _log_into_logs(client, folder=None, secrets=()):
    """Set both of the library's loggers ourselves, the file one in the logs folder, so it never falls back to writing
    webull_trade_sdk.log into whatever folder the process started in (CL-054). Same format and stream as its own default.
    Every line is cleaned of the access token and of `secrets` (the app key and secret) first."""
    if folder is None:
        folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
    os.makedirs(folder, exist_ok=True)
    fmt = "%(thread)d %(asctime)s %(name)s %(levelname)s %(message)s"
    library = logging.getLogger("webull.core")
    before = len(library.handlers)
    client.set_stream_logger(stream=sys.stdout, format_string=fmt)
    client.set_file_logger(path=os.path.join(folder, "webull_trade_sdk.log"), log_level=logging.INFO, format_string=fmt)
    hide = _HideSecrets(secrets)
    for handler in library.handlers[before:]:
        handler.addFilter(hide)


WEBULL_HOST = "api.webull.com"
# Cloudflare's encrypted lookup, reached by its numeric address so it needs no lookup of its own. Its certificate
# names that address, so the connection is checked, not just encrypted.
DOH_URL = "https://1.1.1.1/dns-query"
DOH_SECONDS = 5


def _doh_lookup(host):
    """Ask the encrypted name server for a host's IPv4 addresses. Returns [] on any failure."""
    url = f"{DOH_URL}?name={urllib.parse.quote(host)}&type=A"
    request = urllib.request.Request(url, headers={"accept": "application/dns-json"})
    try:
        with urllib.request.urlopen(request, timeout=DOH_SECONDS) as reply:
            answer = json.loads(reply.read()).get("Answer") or []
    except (OSError, ValueError):
        # boundary: network, TLS and bad-answer errors all mean the same thing here, no address
        return []
    return [a["data"] for a in answer if a.get("type") == 1 and a.get("data")]


def _with_encrypted_fallback(real_getaddrinfo):
    """Wrap the system lookup: when the router's lookup fails for Webull only, use the encrypted lookup.
    The connection still goes to the Webull host name for its certificate check; only the address comes from here."""

    def lookup(host, *args, **kwargs):
        try:
            return real_getaddrinfo(host, *args, **kwargs)
        except socket.gaierror:
            if host != WEBULL_HOST:
                raise
            for address in _doh_lookup(host):
                return real_getaddrinfo(address, *args, **kwargs)
            raise

    return lookup


def _get_trade():
    """Returns the ReadOnlyAccounts wrapper, built once per process.
    07-OCT-26: confirmed live that the webull SDK's token/init logging goes to stdout (not
    stderr) -- without suppressing it, those log lines would land in server.py's captured
    output and show up inside the actual card. Client/token setup is a one-time cost per
    process (confirmed: no further log lines on later calls), so only this block needs
    suppressing -- everything this module itself prints stays on the real stdout."""
    global _client, _trade
    # 09-OCT-26: the Webull Main and Webull Crypto cards run in two threads at the same moment. redirect_stdout swaps the
    # whole process's sys.stdout, so two overlapping swaps could leave it stuck on the throwaway buffer: the script then
    # printed its report into nothing (exit 0, empty output, the red 'check the debug Chrome window' card). One at a time.
    with _trade_lock:
        if _trade is None:
            if not getattr(socket.getaddrinfo, "_khadijah_fallback", False):
                socket.getaddrinfo = _with_encrypted_fallback(socket.getaddrinfo)
                socket.getaddrinfo._khadijah_fallback = True
            cfg = load_config()
            with contextlib.redirect_stdout(io.StringIO()):
                _client = ApiClient(cfg["webull_app_key"], cfg["webull_app_secret"], "us")
                _client.add_endpoint("us", "api.webull.com")
                _log_into_logs(_client, secrets=(cfg["webull_app_key"], cfg["webull_app_secret"]))
                _trade = ReadOnlyAccounts(TradeClient(_client))
    return _trade


def num(x):
    try:
        return float(str(x).replace(",", "").replace("$", "").replace("%", ""))
    except (ValueError, TypeError):
        return None


def money(x):
    v = num(x)
    if v is None:
        return "-"
    return ("-$" if v < 0 else "$") + format(abs(v), ",.2f")


def pct_txt(v):
    return "-" if v is None else format(v, "+.1f") + "%"


def parse_day(s):
    s = str(s or "").strip()[:10]
    for f in ("%Y-%m-%d", "%Y%m%d", "%m/%d/%Y", "%m-%d-%Y"):
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def describe(p):
    """Return (description, days_to_expiry or None)."""
    sym = str(p.get("symbol", "?"))
    legs = p.get("legs") or []
    if not legs:
        return sym, None
    if len(legs) > 1:
        days = None
        for lg in legs:
            d = parse_day(lg.get("option_expire_date"))
            if d is not None:
                dd = (d - date.today()).days
                days = dd if days is None else min(days, dd)
        return "%s %s (%d legs)" % (sym, p.get("option_strategy") or "strategy", len(legs)), days
    lg = legs[0]
    d = parse_day(lg.get("option_expire_date"))
    days = (d - date.today()).days if d is not None else None
    kind = str(lg.get("option_type") or "?")[:1].upper()
    strike = lg.get("option_exercise_price")
    exp = d.strftime("%m/%d/%y") if d is not None else str(lg.get("option_expire_date") or "?")
    return "%s %s%s %s" % (sym, strike, kind, exp), days


def row(p):
    desc, days = describe(p)
    mv, pl, cost = num(p.get("market_value")), num(p.get("unrealized_profit_loss")), num(p.get("cost"))
    basis = (mv - pl) if (mv is not None and pl is not None) else cost
    pct = (pl / abs(basis) * 100.0) if (pl is not None and basis) else None
    return {"desc": desc, "qty": str(p.get("quantity", "?")), "mv": mv, "pl": pl, "pct": pct, "days": days}


def tier(r):
    if r["pct"] is None:
        return "No data"
    if r["pct"] >= STRONG:
        return "Strong"
    if r["pct"] >= WEAK:
        return "Holding"
    if r["pct"] >= CRITICAL:
        return "Weak"
    return "Critical"


def _accounts_for(filter_kind):
    trade = _get_trade()
    r = trade.get_account_list()
    if r.status_code != 200:
        raise RuntimeError(f"get_account_list status {r.status_code}")
    accounts = r.json()
    if not isinstance(accounts, list):
        raise RuntimeError("get_account_list did not return a list")
    if filter_kind == "crypto":
        return [a for a in accounts if a.get("account_class") == "CRYPTO"]
    if filter_kind == "stock":
        return [a for a in accounts if a.get("account_class") != "CRYPTO"]
    return accounts


def _balance_table_html(bal):
    a = (bal.get("account_currency_assets") or [{}])[0]
    pairs = [
        ("Net liquidation", bal.get("total_net_liquidation_value", a.get("net_liquidation_value"))),
        ("Market value", bal.get("total_market_value", a.get("market_value"))),
        ("Cash", bal.get("total_cash_balance", a.get("cash_balance"))),
        ("Buying power", a.get("buying_power")),
        ("Option buying power", a.get("option_buying_power")),
        ("Unrealized P/L", bal.get("total_unrealized_profit_loss", a.get("unrealized_profit_loss"))),
        ("Day P/L", bal.get("total_day_profit_loss", a.get("day_profit_loss"))),
    ]
    rows = [
        f'<tr><td>{escape(k)}</td><td style="text-align:right;">{escape(money(v))}</td></tr>'
        for k, v in pairs
        if v is not None
    ]
    return f"<table>{''.join(rows)}</table>" if rows else ""


def _positions_html(positions):
    rows_data = [row(p) for p in positions]
    out = []
    for t in ("Strong", "Holding", "Weak", "Critical", "No data"):
        grp = [r for r in rows_data if tier(r) == t]
        if not grp:
            continue
        grp.sort(key=lambda r: (r["pct"] is None, -(r["pct"] or 0)))
        out.append(f'<div style="margin-top:8px;font-weight:600;color:#8e8e93;">{escape(t.upper())} ({len(grp)})</div>')
        out.append(
            "<table><tr><th>Position</th><th>Qty</th><th>Value</th><th>P/L</th><th>P/L %</th><th>Expiry</th></tr>"
        )
        for r in grp:
            flag = ""
            if r["days"] is not None:
                flag = "%dd left" % r["days"]
                if r["days"] <= EXPIRY_FLAG_DAYS:
                    flag += " ← EXPIRING"
            out.append(
                '<tr><td>{}</td><td>{}</td><td style="text-align:right;">{}</td>'
                '<td style="text-align:right;">{}</td><td style="text-align:right;">{}</td><td>{}</td></tr>'.format(
                    escape(r["desc"][:40]),
                    escape(r["qty"][:10]),
                    escape(money(r["mv"])),
                    escape(money(r["pl"])),
                    escape(pct_txt(r["pct"])),
                    escape(flag),
                )
            )
        out.append("</table>")
    return "".join(out)


LOOKUP_RETRY_SECONDS = 3
LOOKUP_REASON = "could not reach Webull, the laptop's internet name lookup failed (try again in a minute)"


def _is_lookup_failure(exc):
    """True when the error text says the laptop could not look up Webull's address."""
    text = str(exc)
    return "NameResolutionError" in text or "getaddrinfo failed" in text


def build_result(filter_kind):
    """Returns {'html':..., 'reason':...} -- same shape claude_market_query.py's broker_card()
    expects. Never raises: any failure comes back as an empty html + a reason string."""
    try:
        try:
            accounts = _accounts_for(filter_kind)
        except Exception as first:
            # A failed name lookup is the laptop's network blinking (seen 2026-11-11, gone a minute later): try once more.
            if not _is_lookup_failure(first):
                raise
            time.sleep(LOOKUP_RETRY_SECONDS)
            accounts = _accounts_for(filter_kind)
    except Exception as exc:
        # boundary: the SDK's own error classes are not pinned here, and a card must always come back
        if _is_lookup_failure(exc):
            return {"html": "", "reason": LOOKUP_REASON}
        return {"html": "", "reason": f"Webull API error ({type(exc).__name__})"}
    if not accounts:
        return {"html": "", "reason": "no matching Webull account found"}

    trade = _get_trade()
    parts, problems = [], []
    for a in accounts:
        aid = a.get("account_id")
        label = a.get("account_label") or a.get("account_class") or "Account"
        # A failed call must not read as an empty account: it is named in the card's "Partial data" note instead.
        try:
            rb = trade.get_account_balance(aid)
            bal = rb.json() if rb.status_code == 200 and isinstance(rb.json(), dict) else {}
            if not bal:
                problems.append(f"balance unavailable for {label}")
        except Exception as exc:  # boundary: see above
            bal = {}
            problems.append(f"balance unavailable for {label} ({type(exc).__name__})")
        positions_ok = True
        try:
            rp = trade.get_account_position(aid)
            pos = rp.json() if rp.status_code == 200 else None
            if not isinstance(pos, list):
                pos, positions_ok = [], False
                problems.append(f"positions unavailable for {label}")
        except Exception as exc:  # boundary: see above
            pos, positions_ok = [], False
            problems.append(f"positions unavailable for {label} ({type(exc).__name__})")

        body = _balance_table_html(bal)
        if pos:
            body += _positions_html(pos)
        elif positions_ok:
            body += '<div style="color:#8e8e93;margin-top:6px;">No positions.</div>'
        parts.append(
            f'<div style="margin-bottom:10px;"><div style="font-weight:600;color:#e5e5ea;margin-bottom:4px;">'
            f"{escape(label)}</div>{body}</div>"
        )

    return {"html": "".join(parts), "reason": "; ".join(problems)}


def broker_card(title, result):
    """Same contract/markup as claude_market_query.py's broker_card() so both scripts' cards
    look identical in the frontend's sandboxed report panel."""
    html, reason = result["html"], result["reason"]
    if html:
        note = f'<div class="jv-note">Partial data: {escape(reason)}</div>' if reason else ""
        return f'<div class="jv-card"><div class="jv-title">{escape(title)}</div>{note}<div class="jv-body">{html}</div></div>'
    return (
        f'<div class="jv-card jv-down"><div class="jv-title">{escape(title)}</div>'
        f'<div class="jv-body">{escape(title)} data unavailable: {escape(reason or "no data")}.</div></div>'
    )


JV_STYLE = """<style>
    .jv-heading { font-size:16px; margin-bottom:12px; color:#e0e0e0; font-weight:600; }
    .jv-card { background:#121212; border-radius:8px; padding:12px; margin-bottom:12px; }
    .jv-down { border-left:4px solid #ff453a; }
    .jv-title { font-size:13px; font-weight:600; color:#8e8e93; margin-bottom:8px; }
    .jv-note { font-size:11px; color:#ff9f0a; margin-bottom:6px; }
    .jv-body { font-size:13px; line-height:1.45; color:#e5e5ea; }
    .jv-down .jv-body { color:#ff453a; }
    .jv table { width:100%; border-collapse:collapse; font-size:12px; }
    .jv th { text-align:left; padding:6px; color:#8e8e93; font-weight:500; border-bottom:1px solid #2c2c2e; }
    .jv td { padding:6px; border-bottom:1px solid #1c1c1e; color:#e5e5ea; }
</style>"""


def _report(what, body):
    """Return one report's whole HTML: the frame, its heading and the cards in it."""
    return f"""<div class="jv" style="background-color:#1e1e1e; color:#ffffff; font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,Helvetica,Arial,sans-serif; padding:18px; border-radius:12px; box-shadow: 0 4px 6px rgba(0,0,0,0.3);">
{JV_STYLE}
<div class="jv-heading">Portfolio Check ({escape(what)})</div>
{body}
</div>""".strip()


def render_full_report(filter_kind):
    title = TITLES.get(filter_kind, "Webull")
    return _report(title, broker_card(title, build_result(filter_kind)))


IBKR_NOT_INCLUDED = "Interactive Brokers (IBKR) is not included: only your Webull accounts are added up here."


def render_all_report():
    """Return the Stock Portfolio Status report: every Webull account, IBKR not included."""
    body = f'<div class="jv-note">{escape(IBKR_NOT_INCLUDED)}</div>\n'
    for kind in ("stock", "crypto"):
        try:
            result = build_result(kind)
        except Exception as exc:  # boundary: one account that cannot be read never hides the other
            result = {"html": "", "reason": f"Webull API error ({type(exc).__name__})"}
        body += broker_card(TITLES.get(kind, "Webull"), result)
    return _report("every Webull account", body)


def parse_args(argv):
    args, account = list(argv), None
    if "--account" in args:
        i = args.index("--account")
        account = args[i + 1].lower() if i + 1 < len(args) else ""
        del args[i : i + 2]
    return account


def main():
    account = parse_args(sys.argv[1:])
    if account in ("all", None):
        print(render_all_report())
        return
    if account not in ("stock", "crypto"):
        print(
            f"<p style='color:red;'>Error: this script only supports --account stock or --account crypto (got {escape(repr(account))}).</p>"
        )
        return
    print(render_full_report(account))


if __name__ == "__main__":
    main()
