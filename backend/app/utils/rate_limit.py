"""Small in-memory rate limiter.

Suitable for a single Render instance. For multi-instance deployments swap
the backing store for Redis (``flask-limiter`` with a Redis backend).
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from functools import wraps

from flask import current_app, g, jsonify, request

_LOCK = threading.Lock()
_HITS: dict[str, deque[float]] = defaultdict(deque)


def _client_key() -> str:
    user = getattr(g, "current_user", None)
    if user is not None:
        return f"user:{user.id}"
    return f"ip:{request.remote_addr or 'unknown'}"


def rate_limit(limit: int | None = None, window: int | None = None):
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            max_requests = limit or current_app.config["RATE_LIMIT_REQUESTS"]
            window_seconds = window or current_app.config["RATE_LIMIT_WINDOW_SECONDS"]
            key = f"{view.__name__}:{_client_key()}"
            now = time.monotonic()
            with _LOCK:
                bucket = _HITS[key]
                while bucket and now - bucket[0] > window_seconds:
                    bucket.popleft()
                if len(bucket) >= max_requests:
                    retry_after = max(1, int(window_seconds - (now - bucket[0])))
                    return (
                        jsonify(
                            {
                                "error": "Too many requests. Please slow down.",
                                "retry_after": retry_after,
                            }
                        ),
                        429,
                        {"Retry-After": str(retry_after)},
                    )
                bucket.append(now)
            return view(*args, **kwargs)

        return wrapper

    return decorator


def reset_rate_limits() -> None:
    """Used by tests."""
    with _LOCK:
        _HITS.clear()
