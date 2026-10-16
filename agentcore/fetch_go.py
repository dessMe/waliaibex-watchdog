# Client for the Go fetcher sidecar. Sends HTTP requests through a
# fasthttp-based service for higher concurrency than Python's httpx.
# Activates when the sidecar is running on the configured URL.

from __future__ import annotations
import httpx                                          # Async HTTP.
from .errors import TransientError                    # Retryable failure.
from .sanitize import safe_dict                       # JSON-safe output.


class GoFetcher:
    def __init__(self, base_url: str = "http://localhost:7090", timeout: float = 30.0):
        # Strip trailing slash for consistent joins.
        self.base = base_url.rstrip("/")

        # Client timeout is set slightly longer than the per-request
        # timeout we send to the sidecar, so the sidecar always decides
        # first whether a request fails.
        self._client = httpx.AsyncClient(timeout=timeout)

    async def request(
        self, method: str, url: str,
        headers: dict | None = None,
        data: str | None = None,
        timeout_ms: int = 20000,
    ) -> dict:
        # Build the payload the Go service expects.
        payload = {
            "method": method.upper(),
            "url": url,
            "headers": headers or {},
            "body": data or "",
            "timeout_ms": timeout_ms,
        }

        # POST to the fetcher.
        try:
            r = await self._client.post(f"{self.base}/fetch", json=payload)
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise TransientError(f"fetcher error: {e}") from e

        # Parse the response. If the sidecar reported an error inline,
        # raise a TransientError so the caller's retry logic can act.
        d = r.json()
        if d.get("error"):
            raise TransientError(d["error"])

        # Coerce to JSON-safe primitives before returning.
        return safe_dict(d)

    async def aclose(self):
        # Release the connection pool.
        await self._client.aclose()
