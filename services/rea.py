"""Reverse Engineer: a website teardown read from the real page in the shared debug Chrome (Guide, "Reverse
Engineer"), the same way the cinema and portfolio checks are (services/cinema.py, market/runner.py).

What this does and does not do: it reads what the browser itself can see for an ordinary visitor -- the DOM, the
page's own scripts/stylesheets, the hostnames and headers of the requests the page makes, and a short list of
known platform/tracker signatures matched against all of that. It never signs in, never submits a form and never
touches anything behind a login. Every stack guess is returned WITH the evidence that produced it, and the report
always ends with a section naming what this kind of read can never show (build_evidence_caveats()), so a guess is
never presented as more certain than the read actually supports.

The tab opened here is closed on the way out; Chrome itself never is (callers hold chrome_debug.in_use() around
the whole read, same contract as services/cinema.py's debug_chrome_tab())."""

import asyncio
import contextlib
import logging
import time
from urllib.parse import urlparse

from playwright import async_api as pw_api

from services import chrome_debug
from services import cinema_record
from services import rea_tool
import settings

log = logging.getLogger("assistant.rea")

# Hostname substring -> what it's evidence of. Checked against every request's hostname, so a single teardown can
# turn up several hits (a Shopify store that also runs Klaviyo and Google Analytics, say).
TRACKER_HOSTS = {
    "cdn.shopify.com": "Shopify",
    "myshopify.com": "Shopify",
    "static.wixstatic.com": "Wix",
    "wix.com": "Wix",
    "squarespace-cdn.com": "Squarespace",
    "squarespace.com": "Squarespace",
    "assets-global.website-files.com": "Webflow",
    "webflow.com": "Webflow",
    "vercel.app": "Vercel (hosting)",
    "vercel-insights.com": "Vercel (hosting)",
    "cloudflare.com": "Cloudflare (CDN)",
    "cloudflareinsights.com": "Cloudflare (CDN)",
    "googletagmanager.com": "Google Tag Manager",
    "google-analytics.com": "Google Analytics",
    "analytics.google.com": "Google Analytics",
    "connect.facebook.net": "Meta Pixel",
    "static.hotjar.com": "Hotjar",
    "js.intercomcdn.com": "Intercom",
    "widget.intercom.io": "Intercom",
    "js.hs-scripts.com": "HubSpot",
    "hs-analytics.net": "HubSpot",
    "klaviyo.com": "Klaviyo",
    "fonts.googleapis.com": "Google Fonts",
    "fonts.gstatic.com": "Google Fonts",
}

# JS run in the target page: DOM-side signals for the platforms/frameworks TRACKER_HOSTS can't see (no network
# request gives them away). Each is a plain boolean so the report can say exactly which test fired.
EXTRACT_JS = r"""
() => {
    const html = document.documentElement;
    const bodyClass = document.body ? document.body.className : '';
    const classes = (html.className || '') + ' ' + bodyClass;
    const headSnippet = document.head ? document.head.innerHTML.slice(0, 20000) : '';
    const meta = document.querySelector('meta[name=generator]');
    return {
        title: document.title || '',
        generator: meta ? meta.content : '',
        scripts: [...document.scripts].map(s => s.src).filter(Boolean).slice(0, 200),
        stylesheets: [...document.querySelectorAll('link[rel=stylesheet]')].map(l => l.href).filter(Boolean).slice(0, 100),
        signals: {
            next_js: !!window.__NEXT_DATA__ || !!document.getElementById('__next'),
            nuxt: !!window.__NUXT__,
            shopify: !!window.Shopify,
            webflow: !!window.Webflow || !!document.querySelector('[data-wf-page]'),
            wix: !!window.wixBiSession || !!document.querySelector('[id^="SITE_CONTAINER"]'),
            squarespace: !!window.Squarespace || !!document.querySelector('.sqs-layout'),
            wordpress: /wp-content|wp-includes/.test(headSnippet),
            react: !!document.querySelector('[data-reactroot]'),
            vue: !!window.__VUE__ || !!document.querySelector('[data-v-app]'),
            tailwind: /\b(flex|grid|px-\d|py-\d|text-(sm|lg|xl)|bg-[a-z]+-\d{3})\b/.test(classes),
            bootstrap: /\bcol-(xs|sm|md|lg|xl)-\d|\bcontainer-fluid\b/.test(headSnippet + ' ' + classes),
        },
    };
}
"""

