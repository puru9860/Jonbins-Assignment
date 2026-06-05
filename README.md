# Resource-Constrained Agent

A from-scratch ReAct agent that runs under a hard per-task budget: at most 10 LLM calls and $0.20 of simulated token spend by default. Before every LLM call, the budget enforcer checks both the call count and the predicted cost of the next request. If the next call cannot fit, the run stops cleanly and reports the work completed so far.

## Quick Start

```bash
# 1. Install dependencies with uv.
uv sync

# 2. Configure the model and API key.
cp .env.example .env
# Fill in NVIDIA_NIM_API_KEY, or set LLM_MODEL and the matching provider key supported by litellm.

# 3. Run a single task.
uv run python main.py "Who is the current CEO of OpenAI?"

# 4. Run the evaluation tasks.
uv run python run_tests.py

# 5. Run one evaluation task by number.
uv run python run_tests.py 2

# 6. Optional Streamlit UI.
uv run streamlit run app.py
```

The default model is `nvidia_nim/nvidia/nemotron-3-nano-30b-a3b` (NVIDIA NIM, accessed through litellm), configured through `LLM_MODEL` in `.env.example`. Any other litellm-supported provider works by changing `LLM_MODEL` and supplying the matching API key. The cost budget is simulated with `PRICE_PER_1K_INPUT` and `PRICE_PER_1K_OUTPUT`, both defaulting to `$0.01` per 1,000 tokens so the budget logic remains visible even when using a cheap or free provider.

## Docker

```bash
docker build -t resource-constrained-agent .

# Single task (default entrypoint).
docker run --rm --env-file .env resource-constrained-agent "Who is the current PM of Nepal?"

# Evaluation suite (override the entrypoint to run run_tests.py).
docker run --rm --env-file .env --entrypoint uv resource-constrained-agent run python run_tests.py

# One evaluation task by number.
docker run --rm --env-file .env --entrypoint uv resource-constrained-agent run python run_tests.py 2

# Streamlit UI: publish the port and bind to 0.0.0.0, then open http://localhost:8501.
docker run --rm -p 8501:8501 --env-file .env --entrypoint uv resource-constrained-agent \
  run streamlit run app.py --server.address 0.0.0.0
```

The default entrypoint is the CLI (`main.py`), so a plain `docker run` takes a task string. The evaluation runner and the Streamlit UI share the same image and are reached by overriding the entrypoint as shown above. API keys are injected at runtime with `--env-file .env` or `-e NVIDIA_NIM_API_KEY=...`. See `.env.example` for all runtime knobs, including model selection, budget limits, output token caps, observation size, and tool timeouts.

## Architecture Overview

The CLI in `main.py`, the evaluation runner in `run_tests.py`, and the Streamlit UI in `app.py` all construct the same `Agent` with three tools: `web_search`, `code_execution`, and `read_webpage`. The agent builds a system prompt from the live tool registry, asks the model for the next ReAct step as JSON, executes the requested tool through `ToolRegistry`, appends the observation back into the conversation, and repeats until the model chooses `finish` or a guard stops the run. `LLMClient` is a thin litellm wrapper for completion calls, token counting, and cost estimation; `BudgetEnforcer` is the hard gate that decides whether another model call is allowed.

## Planning Loop

I chose ReAct because it fits the assignment's tight budget: every model call produces one visible reasoning step, one optional action, or the final answer, without paying for separate planner, critic, or summarizer calls. The main weakness is that the loop is greedy and can fall into unproductive paths or near-loops, because it commits to one action at a time instead of maintaining a global plan. The implementation mitigates this with explicit progress reflection, an identical tool-call guard, maximum iteration limits, and the call/cost budget, but it is still not a true search planner.

## Schema Design

LLM output is constrained with a JSON schema from `agent/prompts.py`: `{thought, making_progress, action, args, answer}`. `action` is limited to the registered tool names plus `finish`; `args` remains an object because each tool has its own parameter shape. The prompt also prints the same JSON envelope as an instruction, which helps when a provider only partially honors `response_format`.

The parser in `agent/agent.py` is intentionally tolerant. It first tries to parse the whole response as JSON, then tries to extract a JSON object from surrounding prose, and finally handles a failure pattern observed in testing where the model nests the entire envelope inside the `thought` field. If parsing still fails, the agent treats the raw text as a final answer. When the model chooses `finish` but leaves `answer` empty, the agent falls back to `thought` so a correct conclusion is not lost just because it was placed in the wrong field.

Conversation state is an OpenAI-style `messages` list. Each turn appends the assistant's raw JSON response and then a user-role `Observation:` message containing the tool result or replan instruction. Tool outputs are passed into the next model call as plain text and truncated by `MAX_OBSERVATION_CHARS`; there is not yet any summarization, relevance filtering, or structured compression of observations. The public run output is a `Result` dataclass containing the final or partial answer, `Step` records, LLM call count, simulated cost, and stop reason.

## Tools

- `web_search`: uses DuckDuckGo via `ddgs` and returns numbered titles, URLs, and snippets for current facts.
- `read_webpage`: fetches a URL with `httpx`, extracts readable main content with `trafilatura`, caches the result, and returns one chunk at a time so long pages do not flood the context all at once.
- `code_execution`: runs Python 3 snippets in a subprocess with a timeout and returns stdout, stderr, and a non-zero exit code marker when applicable.

