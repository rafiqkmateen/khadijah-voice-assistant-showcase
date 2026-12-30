"""Who may talk to the setup page: this computer, this page, once let in by its one-time link.

The installer opens http://127.0.0.1:<port>/start?t=<pass>. The pass works once: it is traded
for a random cookie (HttpOnly, SameSite Strict), and every other route needs that cookie. A
caller from another address, a wrong Host name (a web page pointing its own name at this
computer) or another web origin is refused.
"""

import hmac
import ipaddress
import secrets
import threading
from http.cookies import CookieError, SimpleCookie

COOKIE_NAME = "setup_pass"
LOCAL_HOST = "127.0.0.1"
_LOCAL_CALLERS = {ipaddress.ip_address("127.0.0.1"), ipaddress.ip_address("::1")}


class Session:
    """One setup session: the one-time pass and the cookie it is traded for."""

    def __init__(self):
        """Start with the one-time link unused."""
        self.token = secrets.token_urlsafe(32)
        self._cookie = None
        self._used = False
        self._lock = threading.Lock()

    def redeem(self, token):
        """Trade the pass for the cookie value, once; None for a wrong or used pass."""
        if not isinstance(token, str):
            return None
        with self._lock:
            if self._used or not hmac.compare_digest(token.encode(), self.token.encode()):
                return None
            self._used = True
            self._cookie = secrets.token_urlsafe(32)
            return self._cookie

    def cookie_ok(self, header):
        """Tell whether a Cookie header carries this session's cookie."""
        if not isinstance(header, str) or not header or self._cookie is None:
            return False
        try:
            jar = SimpleCookie()
            jar.load(header)
        except CookieError:
            return False
        morsel = jar.get(COOKIE_NAME)
        if morsel is None:
            return False
        return hmac.compare_digest(morsel.value.encode(), self._cookie.encode())


def is_local_caller(ip):
    """Report True only for this computer's own loopback address (127.0.0.1 or ::1)."""
    try:
        address = ipaddress.ip_address(str(ip or "").split("%")[0])
    except ValueError:
        return False
    mapped = getattr(address, "ipv4_mapped", None)
    return (mapped or address) in _LOCAL_CALLERS


def host_ok(host_header, port):
    """Report True only for the Host this page was opened by: 127.0.0.1 and its own port."""
    return isinstance(host_header, str) and host_header.strip() == f"{LOCAL_HOST}:{port}"


def origin_ok(origin_header, port):
    """Report True only for this page's own origin, http://127.0.0.1:<port>."""
    return isinstance(origin_header, str) and origin_header.strip() == (
        f"http://{LOCAL_HOST}:{port}")
