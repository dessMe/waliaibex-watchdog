# OpenAPI to tool registry loader. Takes an OpenAPI spec, produces one
# tool per operation, registers them. The planner then sees every
# endpoint as a callable tool with a proper schema.

from __future__ import annotations
import re                                             # Name sanitization.
from urllib.parse import urljoin                      # URL joining.


def _safe_name(s: str) -> str:
    # Turn arbitrary operationIds into valid Python-identifier-ish names.
    # Non-alphanumeric runs become underscores.
    return re.sub(r"[^a-zA-Z0-9_]", "_", s).strip("_").lower()


def load_openapi(spec: dict, base_url: str, http_tool) -> list[tuple[str, dict, dict]]:
    # Return [(name, schema, callable), ...]. Caller registers each one.
    out: list[tuple[str, dict, dict]] = []

    # spec["paths"] maps "/path" -> {"get": {...}, "post": {...}, ...}
    for path, ops in (spec.get("paths") or {}).items():
        for method, op in ops.items():
            # Only HTTP verbs we handle.
            if method.lower() not in {"get", "post", "put", "patch", "delete"}:
                continue

            # Name from operationId, or a synthesized one.
            op_id = op.get("operationId") or f"{method}_{path}"
            name = _safe_name(op_id)

            # Full URL for this operation.
            url = urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))
            method_upper = method.upper()

            # Build a JSON schema from the operation parameters.
            params = op.get("parameters", []) or []
            props: dict = {}
            required: list[str] = []
            param_names: list[str] = []
            for p in params:
                pname = p.get("name")
                if not pname:
                    continue
                param_names.append(pname)
                # Assume string unless a schema says otherwise.
                props[pname] = {"type": p.get("schema", {}).get("type", "string")}
                if p.get("required"):
                    required.append(pname)

            schema = {"type": "object", "properties": props, "required": required}

            # The callable. Closes over url, method, param_names.
            def make(url=url, method=method_upper, names=list(param_names)):
                async def _call(**kwargs):
                    # Query params come from named arguments.
                    query = {k: kwargs[k] for k in names if k in kwargs}
                    # Body comes from a "body" kwarg if provided.
                    body = kwargs.get("body")
                    return await http_tool.request(
                        method,
                        url,
                        params=query,
                        json_body=body if method != "GET" else None,
                    )
                return _call

            out.append((name, schema, make()))

    return out


def register_openapi(registry, spec: dict, base_url: str, http_tool) -> list[str]:
    # Convenience: register every operation onto a ToolRegistry.
    names = []
    for name, schema, call in load_openapi(spec, base_url, http_tool):
        registry.register(name, call, schema)
        names.append(name)
    return names
