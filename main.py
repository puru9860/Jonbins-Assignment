import sys

from agent.config import load_config
from agent.agent import Agent


def print_result(result) -> None:
    print(f"\nTask: {result.task}\n")
    print("--- reasoning trace ---")
    for step in result.steps:
        print(f"\n[step {step.n}] action={step.action}")
        if step.thought:
            print(f"  thought: {step.thought}")
    print("\n--- answer ---")
    print(result.answer)
    print(f"\n[stop: {result.stop_reason} | {result.llm_calls} LLM call(s)]")


def main(argv: list[str]) -> int:
    if not argv:
        print('usage: python main.py "<task>"')
        return 1

    task = " ".join(argv)
    agent = Agent(load_config())
    print_result(agent.run(task))
    return 0


if __name__ == "__main__":
    print(sys.argv)
    main(sys.argv[1:])
