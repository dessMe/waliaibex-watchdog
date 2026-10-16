# Bounty workflow entry point. Loads scope, runs recon, fingerprints,
# matches CVEs, checks exposed paths and headers, writes a report.

from __future__ import annotations
import asyncio, sys                                   # Runtime.
from agentcore.config import get_settings             # Config.
from agentcore.logging_setup import setup_logging     # Logs.
from agentcore.scope import Scope                     # Scope enforcement.
from agentcore.recon import Recon                     # Subdomain/URL enum.
from agentcore.fingerprint import fingerprint         # Tech detection.
from agentcore.cve_match import match as cve_match    # CVE matching.
from agentcore.passive_scan import PassiveScan        # Path/header checks.
from agentcore.finding import Finding                 # Finding records.
from agentcore.report import write_report             # Report writer.
from agentcore.tools_http import HttpTool              # HTTP requests.


async def run(program: str, scope_path: str, domain: str, out_dir: str):
    # Load config and turn on logging.
    s = get_settings()
    setup_logging(s.log_path)

    # Load scope from JSON. This is the only thing that decides what
    # the agent is allowed to touch.
    scope = Scope.from_file(scope_path)

    # HTTP tool at the scope's rate limit.
    http = HttpTool(rps=scope.max_rps)

    # Recon uses its own HTTP client (public services, low rps).
    recon = Recon(rps=scope.max_rps)

    # Passive scan uses the same http tool and scope.
    scanner = PassiveScan(http, scope)

    findings: list[Finding] = []

    # --- Step 1: passive recon ---
    print(f"[*] Recon: {domain}")
    enum = await recon.enumerate(domain)
    print(f"    subdomains: {len(enum['subdomains'])}")
    print(f"    historical urls: {len(enum['historical_urls'])}")
    print(f"    endpoints: {len(enum['endpoints'])}")

    # --- Step 2: fingerprint the apex ---
    base = f"https://{domain}"
    try:
        scope.check_url(base)                         # may raise; catch below
        r = await http.request("GET", base)
        fp = fingerprint(r)
        print(f"    fingerprint: {fp}")

        # Match against the CVE table.
        cv = cve_match(fp)
        for c in cv:
            findings.append(Finding(
                type="known_cve",
                target=domain,
                url=base,
                evidence=f"{c['product']} {c['version']} < {c['version_lt']}",
                severity=c["severity"],
                cve=c["cve"],
                notes=c["note"],
            ))
    except Exception as e:
        print(f"    fingerprint failed: {e}")

    # --- Step 3: passive scan of first 20 subdomains ---
    live = enum["subdomains"][:20]
    for sub in live:
        url = f"https://{sub}/"
        try:
            scope.check_url(url)
        except Exception:
            continue

        # Check exposed paths.
        for f in await scanner.check_paths(url):
            findings.append(Finding(
                type=f["type"], target=sub, url=f["url"],
                evidence=f["evidence"], severity=f.get("severity", "info"),
            ))

        # Check security headers.
        for f in await scanner.check_security_headers(url):
            findings.append(Finding(
                type=f["type"], target=sub, url=f["url"],
                evidence=f["evidence"], severity=f.get("severity", "info"),
            ))

    # --- Step 4: write the report ---
    path = write_report(findings, out_dir, program)
    print(f"[+] Report written: {path}")
    print(f"    findings: {len(findings)}")

    # Release HTTP clients.
    await http.aclose()
    await recon.aclose()


if __name__ == "__main__":
    # usage: python -m scripts.run_bounty <program> <scope.json> <domain> <out_dir>
    program = sys.argv[1]
    scope_path = sys.argv[2]
    domain = sys.argv[3]
    out_dir = sys.argv[4] if len(sys.argv) > 4 else f"reports/{program}"
    asyncio.run(run(program, scope_path, domain, out_dir))
