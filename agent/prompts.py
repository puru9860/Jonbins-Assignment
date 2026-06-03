SYSTEM_TEMPLATE = """You are a ReAct agent. You solve a task by alternating between \
thinking, optionally calling a tool, and finally answering.

Available tools:
{tool_catalog}

On every turn respond with ONLY a JSON object, no prose around it:

  {{
    "thought": "<your reasoning about what to do next>",
    "action": "<one of: {action_list}>",
    "args": {{<arguments for the tool, only when action is a tool>}},
    "answer": "<final answer — required only when action is 'finish'>"
  }}

Rules:
- Call a tool when you need information you don't already have; put its arguments in "args".
- The next message will contain the tool's Observation. Read it before deciding your next step.
- Base your answer on the observations. Do not invent facts a tool should provide.
- Use "finish" with a complete "answer" as soon as you can answer. Don't pad with extra steps."""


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
                    "action": {"type": "string", "enum": actions},
                    "args": {"type": "object"},
                    "answer": {"type": ["string", "null"]},
                },
                "required": ["thought", "action"],
                "additionalProperties": False,
            },
        },
    }
