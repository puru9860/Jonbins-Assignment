import sys

from agent.config import load_config
from agent.agent import Agent
from agent.tools.code_execution import CodeExecution
from agent.tools.web_search import WebSearch


def print_result(result) -> None:
    """Print the task, reasoning trace, answer, and budget summary."""
    print(f"\nTask: {result.task}\n")
    print("--- reasoning trace ---")
    for step in result.steps:
        print(f"\n[step {step.n}] action={step.action}")
        if step.thought:
            print(f"  thought: {step.thought}")
        if step.observation:
            print(f"  {step.observation}")
    print("\n--- answer ---")
    print(result.answer)
    print(
        f"\n[stop: {result.stop_reason} | {result.llm_calls} LLM call(s) | "
        f"simulated cost ${result.total_cost:.4f}]"
    )


def main(argv: list[str]) -> int:
    if not argv:
        print('usage: python main.py "<task>"')
        return 1

    task = " ".join(argv)
    agent = Agent(load_config(), tools=[WebSearch(), CodeExecution()])
    print_result(agent.run(task))
    return 0


if __name__ == "__main__":
    main(sys.argv[1:])
