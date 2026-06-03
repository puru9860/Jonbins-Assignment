from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import litellm
from litellm import completion

from .config import Config

litellm.drop_params = True


@dataclass
class LLMResult:
    text: str | None
    input_tokens: int
    output_tokens: int
    message: Any = field(repr=False)


class LLMClient:
    def __init__(self, config: Config):
        self.config = config

    def complete(
        self,
        messages: list[dict],
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> LLMResult:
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
