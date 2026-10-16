# Known-CVE matching. Compares fingerprint results against a local
# vulnerability table. Ships with a small seed; extend from NVD.

from __future__ import annotations
import json, os                                       # Load extra DB.
from packaging.version import Version, InvalidVersion  # Safe version compare.

# Minimal seed. For real use, download the NVD JSON feeds and point
# extra_db_path at a converted table. Format matches _SEED rows.
_SEED = [
    {"product": "nginx", "version_lt": "1.21.0", "cve": "CVE-2021-23017",
     "severity": "high", "note": "DNS resolver off-by-one"},
    {"product": "apache", "version_lt": "2.4.50", "cve": "CVE-2021-41773",
     "severity": "critical", "note": "path traversal"},
    {"product": "php", "version_lt": "8.1.0", "cve": "CVE-2021-21707",
     "severity": "medium", "note": "special character in filename"},
    {"product": "iis", "version_lt": "10.0", "cve": "CVE-2022-21907",
     "severity": "critical", "note": "HTTP trailer parsing RCE"},
]


def _lt(a: str, b: str) -> bool:
    # Compare versions, tolerating malformed strings. Returns False on
    # failure so a bad row never produces a false positive.
    try:
        return Version(a) < Version(b)
    except InvalidVersion:
        return False


def match(fingerprint: dict, extra_db_path: str | None = None) -> list[dict]:
    # Start with the seed, optionally append a bigger DB from disk.
    db = list(_SEED)
    if extra_db_path and os.path.exists(extra_db_path):
        db.extend(json.loads(open(extra_db_path).read()))

    out = []
    for product, version in fingerprint.items():
        # Skip "detected" without a version — cannot compare.
        if version == "detected":
            continue

        for row in db:
            if row["product"] != product:
                continue
            if _lt(version, row["version_lt"]):
                # This product version is below the fixed version.
                out.append({"product": product, "version": version, **row})

    return out
