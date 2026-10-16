# Retry wrapper with exponential backoff and jitter. Only retries
# exceptions explicitly marked retryable.

from __future__ import annotations
import asyncio                                        # For TimeoutError.
from tenacity import (                                # Retry library.
    AsyncRetrying,
    stop_after_attempt,
    wait_exponential_jitter,
    retry_if_exception_type,
)
from .errors import TransientError                    # Our retryable type.


async def with_retries(fn, *args, attempts=4, **kwargs):
    # AsyncRetrying yields an attempt context. On the last attempt,
    # reraise=True makes the final exception propagate.
    async for attempt in AsyncRetrying(
        stop=stop_after_attempt(attempts),
        wait=wait_exponential_jitter(initial=0.5, max=8),
        retry=retry_if_exception_type((TransientError, asyncio.TimeoutError)),
        reraise=True,
    ):
        with attempt:
            # Run the function. If it raises a retryable error, tenacity
            # catches it, waits, and loops.
            return await fn(*args, **kwargs)
