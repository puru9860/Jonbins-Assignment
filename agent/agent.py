from __future__ import annotations

import json
from dataclasses import dataclass, field

from .config import Config
from .llm_client import LLMClient

JSON_FORMAT = {"type": "json_object"}

SYSTEM_PROMPT = """You are a ReAct agent. You solve a task by reasoning step by step \
and then giving a final answer.

On every turn respond with ONLY a JSON object, no prose around it:

  {
    "thought": "<your reasoning about what to do next>",
    "action": "<one of: continue, finish>",
    "answer": "<final answer — required only when action is 'finish'>"
  }

Rules:
- Use "continue" to think another step.
- Use "finish" with a complete "answer" as soon as you can answer. Don't pad with extra steps."""

CONTINUE_PROMPT = "Noted. Continue, or finish if you can now answer."


@dataclass
class Step:
    n: int
    thought: str | None
    action: str | None
    answer: str | None


@dataclass
class Result:
    task: str
    answer: str | None = None
    steps: list[Step] = field(default_factory=list)
    llm_calls: int = 0
    stop_reason: str = "unfinished"


def _parse(text: str | None) -> dict:
    """Parse JSON object from the model's response"""
    if not text:
        return {"thought": None, "action": "finish", "answer": ""}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                pass
        return {"thought": text, "action": "finish", "answer": text}


class Agent:
    def __init__(self, config: Config, llm: LLMClient | None = None):
        self.config = config
        self.llm = llm or LLMClient(config)

    def run(self, task: str) -> Result:
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Task: {task}"},
        ]
        result = Result(task=task)

        for n in range(1, self.config.max_iterations + 1):
            res = self.llm.complete(messages, response_format=JSON_FORMAT)
            result.llm_calls += 1

            parsed = _parse(res.text)
            action = (parsed.get("action") or "finish").lower()
            result.steps.append(
                Step(
                    n=n,
                    thought=parsed.get("thought"),
                    action=action,
                    answer=parsed.get("answer"),
                )
            )
            messages.append({"role": "assistant", "content": res.text or ""})

            if action == "finish":
                result.answer = parsed.get("answer")
                result.stop_reason = "finished"
                return result

            messages.append({"role": "user", "content": CONTINUE_PROMPT})

        result.stop_reason = "max_iterations"
        result.answer = result.steps[-1].thought if result.steps else None
        return result
