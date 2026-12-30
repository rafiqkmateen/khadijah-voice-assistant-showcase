import sys
import os
import re
import json
import time
import asyncio
from html import escape
from playwright import async_api

# Every uncached IBKR check opens a brand-new chat: one long reused chat started refusing repeated identical prompts
# instead of running its tools.
async_playwright = async_api.async_playwright  # a tool's report run starts its browser through this name
IBKR_NEW_CHAT_URL = "https://claude.ai/new"
IBKR_CACHE_SECONDS = 600     # a successful IBKR report this young is shown again without touching claude.ai
POLL_SECONDS = 2  # the poll loop sleeps this long before each read
MAX_POLL_ITERS = 60
SETUP_BUDGET_SECONDS = 30  # before polling starts: fixed waits of about 7 s plus the page load
# The outer deadline is built from the loop, never typed beside it: setup, every poll, and 20 s for the reads themselves.
# settings.MARKET_TIMEOUT_SECONDS (the server's limit on this whole script) must stay above it.
BROKER_DEADLINE_SECONDS = SETUP_BUDGET_SECONDS + MAX_POLL_ITERS * POLL_SECONDS + 20

# The combined "all" check takes Webull Main/Crypto from the read-only Webull OpenAPI (market\webull_card_report.py,
# imported through the project folder that ASSISTANT_PROJECT_ROOT names); only IBKR uses claude.ai automation. If the import fails the
# card says "data unavailable" instead of crashing.
_project_root = os.environ.get("ASSISTANT_PROJECT_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # server.py sets it; a hand run uses the folder above this script
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)
from services import chrome_debug     # the one debug-Chrome definition (port, profile, flags) -- review row 8c, finding 24
from market.intent import SAFE_TIMEFRAME_RE     # the one list of timeframes the script takes, shared with the spoken check
try:
    from market.webull_card_report import build_result as _webull_build_result
    _webull_import_error = ""
except Exception as exc:    # kept so the card says why, not only that the module is missing
    _webull_build_result = None
    _webull_import_error = f"{type(exc).__name__}: {exc}"[:120]

def sanitize_html(raw_html: str) -> str:
    if not raw_html:
        return ""
    cleaned = re.sub(r"(?is)<\s*script[^>]*>.*?<\s*/\s*script\s*>", "", raw_html)
    cleaned = re.sub(r"(?is)<\s*(?:iframe|object|embed|applet)[^>]*>.*?<\s*/\s*(?:iframe|object|embed|applet)\s*>", "", cleaned)
    cleaned = re.sub(r'(?i)\s*on\w+\s*=\s*(?:"[^"]*"|\'[^\']*\'|[^\s>]+)', "", cleaned)
    return cleaned

# The baseline message count is read until two consecutive reads agree: a single read on a long thread could land one
# higher than the settled count, and the loop then waited for a count it could never reach.
async def _stable_msg_count(page, count_js, label, settle_ms=600, max_tries=8):
    prev = None
    for i in range(max_tries):
        cur = await page.evaluate(count_js)
        if prev is not None and cur == prev:
            return cur
        prev = cur
        await page.wait_for_timeout(settle_ms)
    return prev

# A failed check saves the claude.ai tab (screenshot + visible text) next to this script so the cause can be read.
# Only the newest FAIL_SNAPSHOTS_KEEP snapshots are kept.
FAIL_SNAPSHOTS_KEEP = 12

async def _snapshot_failure(page, label, why):
    try:
        folder = os.path.join(_project_root, "market")  # the program's market folder, also for your copy
        base = os.path.join(folder, "ibkr_fail_" + re.sub(r"\W+", "_", label) + "_" + time.strftime("%Y%m%d_%H%M%S"))
        try:
            await page.screenshot(path=base + ".png", timeout=8000)
        except Exception:
            pass
        try:
            text = await asyncio.wait_for(page.evaluate("() => document.body ? document.body.innerText : ''"), 6)
            with open(base + ".txt", "w", encoding="utf-8") as f:
                f.write(f"{why}\nurl: {page.url}\n\n{text[-6000:]}")
        except Exception:
            pass
        old = sorted((os.path.join(folder, n) for n in os.listdir(folder) if n.startswith("ibkr_fail_")),
                     key=os.path.getmtime, reverse=True)
        for p in old[FAIL_SNAPSHOTS_KEEP * 2:]:
            try:
                os.remove(p)
            except OSError:
                pass
    except Exception:
        pass