_SIGNAL_LABELS = {
    "next_js": ("Next.js (React)", "window.__NEXT_DATA__ or #__next present"),
    "nuxt": ("Nuxt (Vue)", "window.__NUXT__ present"),
    "shopify": ("Shopify", "window.Shopify present"),
    "webflow": ("Webflow", "window.Webflow or a [data-wf-page] element present"),
    "wix": ("Wix", "window.wixBiSession or a Wix site container present"),
    "squarespace": ("Squarespace", "window.Squarespace or .sqs-layout present"),
    "wordpress": ("WordPress", "wp-content/wp-includes paths in the page head"),
    "react": ("React", "a [data-reactroot] element present"),
    "vue": ("Vue", "window.__VUE__ or a [data-v-app] element present"),
    "tailwind": ("Tailwind CSS", "utility class names (flex, px-N, bg-color-N...) on the page"),
    "bootstrap": ("Bootstrap", "Bootstrap grid classes (col-md-N, container-fluid...) on the page"),
}

# Platforms where a rebuild is realistically a no-code/theme job, not custom development, and the one-line advice
# for each. Checked in this order; the first match wins (a Shopify store almost never also reads as Webflow).
_REBUILD_ADVICE = (
    ("shopify", "This is a Shopify storefront. Rebuilding it is a theme job, not custom code: pick a close Shopify "
                "theme and recreate the layout with Shopify's own theme editor, section by section."),
    ("webflow", "This is built in Webflow. Rebuild it by recreating the page as Webflow sections/components "
                "directly in the Designer -- a no-code rebuild, not custom development."),
    ("wix", "This is built on Wix. Rebuild it with Wix's own editor rather than custom code."),
    ("squarespace", "This is built on Squarespace. Rebuild it with a close Squarespace template and its own "
                     "section editor rather than custom code."),
    ("wordpress", "This is WordPress. Before rebuilding, check the page source for the theme folder name under "
                  "wp-content/themes/ and whether a page builder (Elementor, Divi, etc.) left its own markup "
                  "behind -- that decides whether this is a theme-and-plugin job or custom template work."),
)


