from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import litellm
from litellm import completion, token_counter

from .config import Config

litellm.drop_params = True


@dataclass
class LLMResult:
    text: str | None
    input_tokens: int
    output_tokens: int
    message: Any = field(repr=False)


class LLMClient:
    """litellm wrapper with token counting and cost estimation."""

    def __init__(self, config: Config):
        self.config = config

    def count_input_tokens(self, messages: list[dict]) -> int:
        return token_counter(model=self.config.model, messages=messages)

    def estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        c = self.config
        return (input_tokens * c.price_per_1k_input + output_tokens * c.price_per_1k_output) / 1000

    def complete(
        self,
        messages: list[dict],
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> LLMResult:
        """Call the model and return the result with token usage."""
        resp = completion(
            model=self.config.model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=0,
            response_format=response_format,
        )
        msg = resp.choices[0].message
        usage = resp.usage

        return LLMResult(
            text=msg.content,
            input_tokens=usage.prompt_tokens,
            output_tokens=usage.completion_tokens,
            message=msg,
        )