async def execute_and_read_node(context, url, label, prompt, result):
    page = None
    try:
        page = await context.new_page()
        await page.goto(url, timeout=45000)
        await page.wait_for_timeout(5000)
        input_selector = 'div.ProseMirror, div[contenteditable="true"], textarea, [role="textbox"]'
        try:
            await page.wait_for_selector(input_selector, timeout=25000)
        except Exception:
            result["reason"] = "page not ready (not logged in?)"
            await _snapshot_failure(page, label, "page not ready")
            return

        count_js = "() => document.querySelectorAll('[data-testid=\"assistant-message\"]').length"
        baseline = await _stable_msg_count(page, count_js, label)
        await page.click(input_selector)
        await page.fill(input_selector, prompt)
        await page.keyboard.press("Enter")
        await page.wait_for_timeout(1500)

        grab = """(baseline) => {
            const msgs = document.querySelectorAll('[data-testid="assistant-message"]');
            if (msgs.length <= baseline) return {found: false, msgCount: msgs.length};
            const last = msgs[msgs.length - 1];
            const blocks = last.querySelectorAll('.standard-markdown');
            const html = blocks.length ? [...blocks].map(b => b.innerHTML).join('\\n') : last.innerHTML;
            const rawAttr = last.getAttribute('data-is-streaming');
            return {found: true, msgCount: msgs.length, htmlLen: html.length, rawAttr: rawAttr, html: html};
        }"""

        for i in range(MAX_POLL_ITERS):
            await asyncio.sleep(POLL_SECONDS)
            try:
                got = await page.evaluate(grab, baseline)
            except Exception:       # /new navigates to /chat/<id> after Enter: the first read can hit a page mid-load
                continue
            if not got.get("found"):
                continue
            current_html = got["html"].strip()
            if current_html:
                result["html"] = sanitize_html(current_html)
                result["reason"] = "response incomplete (timed out)"
                if got["rawAttr"] == "false":
                    result["reason"] = ""
                    return
        await _snapshot_failure(page, label, "poll loop exhausted")
    except asyncio.CancelledError:
        result["reason"] = result.get("reason") or "timed out"
        if page is not None:
            await _snapshot_failure(page, label, "cancelled at the broker deadline")
        raise
    except Exception as exc:
        result["reason"] = f"network failure ({type(exc).__name__})"
    finally:
        if page is not None:
            try:
                await page.close()
            except Exception as e:  # stderr, never stdout: stdout is this script's HTML output
                print(f"page.close() failed during cleanup ({type(e).__name__}: {e})", file=sys.stderr)

async def collect(context, url, label, prompt):
    result = {"html": "", "reason": "timed out"}
    try:
        await asyncio.wait_for(execute_and_read_node(context, url, label, prompt, result), BROKER_DEADLINE_SECONDS)
    except asyncio.TimeoutError:
        if not result["html"]:
            result["reason"] = result.get("reason") or "timed out"
        else:
            result["reason"] = "response incomplete (timed out)"
    except Exception as exc:
        result["reason"] = f"network failure ({type(exc).__name__})"
    return result

_IBKR_CACHE_PATH = os.path.join(_project_root, "market", "ibkr_last_report.json")  # the program's, also for your copy

def _ibkr_cache_load(timeframe):
    """Return (html, age_seconds) for a fresh saved IBKR report of this timeframe, else None."""
    try:
        with open(_IBKR_CACHE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        age = time.time() - float(data["ts"])
        if data.get("timeframe") == timeframe and 0 <= age < IBKR_CACHE_SECONDS and data.get("html"):
            return data["html"], age
    except FileNotFoundError:
        pass  # no cache saved yet: normal on the first check
    except Exception as e:  # stderr, never stdout: stdout is this script's HTML output
        print(f"IBKR cache read failed ({type(e).__name__}: {e}); checking fresh", file=sys.stderr)
    return None

def _ibkr_cache_save(timeframe, html):
    try:
        tmp = _IBKR_CACHE_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"ts": time.time(), "timeframe": timeframe, "html": html}, f)
        os.replace(tmp, _IBKR_CACHE_PATH)
    except Exception as e:  # stderr, never stdout: stdout is this script's HTML output
        print(f"IBKR cache write failed ({type(e).__name__}: {e}); next check will not be able to reuse this one", file=sys.stderr)

