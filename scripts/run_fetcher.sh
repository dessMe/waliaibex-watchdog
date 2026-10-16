#!/usr/bin/env bash
# Convenience launcher for the Go fetcher sidecar. Builds the binary if
# it does not exist, then execs it. Run from repo root:
# ./scripts/run_fetcher.sh
#
# Requirements: Go toolchain (1.22+). Install: https://go.dev/dl

set -euo pipefail
# Same strict-mode flags as run_distiller.sh.

# Resolve the script's own directory.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Move to the Go module directory.
cd "$SCRIPT_DIR/../go/fetcher"

# Check that go is on PATH.
if ! command -v go >/dev/null 2>&1; then
    echo "error: go not found. Install Go: https://go.dev/dl" >&2
    exit 1
fi

# Ensure dependencies are resolved. Writes go.sum on first run.
# This is idempotent: if go.sum already exists and matches go.mod,
# nothing changes.
go mod tidy

# Build if the binary does not exist.
if [ ! -x "./fetcher-server" ]; then
    echo "[*] Building fetcher..."
    go build -o fetcher-server .
fi

# Exec the server so it becomes the foreground process.
echo "[*] Starting fetcher on 0.0.0.0:7090"
exec ./fetcher-server
