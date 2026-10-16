# Per-host token-bucket rate limiter. Every outbound HTTP call passes
# through this before it hits the network.

from __future__ import annotations
from collections import defaultdict                   # Auto-creating dict.
from urllib.parse import urlparse                     # Host extraction.
from aiolimiter import AsyncLimiter                   # Leaky-bucket limiter.


class HostRateLimiter:
    def __init__(self, rps: float):
        # Store the target rate; each host gets its own bucket at this rate.
        self.rps = rps

        # defaultdict creates a fresh AsyncLimiter the first time a host
        # is seen. One bucket per host means we do not throttle every
        # site because one site is slow.
        self._limiters: dict[str, AsyncLimiter] = defaultdict(
            lambda: AsyncLimiter(max_rate=self.rps, time_period=1.0)
        )

    async def acquire(self, url: str):
        # Parse the host, look up its bucket, and wait for a slot.
        host = urlparse(url).netloc.lower()
        await self._limiters[host].acquire()
