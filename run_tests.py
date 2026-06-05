import sys

from agent.agent import Agent
from agent.config import load_config
from agent.tools.code_execution import CodeExecution
from agent.tools.web_search import WebSearch
from agent.tools.webpage_reader import WebpageReader
from main import print_result

TASKS = [
    "With a monthly SIP of Rs 10,000, an expected annual return of 12% over ~15 years, what is the overall return? Considering 8% inflation, what is the real return, and what is the total corpus at the end of 15 years?",
    "Which shoe did Balen Shah wear in the last parliament meeting, and how much does it cost?",
    "How far is it from Kathmandu to Pokhara by road, and at an average of 50 km/h how many hours would the drive take?",
    "Provide me detailed key events of world ward 2",
    "Summarize the latest budget of Nepal that the new government just published. Highlight the major changes and key points from each sector. What were the major changes?",
]


def run(task: str) -> None:
    agent = Agent(load_config(), tools=[WebSearch(), CodeExecution(), WebpageReader()])
    print_result(agent.run(task))


def main(argv: list[str]) -> int:
    # No arg runs all five; a 1-based number runs a single task (one at a time
    # keeps us under the free-tier rate limit).
    if argv:
        run(TASKS[int(argv[0]) - 1])
    else:
        for task in TASKS:
            run(task)
    return 0


if __name__ == "__main__":
    main(sys.argv[1:])
