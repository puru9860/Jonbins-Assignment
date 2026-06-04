from __future__ import annotations

from .config import Config
from .llm_client import LLMClient


class BudgetError(Exception):
    """Raised before a call the budget can't afford. Message is the stop reason."""


class BudgetEnforcer:
    """Hard limits on LLM call count and simulated cost, checked before each call."""

    def __init__(self, config: Config, llm: LLMClient):
        self.config = config
        self.llm = llm
        self.calls = 0
        self.cost = 0.0

    def budget_check(self, messages: list[dict]) -> int | None:
        """Check if a call with the given messages would fit the remaining budget, and return the max tokens it could use.
        Raises BudgetError if the call would exceed the budget."""
        c = self.config

        if self.calls >= c.max_llm_calls:
            raise BudgetError(f"hit LLM call limit ({c.max_llm_calls} calls)")

        remaining = c.max_cost_usd - self.cost
        input_cost = self.llm.estimate_cost(self.llm.count_input_tokens(messages), 0)
        if input_cost >= remaining:
            raise BudgetError(
                f"input would cost ${input_cost:.4f}, only ${remaining:.4f} of budget left"
            )

        if c.price_per_1k_output <= 0:
            return c.max_output_tokens

        affordable = int((remaining - input_cost) / c.price_per_1k_output * 1000)
        if affordable < c.min_output_tokens:
            raise BudgetError(
                f"only ${remaining - input_cost:.4f} left after input "
                f"-> {affordable} output tokens (< floor {c.min_output_tokens})"
            )

        return min(affordable, c.max_output_tokens)

    def record(self, input_tokens: int, output_tokens: int) -> None:
        """Charge the budget for a completed call using its actual usage."""
        self.calls += 1
        self.cost += self.llm.estimate_cost(input_tokens, output_tokens)
