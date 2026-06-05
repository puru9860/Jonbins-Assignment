import streamlit as st

from agent.agent import Agent
from agent.config import load_config
from agent.tools.code_execution import CodeExecution
from agent.tools.web_search import WebSearch
from agent.tools.webpage_reader import WebpageReader

st.set_page_config(page_title="Resource-Constrained Agent", page_icon="🤖")
st.title("Resource-Constrained Agent")

cfg = load_config()
with st.sidebar:
    st.subheader("Budget")
    st.write(f"Model: `{cfg.model}`")
    st.write(f"Max LLM calls: {cfg.max_llm_calls}")
    st.write(f"Max cost: ${cfg.max_cost_usd}")
    st.write(f"Max iterations: {cfg.max_iterations}")

task = st.chat_input("Ask the agent something…")
output = st.empty()

if task:
    agent = Agent(cfg, tools=[WebSearch(), CodeExecution(), WebpageReader()])
    steps: list = []

    def draw(result=None, thinking=False, error=None):
        # Rebuild the whole view into output's single child, so a new query
        # replaces the previous one wholesale instead of leaving stale elements.
        with output.container():
            st.chat_message("user").write(task)
            for step in steps:
                if step.thought:
                    st.markdown(f"**Step {step.n}** · {step.thought}")
                if step.action != "finish":
                    label = f"Step {step.n} · {step.action}"
                    if step.replanned:
                        label += " · replan"
                    with st.expander(label, expanded=False):
                        if step.args:
                            st.markdown(f"**Args:** `{step.args}`")
                        if step.observation:
                            st.text(step.observation)
            if thinking:
                st.status("Thinking…", state="running")
            elif error is not None:
                st.chat_message("assistant").error(f"Agent failed: {error}")
            elif result is not None:
                msg = st.chat_message("assistant")
                msg.write(result.answer or "_(no answer)_")
                reason = result.stop_reason
                if reason == "finished":
                    msg.success("Stopped: finished — agent answered the task.")
                elif reason == "max_iterations":
                    msg.warning(
                        f"Stopped: reached the iteration cap ({cfg.max_iterations} steps) "
                        "before finishing."
                    )
                elif reason.startswith("budget:"):
                    msg.warning(f"Stopped: budget limit — {reason.split('budget:', 1)[1].strip()}")
                else:
                    msg.warning(f"Stopped: {reason}")
                msg.caption(
                    f"{result.llm_calls} LLM call(s) · simulated cost ${result.total_cost:.4f}"
                )

    def render(step):
        steps.append(step)
        draw(thinking=True)

    draw(thinking=True)  # show the prompt + spinner before the first step lands
    try:
        result = agent.run(task, on_step=render)
    except Exception as exc:
        draw(error=exc)
    else:
        draw(result=result)
