from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

from . import prompts
from .budget import BudgetEnforcer, BudgetError
from .config import Config
from .llm_client import LLMClient
from .prompts import SYSTEM_PROMPT, REPLAN_PROMPT
from .tools.base import Tool
from .tools.registry import ToolRegistry


@dataclass
class Step:
    n: int
    thought: str | None
    action: str | None
    args: dict | None
    answer: str | None
    observation: str | None
    replanned: bool = False


@dataclass
class Result:
    task: str
    answer: str | None = None
    steps: list[Step] = field(default_factory=list)
    llm_calls: int = 0
    total_cost: float = 0.0
    stop_reason: str = "unfinished"


def _tool_call_key(action: str, args: dict) -> str:
    """Identity of a tool call, used to detect a blind retry."""
    return action + "|" + json.dumps(args, sort_keys=True, default=str)


def _parse(text: str | None) -> dict:
    """Parse the model's JSON envelope, tolerating prose around it or a doubly-wrapped object."""
    if not text:
        return {"thought": None, "action": "finish", "answer": ""}
    obj = None
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            try:
                obj = json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                pass
    if not isinstance(obj, dict):
        return {"thought": text, "action": "finish", "answer": text}
    # Some models nest the whole envelope inside "thought" — unwrap it once.
    inner = obj.get("thought")
    if isinstance(inner, str) and '"action"' in inner:
        try:
            nested = json.loads(inner)
            if isinstance(nested, dict) and "action" in nested:
                return nested
        except json.JSONDecodeError:
            pass
    return obj


class Agent:
    """ReAct agent: loops the LLM over think/act/observe until it finishes or a limit hits."""

    def __init__(
        self,
        config: Config,
        tools: list[Tool] | None = None,
        llm: LLMClient | None = None,
    ):
        self.config = config
        self.llm = llm or LLMClient(config)
        self.registry = ToolRegistry(config.tool_timeout_s)
        for tool in tools or []:
            self.registry.register(tool)

    def _actions(self) -> list[str]:
        return self.registry.names() + ["finish"]

    def _system_prompt(self) -> str:
        return SYSTEM_PROMPT.format(
            today=datetime.now().strftime("%Y-%m-%d"),
            tool_catalog=self.registry.catalog(),
            action_list=", ".join(self._actions()),
        )

    def run(self, task: str, on_step: Callable[[Step], None] | None = None) -> Result:
        """Run the loop on a task until it finishes or hits a budget/iteration limit."""
        messages = [
            {"role": "system", "content": self._system_prompt()},
            {"role": "user", "content": f"Task: {task}"},
        ]
        result = Result(task=task)
        response_format = prompts.response_format(self._actions())
        budget = BudgetEnforcer(self.config, self.llm)
        seen: set[str] = set()

        for n in range(1, self.config.max_iterations + 1):
            try:
                max_tokens = budget.budget_check(messages)
            except BudgetError as exc:
                result.stop_reason = f"budget: {exc}"
                result.answer = result.steps[-1].thought if result.steps else None
                return result

            res = self.llm.complete(
                messages, max_tokens=max_tokens, response_format=response_format
            )
            budget.record(res.input_tokens, res.output_tokens)
            result.llm_calls = budget.calls
            result.total_cost = budget.cost

            parsed = _parse(res.text)
            action = (parsed.get("action") or "finish").lower()
            args = parsed.get("args") if isinstance(parsed.get("args"), dict) else {}

            step = Step(
                n=n,
                thought=parsed.get("thought"),
                action=action,
                args=args,
                answer=parsed.get("answer"),
                observation=None,
            )
            result.steps.append(step)
            messages.append({"role": "assistant", "content": res.text or ""})

            if action == "finish":
                # Fall back to the thought when the model finishes without an answer.
                result.answer = parsed.get("answer") or parsed.get("thought")
                result.stop_reason = "finished"
                if on_step:
                    on_step(step)
                return result

            # Replanning guard: refuse to blindly re-run an identical tool call.
            key = _tool_call_key(action, args)
            if key in seen:
                step.replanned = True
                step.observation = REPLAN_PROMPT
            else:
                seen.add(key)
                step.observation = self._observe(action, args)
            messages.append({"role": "user", "content": step.observation})
            if on_step:
                on_step(step)

        result.stop_reason = "max_iterations"
        result.answer = result.steps[-1].thought if result.steps else None
        return result

    def _observe(self, action: str, args: dict) -> str:
        """Run a tool action and return the output."""
        if action not in self.registry.names():
            valid = ", ".join(self._actions())
            return f"Observation: unknown action '{action}'. Valid actions: {valid}."
        tool_result = self.registry.execute(action, args)
        if not tool_result.ok:
            return f"Observation: tool error: {tool_result.error}"
        return f"Observation:\n{tool_result.output[:self.config.max_observation_chars]}"
