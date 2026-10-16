# Passive scanning. Checks for commonly exposed paths and missing
# security headers. Nothing here sends payloads or attempts exploitation.
# Everything is a plain GET.

from __future__ import annotations
import asyncio                                        # If you parallelize later.
from urllib.parse import urljoin                      # Path joining.
from .errors import PolicyViolation                   # Scope rejection.

# Common paths that should not be public. Each one is a URL path, not
# a payload. Just a GET.
SENSITIVE_PATHS = [
    "/.env", "/.git/config", "/.git/HEAD", "/.svn/entries",
    "/wp-config.php.bak", "/config.php.bak", "/.DS_Store",
    "/server-status", "/server-info", "/phpinfo.php",
    "/actuator/env", "/actuator/health", "/actuator/mappings",
    "/api/swagger.json", "/swagger.json", "/openapi.json",
    "/.well-known/security.txt",
]


class PassiveScan:
    def __init__(self, http_tool, scope):
        # The http_tool does the actual requests; scope enforces boundaries.
        self.http = http_tool
        self.scope = scope

    async def check_paths(self, base_url: str, paths: list[str] | None = None) -> list[dict]:
        # Walk every candidate path and GET it.
        findings = []
        paths = paths or SENSITIVE_PATHS

        for p in paths:
            url = urljoin(base_url.rstrip("/") + "/", p.lstrip("/"))

            # Check scope before every request. Never skip this.
            try:
                self.scope.check_url(url, "GET")
            except PolicyViolation:
                continue

            try:
                r = await self.http.request("GET", url)
            except Exception:
                continue

            status = r.get("status", 0)
            body = r.get("body") or ""
            size = len(body) if isinstance(body, str) else 0

            # 200 with content on a sensitive path is a finding.
            if status == 200 and size > 0 and p in (
                "/.env", "/.git/config", "/actuator/env", "/phpinfo.php"
            ):
                findings.append({
                    "type": "sensitive_exposure",
                    "url": url,
                    "evidence": f"HTTP 200, {size} bytes",
                    "severity": "high",
                })

            # Exposed API schemas are informational but useful.
            elif status == 200 and p in (
                "/swagger.json", "/openapi.json", "/api/swagger.json"
            ):
                findings.append({
                    "type": "api_schema_exposed",
                    "url": url,
                    "evidence": f"HTTP 200, {size} bytes",
                    "severity": "info",
                })

        return findings

    async def check_security_headers(self, base_url: str) -> list[dict]:
        # Fetch once and inspect response headers.
        try:
            self.scope.check_url(base_url, "GET")
            r = await self.http.request("GET", base_url)
        except Exception:
            return []

        headers = {k.lower(): v for k, v in (r.get("headers") or {}).items()}

        # Headers that should be present on any modern site.
        want = [
            "strict-transport-security",
            "content-security-policy",
            "x-content-type-options",
            "x-frame-options",
            "referrer-policy",
            "permissions-policy",
        ]
        missing = [h for h in want if h not in headers]

        if not missing:
            return []

        return [{
            "type": "missing_security_headers",
            "url": base_url,
            "evidence": "missing: " + ", ".join(missing),
            "severity": "low",
        }]
