# Passive reconnaissance. Enumerates subdomains, historical URLs, and
# endpoints from public sources. Does not touch the target directly for
# subdomain enumeration — that is what "passive" means.

from __future__ import annotations
import re, asyncio                                     # Regex and concurrency.
from urllib.parse import urlparse                     # Path extraction.
import httpx                                          # Async HTTP.
from .sanitize import safe_dict                       # JSON-safe output.

# Regex for extracting endpoint-like strings from JavaScript.
# Matches both absolute URLs and relative paths.
_JS_ENDPOINT = re.compile(
    r"""(?:"|')((?:https?:)?//[^"'\s]{3,200}|/[a-zA-Z0-9_\-./]{2,200})(?:"|')"""
)

# Regex for absolute URLs anywhere in text.
_URL_IN_JS = re.compile(r"""https?://[a-zA-Z0-9\.\-_/:%\?#=&]{4,300}""")

# Regex for valid subdomain strings.
_SUBDOMAIN = re.compile(r"([a-zA-Z0-9\-_]{1,63}\.)+[a-zA-Z]{2,24}")


class Recon:
    def __init__(self, rps: float = 2.0):
        # Long-lived HTTP client. Low RPS because public services rate-limit.
        self._client = httpx.AsyncClient(
            timeout=20.0,
            headers={"User-Agent": "recon/0.1"},
        )

        # Concurrency limiter. Caps how many in-flight requests we send.
        self._sem = asyncio.Semaphore(int(rps * 2))

    async def crtsh_subdomains(self, domain: str) -> set[str]:
        # crt.sh is a public Certificate Transparency log search.
        # Every TLS cert issued for a domain is logged here. This is the
        # single best passive source for subdomains.
        url = f"https://crt.sh/?q=%25.{domain}&output=json"
        try:
            async with self._sem:
                r = await self._client.get(url)
                r.raise_for_status()
                rows = r.json()
        except Exception:
            # Network failure or rate limit. Return empty; caller continues.
            return set()

        subs = set()
        for row in rows:
            # name_value can contain multiple names separated by newlines.
            for name in (row.get("name_value") or "").splitlines():
                name = name.strip().lower().lstrip("*.")
                # Keep only valid subdomains of the target.
                if name.endswith(domain) and _SUBDOMAIN.fullmatch(name):
                    subs.add(name)
        return subs

    async def wayback_urls(self, domain: str, limit: int = 5000) -> set[str]:
        # The Wayback Machine CDX API returns every URL ever archived
        # for a domain. Historical endpoints frequently still exist.
        url = ("http://web.archive.org/cdx/search/cdx"
               f"?url=*.{domain}/*&output=json&fl=original&collapse=urlkey&limit={limit}")
        try:
            async with self._sem:
                r = await self._client.get(url)
                r.raise_for_status()
                rows = r.json()
        except Exception:
            return set()

        # First row is a header. Skip it.
        return {row[0] for row in rows[1:] if row}

    async def fetch_js_endpoints(self, js_urls: list[str]) -> set[str]:
        # Fetch JavaScript files and extract URL-like strings. Modern
        # SPAs put every API endpoint into a JS bundle.
        found: set[str] = set()

        async def _one(u):
            try:
                async with self._sem:
                    r = await self._client.get(u)
                if r.status_code == 200:
                    text = r.text
                    # Both endpoint-shaped strings and absolute URLs.
                    for m in _JS_ENDPOINT.finditer(text):
                        found.add(m.group(1))
                    for m in _URL_IN_JS.finditer(text):
                        found.add(m.group(0))
            except Exception:
                pass

        await asyncio.gather(*(_one(u) for u in js_urls))
        return found

    async def enumerate(self, domain: str) -> dict:
        # Run subdomain enumeration and wayback in sequence, then
        # extract unique paths from the wayback results.
        subs = await self.crtsh_subdomains(domain)
        wb = await self.wayback_urls(domain)

        endpoints = set()
        for u in list(wb)[:500]:
            endpoints.add(urlparse(u).path)

        # Return everything JSON-safe.
        return safe_dict({
            "domain": domain,
            "subdomains": sorted(subs),
            "historical_urls": sorted(wb)[:2000],
            "endpoints": sorted(endpoints),
        })

    async def aclose(self):
        # Release the HTTP client.
        await self._client.aclose()