async def collect_ibkr(context, title, prompt, timeframe, fresh):
    """IBKR check: a saved report under 10 minutes old is reused (so repeat clicks and the combined card do not send
    another prompt to claude.ai); otherwise a new chat is opened and a complete answer is saved for next time."""
    if not fresh:
        hit = _ibkr_cache_load(timeframe)
        if hit:
            html, age = hit
            mins = int(age // 60)
            ago = "less than a minute ago" if mins < 1 else f"{mins} minute{'s' if mins != 1 else ''} ago"
            return {"html": html, "reason": "", "age_note": f'Saved report from a check made {ago}. Say "refresh" to check again.'}
    result = await collect(context, IBKR_NEW_CHAT_URL, title, prompt)
    if result["html"] and not result["reason"]:
        _ibkr_cache_save(timeframe, result["html"])
    return result

def broker_card(title, result):
    html, reason = result["html"], result["reason"]
    if html:
        note = (f'<div class="jv-note">Partial data: {escape(reason)}</div>' if reason else "")
        if result.get("age_note"):
            note += f'<div class="jv-age">{escape(result["age_note"])}</div>'
        return f'<div class="jv-card"><div class="jv-title">{escape(title)}</div>{note}<div class="jv-body">{html}</div></div>'
    return (f'<div class="jv-card jv-down"><div class="jv-title">{escape(title)}</div>'
            f'<div class="jv-body">{escape(title)} data unavailable: {escape(reason or "no data")}.</div></div>')

def parse_args(argv):
    args, account = list(argv), None
    fresh = "--fresh" in args          # server.py passes this on a spoken "refresh" / "check again": skip the saved IBKR report
    if fresh:
        args.remove("--fresh")
    if "--account" in args:
        i = args.index("--account")
        account = args[i + 1].lower() if i + 1 < len(args) else ""
        del args[i:i + 2]
    raw_timeframe = " ".join(args).strip() if args else "today"
    return raw_timeframe, account, fresh

async def query_claude_aggregator():
    timeframe, account, fresh = parse_args(sys.argv[1:])
    if account not in (None, "ibkr"):   # stock and crypto are answered by webull_card_report.py (market\runner.py)
        print(f"<p style='color:red;'>Error: unknown --account value {escape(repr(account))}; use ibkr, or leave it out for the combined check.</p>")
        return

    if not SAFE_TIMEFRAME_RE.fullmatch(timeframe):
        print(f"<p style='color:red;'>Error: invalid timeframe {escape(repr(timeframe))}. Must be a valid period (e.g. today, 3 days, a week, 1 month).</p>")
        return

    # The server normally has the debug Chrome up already. If not, it is started here, detached, and never closed
    # (another check may be attached to it).
    chrome_state = await asyncio.to_thread(chrome_debug.ensure_running)
    if chrome_state not in ("running", "started"):
        print(f"<p style='color:red;'>Error: could not connect to the debug Chrome window ({escape(chrome_state)}).</p>")
        return
    try:
        async with async_playwright() as p:
            browser = await chrome_debug.connect(p)

            context = browser.contexts[0] if browser.contexts else await browser.new_context()

            ibkr_title = "IBKR"
            ibkr_prompt = f"How am I doing {timeframe}? Run your Interactive Brokers tools and give me the account summary matrix."

            if account is None:
                # Webull Main/Crypto come from the real API; IBKR is still the claude.ai automation (no API key for it yet).
                async def webull_card(kind, title):
                    if _webull_build_result is None:
                        return broker_card(title, {"html": "", "reason": f"webull_card_report could not be loaded ({_webull_import_error})"})
                    try:
                        res = await asyncio.to_thread(_webull_build_result, kind)
                    except Exception as exc:
                        res = {"html": "", "reason": f"Webull API error ({type(exc).__name__})"}
                    return broker_card(title, res)

                stock_card, crypto_card, ibkr_result = await asyncio.gather(
                    webull_card("stock", "Webull Main"),
                    webull_card("crypto", "Webull Crypto"),
                    collect_ibkr(context, ibkr_title, ibkr_prompt, timeframe, fresh),
                )
                cards = [stock_card, crypto_card, broker_card(ibkr_title, ibkr_result)]
            else:
                # --account ibkr: the IBKR block alone (the IBKR node and a spoken IBKR check)
                ibkr_result = await collect_ibkr(context, ibkr_title, ibkr_prompt, timeframe, fresh)
                cards = [broker_card(ibkr_title, ibkr_result)]

            layout = f"""
            <div class="jv" style="background-color:#1e1e1e; color:#ffffff; font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,Helvetica,Arial,sans-serif; padding:18px; border-radius:12px; box-shadow: 0 4px 6px rgba(0,0,0,0.3);">
                <style>
                    .jv-heading {{ font-size:16px; margin-bottom:12px; color:#e0e0e0; font-weight:600; }}
                    .jv-card {{ background:#121212; border-radius:8px; padding:12px; margin-bottom:12px; }}
                    .jv-down {{ border-left:4px solid #ff453a; }}
                    .jv-title {{ font-size:13px; font-weight:600; color:#8e8e93; margin-bottom:8px; }}
                    .jv-note {{ font-size:11px; color:#ff9f0a; margin-bottom:6px; }}
                    .jv-age {{ font-size:11px; color:#8e8e93; margin-bottom:6px; }}
                    .jv-body {{ font-size:13px; line-height:1.45; color:#e5e5ea; }}
                    .jv-down .jv-body {{ color:#ff453a; }}
                    .jv table {{ width:100%; border-collapse:collapse; font-size:12px; }}
                    .jv th {{ text-align:left; padding:6px; color:#8e8e93; font-weight:500; border-bottom:1px solid #2c2c2e; }}
                    .jv td {{ padding:6px; border-bottom:1px solid #1c1c1e; color:#e5e5ea; }}
                </style>
                <div class="jv-heading">Portfolio Check ({escape(timeframe)})</div>
                {"".join(cards)}
            </div>
            """
            print(layout.strip())
    except Exception as exc:
        print(f"<p style='color:red;'>Error: the portfolio check failed ({escape(type(exc).__name__)}: {escape(str(exc)[:120])}).</p>")

if __name__ == "__main__":
    asyncio.run(query_claude_aggregator())
