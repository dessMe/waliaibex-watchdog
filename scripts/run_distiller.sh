#!/usr/bin/env bash
# Convenience launcher for the Rust distiller sidecar. Builds the
# release binary if it does not exist, then execs it. Run from repo
# root: ./scripts/run_distiller.sh
#
# Requirements: Rust toolchain (cargo). Install: https://rustup.rs

set -euo pipefail
# -e: exit on any error
# -u: error on undefined variables
# -o pipefail: a failure in any pipe stage fails the whole pipeline

# Resolve the script's own directory, so the relative paths below work
# no matter where the script is invoked from.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Move to the Rust crate directory.
cd "$SCRIPT_DIR/../rust/distiller"

# Check that cargo is on PATH.
if ! command -v cargo >/dev/null 2>&1; then
    echo "error: cargo not found. Install Rust: https://rustup.rs" >&2
    exit 1
fi

# Build if the release binary does not yet exist. Subsequent runs skip
# the build and start immediately.
if [ ! -x "./target/release/distiller-server" ]; then
    echo "[*] Building distiller (first run, this may take a minute)..."
    cargo build --release
fi

# Exec replaces this shell with the server, so Ctrl+C stops the server
# directly rather than killing a wrapper.
echo "[*] Starting distiller on 0.0.0.0:7080"
exec ./target/release/distiller-server
