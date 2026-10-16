# Binds the agent to any OpenAI-compatible chat completion endpoint.
# The system prompt is the single most important string in the whole repo.

from __future__ import annotations
import httpx                                          # Async HTTP client.
from .config import Settings                          # Runtime config.
from .errors import TransientError                    # Retryable failure.

# The prompt that shapes every planner decision. Edit with care; small
# changes here change agent behavior more than any code change elsewhere.
SYSTEM_PROMPT = """You are an autonomous web/API agent.
Reply ONLY with a single JSON object, no prose, no markdown fences:
{"thought":"...","tool":"name or null","args":{...},"final":false}

Rules:
- Exactly one tool call per turn.
- Use only tool names from the provided list.
- If the goal is achieved, set tool=null and final=true, and place the answer in "thought".
- If you need to reason without calling a tool, set tool=null and final=false.
- Never echo secrets you have not been given.
"""


class Planner:
    def __init__(self, settings: Settings):
        # Store config values so we do not re-read settings on each call.
        self.base = settings.llm_base.rstrip("/")
        self.key = settings.llm_key
        self.model = settings.llm_model

        # One long-lived client so TCP connections are reused across calls.
        self._client = httpx.AsyncClient(timeout=120.0)

    async def __call__(self, prompt: str) -> str:
        # Build the OpenAI-style request body.
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,                       # Low temperature = more deterministic.
            "response_format": {"type": "json_object"},  # Ask the server for JSON.
        }

        # POST it. Any HTTP-level error becomes a TransientError so the
        # agent loop can retry after a short backoff.
        try:
            r = await self._client.post(
                f"{self.base}/chat/completions",
                headers={"Authorization": f"Bearer {self.key}"},
                json=payload,
            )
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise TransientError(f"planner HTTP error: {e}") from e

        # Extract the assistant text from the OpenAI response shape.
        data = r.json()
        return data["choices"][0]["message"]["content"]

    async def aclose(self):
        # Release the underlying connection pool.
        await self._client.aclose()
