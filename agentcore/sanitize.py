# Makes arbitrary tool output JSON-safe and bounded in size. Every result
# that flows into the planner prompt goes through here first.

from __future__ import annotations
import json                                          # For safe_json.
from typing import Any                               # Type hints.

# Hard cap on any single string value. Prevents one huge page from
# blowing the model's context window.
_MAX = 200_000


def _coerce(x: Any, depth: int = 0) -> Any:
    # Recurse into containers with a depth guard so cyclic or deeply nested
    # structures cannot hang the process.
    if depth > 6:
        return str(x)[:1000]

    # Scalars pass through. Long strings get truncated at the cap.
    if x is None or isinstance(x, (bool, int, float)):
        return x
    if isinstance(x, str):
        return x if len(x) <= _MAX else x[:_MAX] + "...[truncated]"

    # Dicts: coerce keys to strings, cap entries, recurse.
    if isinstance(x, dict):
        return {str(k): _coerce(v, depth + 1) for k, v in list(x.items())[:500]}

    # Lists/tuples/sets: convert to list, cap entries, recurse.
    if isinstance(x, (list, tuple, set)):
        return [_coerce(v, depth + 1) for v in list(x)[:500]]

    # Anything else (custom objects, bytes, etc.): stringify with a cap.
    return str(x)[:4000]


def safe_json(obj: Any) -> str:
    # Serialize to JSON after coercion. default=str is a second safety net.
    return json.dumps(_coerce(obj), ensure_ascii=False, default=str)


def safe_dict(obj: Any) -> Any:
    # Same coercion without serializing. Use when you want the object back.
    return _coerce(obj)
