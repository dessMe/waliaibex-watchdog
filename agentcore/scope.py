# Hard scope enforcement. Every tool that makes a network request must
# consult this before sending anything. Rejects anything not explicitly
# in-scope. This is the boundary between "authorized testing" and "illegal."

from __future__ import annotations
import json                                           # Load scope.json.
from dataclasses import dataclass, field              # Structured scope.
from urllib.parse import urlparse                     # Host extraction.
from .errors import PolicyViolation                   # Raise on violation.


@dataclass
class Scope:
    # in_scope: list of hostnames the agent is allowed to touch.
    # out_of_scope: hosts explicitly forbidden (overrides in_scope).
    # allowed_methods: which HTTP verbs are permitted.
    # max_rps: requests per second cap, per host.
    # allow_subdomains: whether in_scope entries match their subdomains.
    in_scope: list[str] = field(default_factory=list)
    out_of_scope: list[str] = field(default_factory=list)
    allowed_methods: set[str] = field(default_factory=lambda: {"GET", "HEAD", "OPTIONS"})
    max_rps: float = 5.0
    allow_subdomains: bool = True

    def _norm(self, host: str) -> str:
        # Lowercase, strip wildcard prefix and trailing dot, for
        # consistent comparisons across "*.example.com" and "example.com."
        return host.strip().lower().lstrip("*.").rstrip(".")

    def _match(self, host: str, pattern: str) -> bool:
        # Normalize both sides before comparing.
        h = self._norm(host)
        p = self._norm(pattern)

        # Exact match.
        if h == p:
            return True

        # Subdomain match if enabled.
        if self.allow_subdomains and h.endswith("." + p):
            return True

        return False

    def check_url(self, url: str, method: str = "GET"):
        # Parse the URL and pull the hostname.
        u = urlparse(url)
        host = u.netloc.split(":")[0].lower()

        # Method check first. Reject anything not in the allowlist.
        if method.upper() not in self.allowed_methods:
            raise PolicyViolation(f"method not allowed: {method}")

        # Out-of-scope check overrides everything. If a host is explicitly
        # forbidden, reject even if it is also in-scope.
        for oos in self.out_of_scope:
            if self._match(host, oos):
                raise PolicyViolation(f"host explicitly out of scope: {host}")

        # If nothing is in scope, refuse all requests. This is a safety
        # default: an empty scope means "you have not defined anything
        # you are allowed to touch," so nothing is allowed.
        if not self.in_scope:
            raise PolicyViolation("no in-scope hosts defined")

        # Check the in-scope list.
        for ins in self.in_scope:
            if self._match(host, ins):
                return  # allowed

        # Not in any list. Reject.
        raise PolicyViolation(f"host not in scope: {host}")

    @classmethod
    def from_file(cls, path: str) -> "Scope":
        # Load scope from a JSON file. This is the canonical way to
        # configure the agent for a specific program.
        data = json.loads(open(path).read())
        return cls(
            in_scope=data.get("in_scope", []),
            out_of_scope=data.get("out_of_scope", []),
            allowed_methods=set(data.get("allowed_methods", ["GET", "HEAD", "OPTIONS"])),
            max_rps=float(data.get("max_rps", 5.0)),
            allow_subdomains=bool(data.get("allow_subdomains", True)),
        )
