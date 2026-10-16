# Client for the Rust distiller sidecar. Posts HTML, receives distilled
# text. Faster than the Python distiller for large pages. Activates when
# the sidecar is running on the configured URL.

from __future__ import annotations
import httpx                                          # Async HTTP.
from .errors import TransientError                    # Retryable failure.


class RustDistiller:
    def __init__(self, base_url: str = "http://localhost:7080"):
        # Strip trailing slash so URL joins are consistent.
        self.base = base_url.rstrip("/")

        # Short timeout: the sidecar is local and fast. If it does not
        # respond in 10 seconds, something is wrong and we want to fall
        # back to the Python distiller quickly.
        self._client = httpx.AsyncClient(timeout=10.0)

    async def distill(self, html: str, max_chars: int = 60_000) -> str:
        # POST the HTML to the sidecar's /distill endpoint.
        try:
            r = await self._client.post(
                f"{self.base}/distill",
                json={"html": html, "max_chars": max_chars},
            )
            r.raise_for_status()
        except httpx.HTTPError as e:
            # Any network or HTTP failure becomes retryable.
            raise TransientError(f"distiller error: {e}") from e

        # Sidecar returns {"text": "...", "bytes_in": N, "bytes_out": M}.
        return r.json()["text"]

    async def aclose(self):
        # Release the connection pool.
        await self._client.aclose()
