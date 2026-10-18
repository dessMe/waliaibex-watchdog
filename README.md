# waliaibex-auto-pen
Backend Web/API framework for an AI-driven security reconnaissance and reporting agent.
### Directory roles

- `agentcore/agentcore/` — the importable Python package. Every module the
  agent uses at runtime lives here.
- `scripts/` — runnable entry points. Invoked as `python -m scripts.<name>`.
- `tests/` — pytest suite. Runs offline by default; live network tests are
  opt-in via `pytest -m network`.
- `rust/` and `go/` — optional sidecars. Build them only if the pure-Python
  path is too slow for your workload.
- Directories not in the tree above (`logs/`, `checkpoints/`, `reports/`,
  `workspace/`) are created at runtime and never committed.



   ## Project layout

    agentcore/
    │
    ├── README.md                          This file.
    ├── pyproject.toml                     Package metadata and dependencies.
    ├── .env.example                       Config template — copy to .env.
    ├── .gitignore                         Files git must never track.
    ├── Dockerfile                         Python agent container.
    ├── Dockerfile.rust                    Rust distiller container.
    ├── Dockerfile.go                      Go fetcher container.
    ├── docker-compose.yml                 Multi-service deployment.
    ├── scope.json                         Allowed/denied hosts — edit before use.
    │
    ├── agentcore/                         Python package (importable).
    │   ├── __init__.py                    Package version marker.
    │   ├── config.py                      Settings loader (.env aware).
    │   ├── logging_setup.py               Structured JSON logging.
    │   ├── errors.py                      Exception hierarchy.
    │   ├── sanitize.py                    JSON-safe output coercion.
    │   ├── parser.py                      Robust planner-output parser.
    │   ├── planner.py                     LLM binding (OpenAI-compatible).
    │   ├── ratelimit.py                   Per-host token bucket.
    │   ├── retry.py                       Exponential backoff wrapper.
    │   ├── governor.py                    Token and USD budget guard.
    │   ├── tools.py                       Tool registry and dispatch.
    │   ├── tools_http.py                  HTTP request tool.
    │   ├── tools_browser.py               Playwright browser tool.
    │   ├── tools_fs.py                    Sandboxed filesystem tools.
    │   ├── checkpoint.py                  Task persistence.
    │   ├── memory.py                      Vector + episodic memory.
    │   ├── observer.py                    Step observer.
    │   ├── agent.py                       The agent loop.
    │   ├── scope.py                       Scope enforcement.
    │   ├── recon.py                       Subdomain and endpoint enumeration.
    │   ├── fingerprint.py                 Tech stack detection.
    │   ├── cve_match.py                   Known-CVE matching.
    │   ├── passive_scan.py                Exposed-path and header checks.
    │   ├── finding.py                     Structured finding record.
    │   ├── report.py                      Markdown and JSON report writer.
    │   ├── distill.py                     HTML to text (Python).
    │   ├── distill_rs.py                  HTML to text (Rust sidecar client).
    │   ├── fetch_go.py                    High-concurrency fetcher (Go sidecar client).
    │   ├── openapi_loader.py              OpenAPI spec to tool registry.
    │   ├── subagent.py                    Parallel sub-agent spawning.
    │   └── auth_vault.py                  Credential vault (JSON, 0600).
    │
    ├── scripts/                           Runnable entry points.
    │   ├── __init__.py                    Package marker.
    │   ├── run.py                         General-purpose agent run.
    │   ├── run_bounty.py                  Recon and triage workflow.
    │   ├── mock_server.py                 Local test server.
    │   ├── run_distiller.sh               Launch the Rust sidecar.
    │   └── run_fetcher.sh                 Launch the Go sidecar.
    │
    ├── tests/                             Pytest suite (offline by default).
    │   ├── __init__.py                    Package marker.
    │   ├── conftest.py                    Shared fixtures and env setup.
    │   ├── test_parser.py                 Planner-output parser tests.
    │   ├── test_http_tool.py              HTTP tool tests.
    │   ├── test_agent_loop.py             Agent loop control-flow tests.
    │   ├── test_checkpoint.py             Checkpoint persistence tests.
    │   └── test_scope.py                  Scope enforcement tests.
    │
    ├── rust/
    │   └── distiller/                     Rust distiller sidecar.
    │       ├── Cargo.toml                 Rust manifest.
    │       └── src/
    │           ├── lib.rs                 distill() function and tests.
    │           └── main.rs                HTTP server wrapping distill().
    │
    ├── go/
    │   └── fetcher/                       Go fetcher sidecar.
    │       ├── go.mod                     Module definition.
    │       ├── go.sum                     Dependency checksums (generated).
    │       └── main.go                    HTTP server using fasthttp.
    │
    ├── logs/                              Runtime logs (gitignored).
    ├── checkpoints/                       Task state (gitignored).
    ├── reports/                           Generated reports (gitignored).
    └── workspace/                         FS tool sandbox (gitignored).

  
   ### File count

| Group | Count |
|---|---|
| Python package modules | 34 |
| Scripts | 6 |
| Tests | 7 |
| Rust sidecar | 4 |
| Go sidecar | 3 |
| Root config and deploy | 9 |
| **Total** | **63** |

(The count includes `go.sum`, generated by `go mod tidy`, and the
`.gitignore`/`README.md` that ship with every repo.)
