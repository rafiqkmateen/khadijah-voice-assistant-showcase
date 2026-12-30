"""Rolling-hour rate limiter shared by model routing and Tavily search."""

import time


def take_slot(dq, limit):
    """Rolling-hour limiter: records a use and returns True, or returns False when at the limit."""
    now = time.time()
    while dq and dq[0] < now - 3600:
        dq.popleft()
    if len(dq) >= limit:
        return False
    dq.append(now)
    return True
