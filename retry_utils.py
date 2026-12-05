"""
retry_utils.py - Production Exponential-Backoff Retry & Resilient Fallback Utilities.
"""

import random
import time
from typing import Callable, Optional, Tuple, Type, TypeVar

T = TypeVar("T")

TRANSIENT_HINTS = ("timeout", "timed out", "429", "rate limit", "502", "503", "504", "connection", "temporarily")


def is_transient_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(hint in msg for hint in TRANSIENT_HINTS)


def retry_with_backoff(
    fn: Callable[[], T],
    max_attempts: int = 3,
    base_delay: float = 0.4,
    max_delay: float = 4.0,
    retry_on: Tuple[Type[BaseException], ...] = (Exception,),
    only_transient: bool = True,
) -> T:
    """
    Executes `fn()` with jittered exponential backoff on transient failures.
    """
    last_exc: Optional[BaseException] = None
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except retry_on as exc:
            last_exc = exc
            if attempt >= max_attempts:
                raise
            if only_transient and not is_transient_error(exc):
                raise
            delay = min(max_delay, base_delay * (2 ** (attempt - 1))) + random.uniform(0, 0.15)
            time.sleep(delay)
    raise last_exc  # pragma: no cover
