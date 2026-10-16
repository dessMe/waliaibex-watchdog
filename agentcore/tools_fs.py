# Filesystem tools. All operations are sandboxed to a single root
# directory. Path traversal out of the sandbox is refused.

from __future__ import annotations
import os                                             # Env var and paths.
from pathlib import Path                              # Path operations.

# Sandbox root. Defaults to ./workspace. Resolved to an absolute path
# so all checks compare absolute-to-absolute.
SANDBOX = Path(os.environ.get("AGENT_FS_ROOT", "./workspace")).resolve()

# Ensure the sandbox exists at import time.
SANDBOX.mkdir(parents=True, exist_ok=True)


def _safe(p: str) -> Path:
    # Join the requested path with the sandbox root, then resolve.
    # resolve() collapses .. and symlinks so a crafted path cannot
    # escape. Compare the result against the sandbox prefix.
    target = (SANDBOX / p).resolve()
    if not str(target).startswith(str(SANDBOX)):
        raise PermissionError(f"path escapes sandbox: {p}")
    return target


def fs_read(path: str) -> dict:
    # Read a file, capped at 200 KB. Decode errors are replaced rather
    # than raised, so binary files do not crash the agent.
    p = _safe(path)
    return {
        "path": str(p),
        "content": p.read_text(encoding="utf-8", errors="replace")[:200_000],
    }


def fs_write(path: str, content: str) -> dict:
    # Create parent directories as needed, then write the file.
    p = _safe(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return {"path": str(p), "bytes": len(content)}


def fs_list(path: str = ".") -> dict:
    # List directory entries, sorted for stable output.
    p = _safe(path)
    return {"path": str(p), "entries": sorted(x.name for x in p.iterdir())}


# Schemas for the planner.
FS_SCHEMAS = {
    "fs_read": {
        "type": "object",
        "properties": {"path": {"type": "string"}},
        "required": ["path"],
    },
    "fs_write": {
        "type": "object",
        "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
        "required": ["path", "content"],
    },
    "fs_list": {
        "type": "object",
        "properties": {"path": {"type": "string"}},
    },
}
