# The HTTP tool. Rate-limited, retried, sanitized. This is the workhorse.

from __future__ import annotations
import httpx                                          # Async HTTP.
from .ratelimit import HostRateLimiter                # Per-host throttle.
from .retry import with_retries                       # Backoff wrapper.
from .errors import TransientError                    # Retryable failure.
from .sanitize import safe_dict                       # JSON-safe output.


class HttpTool:
    def __init__(self, rps: float = 5.0):
        # One client for the whole process. Reuses connections.
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(20.0),
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (AgentCore/0.1)"},
        )

        # One rate limiter shared by all requests.
        self._limiter = HostRateLimiter(rps)

    async def request(
        self, method: str, url: str,
        headers: dict | None = None, params: dict | None = None,
        json_body=None, data=None, cookies: dict | None = None,
    ) -> dict:
        # Inner function so we can pass it to the retry wrapper.
        async def _do():
            # Throttle before every attempt.
            await self._limiter.acquire(url)

            # Fire the request.
            r = await self._client.request(
                method, url, headers=headers, params=params,
                json=json_body, data=data, cookies=cookies,
            )

            # 5xx and 429 are retryable. Everything else is a real response.
            if r.status_code >= 500 or r.status_code == 429:
                raise TransientError(f"HTTP {r.status_code} from {url}")

            # Decide how to read the body based on content-type.
            ct = r.headers.get("content-type", "")
            try:
                body = r.json() if "json" in ct else r.text
            except Exception:
                body = r.text

            # Coerce everything to JSON-safe primitives before returning.
            return safe_dict({
                "status": r.status_code,
                "headers": dict(r.headers),
                "url": str(r.url),
                "body": body,
            })

        # Run with retries. TransientError triggers backoff.
        return await with_retries(_do)

    async def aclose(self):
        # Shut down the connection pool.
        await self._client.aclose()


# JSON schema for the planner. Describes every accepted argument.
HTTP_SCHEMA = {
    "type": "object",
    "properties": {
        "method": {"type": "string",
                   "enum": ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]},
        "url": {"type": "string"},
        "headers": {"type": "object"},
        "params": {"type": "object"},
        "json_body": {"type": "object"},
        "data": {"type": "object"},
        "cookies": {"type": "object"},
    },
    "required": ["method", "url"],
}
