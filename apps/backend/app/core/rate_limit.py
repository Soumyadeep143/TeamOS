"""A small fixed-window rate limiter for the endpoints worth abusing.

`/auth/dev-token` mints a token for whatever user id the caller names, so it is the
one endpoint where an unbounded request rate is a way to find a working identity.
The limiter is per process and per client, which is the honest scope: it is not a
defence against a distributed flood, and it is not claimed to be. Behind several
workers each one counts separately, so the effective limit is the limit times the
number of workers.
"""
from __future__ import annotations

import threading
import time
from typing import Dict, Tuple

from fastapi import HTTPException, Request, status


class FixedWindowLimiter:
    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._hits: Dict[str, Tuple[float, int]] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            window_start, count = self._hits.get(key, (now, 0))
            if now - window_start >= self.window_seconds:
                window_start, count = now, 0
            count += 1
            self._hits[key] = (window_start, count)
            if len(self._hits) > 4096:
                self._hits = {
                    k: v for k, v in self._hits.items() if now - v[0] < self.window_seconds
                }
        if count > self.limit:
            retry_after = int(max(0, self.window_seconds - (now - window_start))) + 1
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Try again shortly.",
                headers={"Retry-After": str(retry_after)},
            )

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


def client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


dev_token_limiter = FixedWindowLimiter(limit=20, window_seconds=60)
