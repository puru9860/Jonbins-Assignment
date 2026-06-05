from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Config:

    model: str

    max_llm_calls: int
    max_cost_usd: float

    price_per_1k_input: float
    price_per_1k_output: float

    max_iterations: int
    tool_timeout_s: float
    max_observation_chars: int
    max_output_tokens: int
    min_output_tokens: int


def load_config() -> Config:
    return Config(
        model=os.getenv("LLM_MODEL", "nvidia_nim/nvidia/nemotron-3-nano-30b-a3b"),
        max_llm_calls=int(os.getenv("MAX_LLM_CALLS", 10)),
        max_cost_usd=float(os.getenv("MAX_COST_USD", 0.20)),
        price_per_1k_input=float(os.getenv("PRICE_PER_1K_INPUT", 0.01)),
        price_per_1k_output=float(os.getenv("PRICE_PER_1K_OUTPUT", 0.01)),
        max_iterations=int(os.getenv("MAX_ITERATIONS", 25)),
        tool_timeout_s=float(os.getenv("TOOL_TIMEOUT_S", 15.0)),
        max_observation_chars=int(os.getenv("MAX_OBSERVATION_CHARS", 2000)),
        max_output_tokens=int(os.getenv("MAX_OUTPUT_TOKENS", 1024)),
        min_output_tokens=int(os.getenv("MIN_OUTPUT_TOKENS", 64)),
    )