All tools run through the common `Tool.execute()` wrapper, which applies a timeout and converts failures into `ToolResult(ok=False, error=...)` instead of silently swallowing exceptions.

## Prompt Strategy

The system prompt is assembled per run from the current date, tool catalog, and valid action list. It requires the model to respond with only a JSON object, call tools when external information or computation is needed, read observations before deciding the next step, and finish as soon as it can answer. Tool use is enforced both in the prompt and in the response schema's `action` enum.

Progress checking is represented by the required `making_progress` boolean and reflection rules in the prompt. I initially tried relying on the model's free-form thought alone, but smaller models sometimes failed to signal when they were stuck; adding a dedicated boolean made the trace easier to inspect. The runtime defense is the duplicate-call guard: the agent records each tool call as `action + args`, and if the model tries to rerun the exact same call, the duplicate is rejected without executing the tool and the observation tells the model to replan. In the Nepal budget evaluation, the model also replanned without needing the duplicate guard: after failed PDF reads and SSL errors, it changed search queries and tried alternate sources rather than blindly repeating the same failed call.

Budget awareness is enforced in code rather than trusted to the prompt. Before each model call, `BudgetEnforcer` checks the call limit, estimates input cost, computes the affordable output token cap, and raises `BudgetError` if the next call cannot fit. Completed calls are then charged from the provider's reported token usage.

## Failure Modes

The monetary limit is predictive rather than mathematically exact. The enforcer estimates the next call from litellm token counting before the call, then records the provider's actual usage afterward. If the estimator undercounts a provider's tokenizer, the final authorized call can land slightly above the nominal `$0.20` ceiling. During testing, one run overshot by about `$0.003`; that is small, but it still shows that exact enforcement needs provider-specific token counting or a reserved safety margin.

Context growth is a real budget pressure. Each ReAct step appends the model response and the tool observation to `messages`, and observations are currently only truncated, not summarized. Long webpage tasks can therefore make every later call more expensive, which is exactly what happens in the long-article evaluation case.

Some authoritative sources are not readable by the current `read_webpage` tool. In the Nepal budget task, key sources were PDFs from Ministry of Finance, ICAN, and NBSM pages. Some failed because `httpx` could not verify SSL certificates on Nepal government domains; others fetched but produced no readable extracted text because the tool is designed for HTML, not PDFs. The agent adapted its search strategy, but it could not recover once the useful data lived only in unreadable documents.

The code execution tool only surfaces stdout, stderr, and the exit code. In the math evaluation tasks, the model twice wrote Python code without `print()`, so the tool correctly returned `(no output)` and the agent had to spend extra calls self-correcting.

Runs can be starved near the end of the budget. When only a little simulated money remains, the computed `max_tokens` value shrinks; if it falls below `MIN_OUTPUT_TOKENS`, the agent stops before making another call. If it barely fits the floor, the model may still have too little room to produce a satisfying final answer.

Structured output support can vary by provider. The current prompt and schema are designed for JSON-schema-compatible providers through litellm, but some providers may ignore or partially fail structured output. The parser now handles loose JSON and one observed nested-JSON failure mode, but it is not foolproof.

## Evaluation Notes

`run_tests.py` contains the five evaluation tasks. Running `uv run python run_tests.py` executes all five in sequence, while `uv run python run_tests.py 1` through `uv run python run_tests.py 5` runs a single task by number.

See `test_results.md` for the full evaluation write-up, including the task prompts, adversarial cases, call counts, costs, replanning trace, and observed failures.

## Future Work

- Add provider-specific token counting, such as a native `count_tokens` endpoint where available, so the budget ceiling can be enforced more exactly.
- Add observation summarization or memory compaction. Each ReAct step currently appends the raw assistant response and tool observation to the conversation, so context grows throughout a run. A future version could summarize older steps into compact working memory while preserving key facts, sources, failed attempts, and budget state.
- Normalize tool outputs before adding them to context. Tool results are currently mostly passed through as plain text and only truncated by `MAX_OBSERVATION_CHARS`. A better design would convert each result into a compact structured observation so the model sees less noise and spends fewer tokens.
- Add relevance filtering for web and webpage results. Search results and page chunks could be scored against the task before being inserted into the conversation, keeping useful snippets while filtering out sources the agent cannot use well, such as social/video pages that only provide weak snippets.
- Accumulate partial answers during long tasks. When the budget stops a run, the current fallback answer is usually the latest thought, not a polished summary of everything learned so far.
- Add PDF support and better fetch handling for official documents. The Nepal budget evaluation shows that important sources may be PDFs or government pages with certificate issues, so a future `read_document` tool should support PDF text extraction and a safer strategy for SSL failures.
- Improve the code execution prompt or tool response for no-output code. When Python runs successfully but prints nothing, the agent should get a stronger hint to print intermediate values or final results before spending more calls.
- Add a real sandbox for `code_execution`; the current subprocess has a timeout, but filesystem and network confinement depend on the surrounding environment.
- Improve the evaluation runner so it can write fresh structured results back to `test_results.md` instead of only printing traces.
