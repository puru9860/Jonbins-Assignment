# Engineering Decisions

Short trade-offs I made while building the resource-constrained agent.

**I considered using an agent framework like LangGraph or Google ADK but chose a small custom ReAct loop because** the assignment was mainly about budget control and tool handling. Writing the loop myself made it easier to put the cost check exactly before each LLM call.

**I considered `llm-sandbox` for code execution but chose Python `subprocess` with a timeout because** it was enough for this assignment and much simpler to wire up. It still prevents the agent from hanging forever on bad code, which was the main thing I needed here.

**I considered `markdownify` for reading webpages but chose `trafilatura` because** `markdownify` keeps too much page noise like nav, ads, and footers. `trafilatura` extracts the main text, which saves tokens and gives the model cleaner context.

**I considered feeding the whole extracted webpage text to the model at once but chose chunked webpage results because** the free LLM I was using had a strict context limit. Chunking makes long articles safer to read without accidentally using the whole context window in one step.

**I considered paid search APIs like SerpAPI or Google Search but chose `ddgs` because** DuckDuckGo search works without another API key. For this assignment, free search was enough and kept the setup simpler.

**I considered enforcing the dollar budget exactly but chose litellm's estimated token counting because** it worked across providers and was quick to integrate. The downside is that one call can go a little over budget if the estimate is lower than the provider's real token count.
