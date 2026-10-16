# Token and cost budget enforcement. Every planner call charges against
# the per-task USD ceiling; exceeding it raises FatalError.

from __future__ import annotations
from dataclasses import dataclass, field              # Simple mutable state.
from .errors import FatalError                        # We raise this on overrun.

# Prices in USD per 1k tokens, as (input, output). Replace with real
# numbers for whatever model you use. This is a rough guard, not billing.
_PRICE = {
    "gpt-4o-mini": (0.00015, 0.0006),
    "gpt-4o": (0.005, 0.015),
    "default": (0.001, 0.002),
}


@dataclass
class Governor:
    max_usd: float                                    # Per-task budget.
    used_usd: float = 0.0                             # Running total.
    calls: int = 0                                    # Number of LLM calls.

    def estimate(self, model: str, prompt_tokens: int, completion_tokens: int) -> float:
        # Look up per-1k prices for the model, falling back to default.
        pin, pout = _PRICE.get(model, _PRICE["default"])

        # Cost = input_tokens/1000 * in_price + output_tokens/1000 * out_price.
        return (prompt_tokens / 1000) * pin + (completion_tokens / 1000) * pout

    def charge(self, model: str, prompt_tokens: int, completion_tokens: int):
        # Add this call's cost to the running total.
        cost = self.estimate(model, prompt_tokens, completion_tokens)
        self.used_usd += cost
        self.calls += 1

        # Hard stop when the budget is blown. No soft warnings.
        if self.used_usd > self.max_usd:
            raise FatalError(f"budget exceeded: ${self.used_usd:.4f} > ${self.max_usd:.2f}")

    @staticmethod
    def rough_tokens(text: str) -> int:
        # Cheap estimate: ~4 characters per token. Good enough for budget
        # guards. Not accurate enough for billing.
        return max(1, len(text) // 4)