def _hostname(url):
    try:
        return (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def _tracker_hits(hostnames):
    """{label: [matching hostnames]} for every TRACKER_HOSTS substring seen among hostnames."""
    hits = {}
    for host in hostnames:
        for needle, label in TRACKER_HOSTS.items():
            if needle in host:
                hits.setdefault(label, set()).add(host)
    return {label: sorted(hosts) for label, hosts in hits.items()}


def _header_hits(replies, site):
    """(label, evidence) pairs from `site`'s own Server and X-Powered-By headers."""
    hits = []
    seen_values = {
        headers.get(name, "").lower()
        for url, headers in replies if site and cinema_record.site_host(url) == site
        for name in ("server", "x-powered-by")
    }
    checks = (
        ("cloudflare", "Cloudflare (CDN)", "a response header named Cloudflare"),
        ("vercel", "Vercel (hosting)", "a response header named Vercel"),
        ("nginx", "nginx (web server)", "a Server header naming nginx"),
        ("express", "Express (Node.js)", "an X-Powered-By header naming Express"),
    )
    joined = " ".join(seen_values)
    for needle, label, evidence in checks:
        if needle in joined:
            hits.append((label, evidence))
    return hits


def _dom_hits(signals):
    """(label, evidence) pairs for every DOM signal that fired, from EXTRACT_JS's `signals` object."""
    return [_SIGNAL_LABELS[key] for key, fired in signals.items() if fired and key in _SIGNAL_LABELS]


def _rebuild_recipe(stack_labels):
    lowered = {label.lower() for label in stack_labels}
    for needle, advice in _REBUILD_ADVICE:
        if any(needle in label for label in lowered):
            return advice
    if any(label in ("react", "next.js (react)") for label in lowered) or any("vue" in label for label in lowered):
        return (
            "No CMS or page-builder signature was found alongside the framework signals -- this reads as a "
            "custom-coded app, not a themed site. A rebuild means writing the components yourself; there is no "
            "theme shortcut here."
        )
    return (
        "No clear platform signature came up. This is most likely a hand-built page or a less common stack -- "
        "rebuild it from the rendered HTML and CSS directly rather than guessing at a platform."
    )


EVIDENCE_CAVEATS = (
    "What this read can't show: the backend language or database behind the page; the server infrastructure "
    "beyond what a CDN or hosting header happens to reveal; the business logic behind pricing, inventory or "
    "personalization; any A/B test variant or logged-in-only view this visit didn't land on; and anything a "
    "server-rendered page stripped out before it ever reached the browser. This is a teardown of what a visitor's "
    "browser can see, not an audit of what runs behind it."
)


@contextlib.asynccontextmanager
async def debug_tab():
    """A new tab in the shared debug Chrome. Closed on the way out; Chrome itself never is. The caller holds
    chrome_debug.in_use() and has already confirmed the port is up (same contract as services/cinema.py)."""
    async with pw_api.async_playwright() as pw:
        browser = await chrome_debug.connect(pw)
        context = browser.contexts[0] if browser.contexts else await browser.new_context()
        page = await context.new_page()
        try:
            yield context, page
        finally:
            with contextlib.suppress(pw_api.Error):
                await page.close()


async def current_debug_tab_url():
    """The URL of whatever is already open in the shared debug Chrome, for "tear down this page" (no named
    target). Picks the most recently opened ordinary tab; None when nothing but blank/devtools tabs are open.
    The caller holds chrome_debug.in_use() and has already confirmed the port is up."""
    async with pw_api.async_playwright() as pw:
        browser = await chrome_debug.connect(pw)
        pages = browser.contexts[0].pages if browser.contexts else []
        real = [p for p in pages if p.url and not p.url.startswith(("devtools://", "about:", "chrome://"))]
        return real[-1].url if real else None


_LOAD_FAILURES = (  # Chrome's error code (or Playwright's words) -> what she says
    ("NAME_NOT_RESOLVED", "the site's name was not found"),
    ("INTERNET_DISCONNECTED", "there is no internet connection"),
    ("CONNECTION_REFUSED", "the site refused the connection"),
    ("CONNECTION_RESET", "the connection to the site was cut"),
    ("CONNECTION_CLOSED", "the connection to the site was cut"),
    ("TIMED_OUT", "the site took too long to answer"),
    ("Timeout", "the site took too long to answer"),
    ("CERT", "the site's security certificate is not valid"),
    ("SSL", "the site's secure connection failed"),
    ("ADDRESS_UNREACHABLE", "the site cannot be reached"),
    ("TOO_MANY_REDIRECTS", "the site kept sending the page elsewhere"),
)


def _plain_error(exc):
    """Give Playwright's error as a few plain spoken words, never Chrome's raw code or the call log.

    "Page.goto: net::ERR_NAME_NOT_RESOLVED at https://x/" becomes "the site's name was not found"."""
    first = (str(getattr(exc, "message", "") or exc).strip().splitlines() or [""])[0]
    for code, words in _LOAD_FAILURES:
        if code in first:
            return words
    return "the page did not load"


async def teardown(url, scope="full"):
    """Reads `url` in the shared debug Chrome and returns a dict describing its stack, with every claim tied to
    the evidence that produced it. {"ok": False, "note": ...} on a failed read. scope ("full" or "stack") only
    changes which lines the voice layer speaks back -- the full report is always built and always saved."""
    hostnames, replies = [], []
    shown = rea_tool.plain_line(url, 2000)  # for what she says; the page is opened by its real address

    def on_response(response):
        if len(hostnames) >= settings.REA_MAX_REQUESTS:
            return
        hostnames.append(_hostname(response.url))
        with contextlib.suppress(Exception):
            replies.append((response.url, response.headers))

    async with debug_tab() as (_context, page):
        page.on("response", on_response)
        try:
            await page.goto(url, wait_until="networkidle", timeout=settings.REA_NAV_TIMEOUT_MS)
        except pw_api.Error:
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=settings.REA_NAV_TIMEOUT_MS)
            except pw_api.Error as exc:
                return {"ok": False, "note": f"Couldn't load {shown}: {_plain_error(exc)}"}
        try:
            dom = await page.evaluate(EXTRACT_JS)
        except pw_api.Error as exc:
            return {"ok": False, "note": f"Loaded {shown} but couldn't read the page: {_plain_error(exc)}"}
        final_url = page.url
        # the real tool reads the page's scripts and routes while the tab is still open (R-REV-09); its failure never
        # fails the teardown, it is written into the report instead
        web_bundle = await asyncio.to_thread(rea_tool.web_summary, final_url, chrome_debug.PORT)

    real_url = final_url
    final_url = rea_tool.plain_line(final_url, 2000)  # the site chose it (redirects): kept as data
    tracker_hits = _tracker_hits(hostnames)
    stack = [(label, ", ".join(hosts)) for label, hosts in tracker_hits.items()]
    stack += _header_hits(replies, cinema_record.site_host(real_url))
    stack += _dom_hits(dom.get("signals") or {})
    # same label from two kinds of evidence (e.g. Cloudflare by host AND by header): keep one row, merge the evidence.
    merged = {}
    for label, evidence in stack:
        merged[label] = evidence if label not in merged else f"{merged[label]}; {evidence}"
    stack = sorted(merged.items())

    stack_labels = [label for label, _ in stack]
    rebuild_recipe = _rebuild_recipe(stack_labels)
    log.info("Teardown of %s: %d requests inspected, stack=%s", final_url, len(hostnames), stack_labels)

    if stack_labels:
        summary_line = f"{shown} is built on {', '.join(stack_labels[:4])}. I've saved the full teardown."
        stack_line = f"{shown} looks like {', '.join(stack_labels[:4])}."
    else:
        summary_line = f"I couldn't pin down {shown}'s platform from what's visible -- probably hand-built. Full notes are saved."
        stack_line = f"Nothing recognizable came up for {shown}'s stack."

    report_lines = [
        f"**Target:** {final_url}",
        f"**Read at:** {time.strftime('%Y-%m-%d %H:%M')}",
        f"**Page title:** {rea_tool.plain_line(dom.get('title')) or '(none)'}",
        "",
        "## Stack detected",
    ]
    if stack:
        for label, evidence in stack:
            report_lines.append(f"- **{label}** -- evidence: {evidence}")
    else:
        report_lines.append("- No known platform or tracker signature matched.")
    report_lines += ["", "## Scripts and routes (the real Reverse Engineer tool)"]
    if web_bundle.get("ok"):
        report_lines.append(f"- Scripts the page loaded: {web_bundle['scripts']}; route patterns found in them: {web_bundle['routes']}")
        report_lines += [f"  - script: {u}" for u in web_bundle["script_urls"]]
        report_lines += [f"  - route: {p}" for p in web_bundle["route_paths"]]
    else:
        report_lines.append(f"- {web_bundle.get('note')}")
    report_lines += [
        "",
        "## Rebuild recipe",
        rebuild_recipe,
        "",
        "## What the evidence can't show",
        EVIDENCE_CAVEATS,
    ]

    return {
        "ok": True,
        "url": final_url,
        "cleaned": final_url != real_url,
        "stack": [{"name": label, "evidence": evidence} for label, evidence in stack],
        "rebuild_recipe": rebuild_recipe,
        "caveats": EVIDENCE_CAVEATS,
        "web_bundle": web_bundle,
        "summary_line": summary_line,
        "stack_line": stack_line,
        "report_markdown": "\n".join(report_lines),
    }
