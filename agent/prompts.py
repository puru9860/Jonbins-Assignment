SYSTEM_PROMPT = """You are a ReAct agent. You solve a task by alternating between \
thinking, optionally calling a tool, and finally answering.

Today's date is {today}.

Available tools:
{tool_catalog}

On every turn respond with ONLY a JSON object, no prose around it:

  {{
    "thought": "<your reasoning about what to do next, including whether the last step helped>",
    "making_progress": <true if the last step moved you closer, false if you are stuck>,
    "action": "<one of: {action_list}>",
    "args": {{<arguments for the tool, only when action is a tool>}},
    "answer": "<final answer — required only when action is 'finish'>"
  }}

Rules:
- Call a tool when you need information you don't already have; put its arguments in "args".
- The next message will contain the tool's Observation. Read it before deciding your next step.
- Base your answer on the observations. Do not invent facts a tool should provide.
- Use "finish" with a complete "answer" as soon as you can answer. Don't pad with extra steps.

Reflection & replanning:
- After every Observation, set "making_progress" to judge whether that step helped.
  On the first turn set it to true.
- When you are stuck (making_progress false), REPLAN: change tools, change the
  arguments, or finish with what you have — do not just rephrase the same idea.
- Do not repeat a tool call that just failed — an identical repeat is rejected unrun
  and you will be told to replan."""

REPLAN_PROMPT = (
    "Observation: you already ran this exact action with these exact arguments and "
    "it did not get you closer. It was NOT run again. Replan: change tools, change "
    "the arguments, or finish with what you already know."
)

PROGRESS_NUDGE = (
    "Note: you reported you are not making progress. Try a different tool or different "
    "arguments than before, or finish with what you already have."
)


def response_format(actions: list[str]) -> dict:
    """JSON-schema-constrained output so the envelope shape is enforced by the
    provider, not just requested in the prompt. args stays a free object (its
    shape depends on which tool action picks) and is validated when the tool runs."""
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "react_step",
            "schema": {
                "type": "object",
                "properties": {
                    "thought": {"type": "string"},
                    "making_progress": {"type": "boolean"},
                    "action": {"type": "string", "enum": actions},
                    "args": {"type": "object"},
                    "answer": {"type": ["string", "null"]},
                },
                "required": ["thought", "making_progress", "action"],
                "additionalProperties": False,
            },
        },
    }
