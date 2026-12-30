"""Exception families used as `except` targets (review row 9): a bug in our own code is not on these lists."""

import asyncio

from fastapi import WebSocketDisconnect
import anthropic
import httpx

try:  # newer Starlette raises its own class when a send follows a close, and it is not a WebSocketDisconnect
    from starlette.websockets import WebSocketDisconnected
except ImportError:  # an older Starlette has no such class; WebSocketDisconnect then covers the same case
    WebSocketDisconnected = WebSocketDisconnect


# What a failed network or model call can raise. Used instead of a bare `except Exception` (review row 9, finding 27):
# a bug in our own code (TypeError, KeyError ...) is not on the list, so it shows up instead of being swallowed.
API_ERRORS = (anthropic.APIError, httpx.HTTPError, asyncio.TimeoutError, OSError)

# The page's socket is closed: a receive saw it go, or a send came after a close (a second page took over mid-connect).
WS_CLOSED = (WebSocketDisconnect, WebSocketDisconnected)

# Sending to a page that has gone away raises one of these.
WS_GONE = (*WS_CLOSED, RuntimeError, OSError)
