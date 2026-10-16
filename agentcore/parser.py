# Robust parser for planner output. Handles the three ways LLMs mangle JSON:
# markdown fences, trailing commas, single-quoted strings.

from __future__ import annotations
import json, re                                       # Parsing and regex.
from .errors import ParseError                        # Raise our own type.

# Match ```json ... ``` or ``` ... ``` fences.
_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def _extract(raw: str) -> str:
    # First try to pull the fenced block.
    m = _FENCE.search(raw)
    if m:
        return m.group(1).strip()

    # Otherwise, take everything between the first { and the last }.
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end != -1 and end > start:
        return raw[start:end + 1]

    # Nothing useful. Return the string; the JSON parser will fail loudly.
    return raw.strip()


def _repair(s: str) -> str:
    # Collapse newlines so "key": \n value does not break parsing.
    s = s.replace("\n", " ")

    # Remove trailing commas before } or ].
    s = re.sub(r",\s*([}\]])", r"\1", s)

    # Convert single-quoted strings to double-quoted (naive but effective).
    s = re.sub(r"'([^']*)'", r'"\1"', s)
    return s


def parse_planner_output(raw: str) -> dict:
    # Empty input is a transient failure; the loop will retry.
    if raw is None:
        raise ParseError("empty planner output")

    # Strip fences and pull the JSON body.
    text = _extract(raw)

    # First parse attempt on the raw text.
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        # Second attempt after running the repair pass.
        try:
            obj = json.loads(_repair(text))
        except json.JSONDecodeError as e:
            # Give up. Raise with a snippet for diagnostics.
            raise ParseError(f"cannot parse planner output: {e} :: {text[:200]}") from e

    # The planner must return an object, not an array or scalar.
    if not isinstance(obj, dict):
        raise ParseError("planner output is not an object")

    # Fill in missing required keys with safe defaults.
    obj.setdefault("thought", "")
    obj.setdefault("tool", None)
    obj.setdefault("args", {})
    obj.setdefault("final", False)

    # args must be a dict. If the planner sent a list or string, replace it.
    if not isinstance(obj["args"], dict):
        obj["args"] = {}

    return obj
