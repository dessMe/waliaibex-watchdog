# Tool registry. The only way the planner can reach code is by naming
# a tool that is registered here. Unknown names are rejected.

from __future__ import annotations
import asyncio, inspect                               # For sync/async dispatch.
from typing import Any, Callable                      # Type hints.
from .errors import ToolNotFound, PolicyViolation     # Our exception types.


class ToolRegistry:
    def __init__(self, allow_hosts: list[str] | None = None):
        # name -> {"fn": callable, "schema": JSON schema, "danger": label}
        self._tools: dict[str, dict] = {}

        # Optional allowlist of hosts. Empty means no restriction here;
        # use the Scope object for real scope enforcement.
        self.allow_hosts = allow_hosts or []

    def register(self, name: str, fn: Callable, schema: dict, danger: str = "safe"):
        # Register a tool under a name. The schema is what the planner sees.
        self._tools[name] = {"fn": fn, "schema": schema, "danger": danger}

    def has(self, name: str) -> bool:
        # Cheap existence check used by the agent loop before calling.
        return name in self._tools

    def spec(self):
        # Return the list the planner prompt includes. Only name, schema,
        # danger. The callable is never exposed to the model.
        return [{"name": n, "schema": t["schema"], "danger": t["danger"]}
                for n, t in self._tools.items()]

    def _check_policy(self, name: str, args: dict):
        # If an allowlist is set, any URL argument must match it.
        url = args.get("url") if isinstance(args, dict) else None
        if url and self.allow_hosts:
            from urllib.parse import urlparse
            host = urlparse(url).netloc.lower()
            if not any(host == h or host.endswith("." + h) for h in self.allow_hosts):
                raise PolicyViolation(f"host not allowed: {host}")

    async def call(self, name: str, args: dict) -> Any:
        # Reject unknown tool names before doing anything else.
        if name not in self._tools:
            raise ToolNotFound(name)

        # Enforce allowlist policy.
        self._check_policy(name, args)

        # Grab the function and dispatch. Async functions are awaited
        # directly; sync functions run in a thread so they do not block
        # the event loop.
        fn = self._tools[name]["fn"]
        if inspect.iscoroutinefunction(fn):
            return await fn(**args)
        return await asyncio.get_running_loop().run_in_executor(None, lambda: fn(**args))
