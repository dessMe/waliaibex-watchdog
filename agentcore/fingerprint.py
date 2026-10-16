# Technology fingerprinting. Takes a response dict (from http_request)
# and returns a dict of detected technologies with versions where
# visible in headers or HTML.

from __future__ import annotations
import re                                             # Regex matching.

# Signature table: product -> list of regex patterns.
# Each pattern may have a capture group for the version.
_SIGNATURES = {
    "nginx":       [r"server:\s*nginx/?([\d\.]+)?"],
    "apache":      [r"server:\s*apache/?([\d\.]+)?"],
    "iis":         [r"server:\s*microsoft-iis/?([\d\.]+)?"],
    "cloudflare":  [r"server:\s*cloudflare", r"cf-ray:"],
    "express":     [r"x-powered-by:\s*express"],
    "php":         [r"x-powered-by:\s*php/?([\d\.]+)?"],
    "aspnet":      [r"x-aspnet-version:\s*([\d\.]+)"],
    "django":      [r"csrftoken=", r"__cfduid="],
    "rails":       [r"x-powered-by:\s*phusion passenger"],
    "react":       [r"data-reactroot", r"__REACT_DEVTOOLS"],
    "vue":         [r"data-v-[a-f0-9]{8}", r"__VUE__"],
    "angular":     [r"ng-version=", r"ng-app="],
    "nextjs":      [r"__NEXT_DATA__", r"/_next/static/"],
    "graphql":     [r'"data":\s*{\s*"__schema"'],
    "spring":      [r"x-application-context:"],
    "tomcat":      [r"server:\s*apache-coyote"],
}


def fingerprint(response: dict) -> dict:
    # Normalize headers to lowercase for matching.
    headers = {k.lower(): v for k, v in (response.get("headers") or {}).items()}

    # Body may be JSON or str. Force to str for regex.
    body = response.get("body") or ""
    if not isinstance(body, str):
        body = str(body)

    # Combine headers and body into one haystack. Cap body to 50 KB so
    # regex is fast on huge pages.
    haystack = "\n".join(f"{k}: {v}" for k, v in headers.items()) + "\n" + body[:50000]

    hits = {}
    for tech, pats in _SIGNATURES.items():
        for p in pats:
            m = re.search(p, haystack, re.IGNORECASE)
            if m:
                # If the pattern captured a version, keep it. Else "detected".
                hits[tech] = m.group(1) if m.groups() and m.group(1) else "detected"
                break

    return hits
