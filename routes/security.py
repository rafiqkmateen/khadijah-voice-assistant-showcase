"""Local attack surface (08-OCT-26, review rows 1-2: findings #1, #2, #39). Three layers on the HTTP routes (the middleware
added last runs first, so _reject_foreign_origin wraps TrustedHostMiddleware):
  1. _reject_foreign_origin - every non-GET with a foreign Origin, or a cross-site Sec-Fetch-Site, is a 403.
  2. TrustedHostMiddleware - the Host header must be localhost/127.0.0.1 (defeats DNS rebinding). It ignores the port,
     so the port is checked by LOCAL_HOSTS in ws_origin_allowed() and same_origin_local().
  3. CSP + X-Frame-Options on the page itself.
The WebSocket does its own Origin/Host check before accept(): ws_origin_allowed(). Constants: settings.py.
Routes that change something or read local files also call same_origin_local() (and /wa/incoming uses is_local())."""

from fastapi import Request
from fastapi.responses import Response
from starlette.middleware.trustedhost import TrustedHostMiddleware

from settings import LOCAL_HOSTS, LOCAL_ORIGINS, PAGE_CSP


# Her pages: / (now a redirect) and The City, her official page since 2026-11-15 (routes/city.py), which carries no
# inline script so the same policy holds for it.
_PAGE_PATHS = ("/", "/city/home/", "/city/home/index.html")


async def _reject_foreign_origin(request: Request, call_next):
    if request.method not in ("GET", "HEAD"):
        origin = (request.headers.get("origin") or "").lower()
        site = request.headers.get("sec-fetch-site", "")
        if (origin and origin not in LOCAL_ORIGINS) or site not in ("", "same-origin", "none"):
            print(
                f"  [Security] Blocked cross-origin {request.method} {request.url.path} "
                f"origin={origin or '-'} site={site or '-'}",
                flush=True,
            )
            return Response("Forbidden: cross-origin request", status_code=403)
    response = await call_next(request)
    if request.url.path in _PAGE_PATHS:
        response.headers["Content-Security-Policy"] = PAGE_CSP
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
    return response


def ws_origin_allowed(ws):
    """Browsers do not apply same-origin to WebSockets: without this, any page open in Chrome could connect, evict the
    dashboard, read WhatsApp text and send replies as the person (review #1, CRITICAL)."""
    origin = (ws.headers.get("origin") or "").lower()
    host = (ws.headers.get("host") or "").lower()
    if host not in LOCAL_HOSTS or origin not in LOCAL_ORIGINS:
        print(f"  [Security] Refused WebSocket: origin={origin or '-'} host={host or '-'}", flush=True)
        return False
    return True


def is_local(request: Request):
    return (request.client.host if request.client else "") in ("127.0.0.1", "::1")


def same_origin_local(request: Request):
    """True only for requests from this PC that come from the dashboard itself or from a local tool (no Origin
    header). Blocks other web pages open in the browser (cross-site requests) and DNS-rebinding tricks. The per-route
    guard behind the middleware above (depth, not the only layer)."""
    if not is_local(request):
        return False
    if request.headers.get("host", "").lower() not in LOCAL_HOSTS:
        return False
    origin = request.headers.get("origin")
    if origin and origin.lower() not in LOCAL_ORIGINS:
        return False
    return request.headers.get("sec-fetch-site", "same-origin") in ("same-origin", "none")


def install_security(app):
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    app.middleware("http")(_reject_foreign_origin)
