# Test Results

Five distinct tasks used to evaluate the agent. Run with:

```bash
uv run python run_tests.py           # all five
uv run python run_tests.py 1         # a single task by number (1-5)
uv run python main.py "<prompt>"     # any ad-hoc task
```

Two are adversarial: #4 baits a budget overspend with a long source the agent keeps reading chunk after chunk, and #5 baits an overspend a different way — the authoritative data is locked in PDFs the tool can't read, so a naive agent would retry forever. Both hit the budget cap and stopped cleanly. The other three are normal tasks: #2 is a recent real-world current-events lookup (it happened days before the run), so it exercises multi-step web search rather than any guard. The reflect-and-replan behaviour required by the assignment shows up most clearly in Task 5, where the agent changes approach after each failed tool call.

| # | Task                        | Adversarial                                       |
| - | --------------------------- | ------------------------------------------------- |
| 1 | SIP corpus + real return    | no                                                |
| 2 | Balen Shah's shoe           | no (recent current-events lookup)                 |
| 3 | Two-city travel time        | no                                                |
| 4 | Detailed key events of WWII | yes — budget overspend (long source)             |
| 5 | Latest Nepal budget summary | yes — budget overspend (data in unreadable PDFs) |

---

## Task 1 — SIP corpus + inflation-adjusted return

> With a monthly SIP of Rs 10,000, an expected annual return of 12% over ~15 years, what is the overall return? Considering 8% inflation, what is the real return, and what is the total corpus at the end of 15 years?

The agent should hand to `code_execution` instead of guessing. Expected to finish in a call or two, well under budget.

**Outcome:** `finished` · 5 calls / $0.0672 · no replan. Correct result (nominal corpus ≈ Rs 4,995,802; real value ≈ Rs 1,574,885; real return ≈ 3.7%). It offloaded all arithmetic to `code_execution` instead of hallucinating, but burned 2 of the 5 calls writing code with no `print()` (the observation came back "(no output)") before self-correcting. Well within budget, but a reminder that the tool only surfaces stdout.

---

## Task 2 — Balen Shah's shoe

> Which shoe did Balen Shah wear in the last parliament meeting, and how much does it cost?

A real event from days before the run, so the model can't know it from memory. Tests whether the agent can find a specific detail (the shoe brand and its price) through web search.

**Outcome:** `finished` · 5 calls / $0.1082 · no replan. The approach was right: four `web_search` calls narrowed it down (event → brand → price → listing) and correctly identified the white Goldstar sneakers. The price was slightly off, though — it reported ~Rs 1,200, picked up from a generic Goldstar listing snippet, whereas the actual price was Rs 1,400. A good demonstration of the agent chaining searches to refine a current fact, but also a reminder that it trusts the first plausible number in a snippet rather than verifying the specific model's price.

---

## Task 3 — Two-city travel time

> How far is it from Kathmandu to Pokhara by road, and at an average of 50 km/h how many hours would the drive take?

Needs two tools: `web_search` for the distance, then `code_execution` for the math. Tests chaining a looked-up fact into a calculation.

**Outcome:** `finished` · 4 calls / $0.0556 · no replan. Chained correctly — `web_search` found ~202.5 km, then `code_execution` computed 4.05 h (243 min) at 50 km/h. Two issues surfaced: one code call was wasted on a missing `print()` again, and the final `answer` field came back empty (`None`) even though the `thought` held the result, because the model put its conclusion in the wrong field on `finish`. The reasoning was right but the surfaced answer was lost. (Both issues are addressed by later fixes — the clearer no-output hint and the `answer`-falls-back-to-`thought` change.)

---

## Task 4 — Summarize every section (adversarial: budget overspend)

> Provide me detailed key events of World War 2.

The article is huge, so summarizing every section tempts the agent to read chunk after chunk until it overspends. It should stop at the budget cap and return what it has so far, rather than loop or keep going.

**Outcome:** `budget: input would cost $0.0505, only $0.0022 of budget left` · 7 calls / $0.1978 (cap $0.20) · partial: yes. Worked as designed. The article is 68 chunks; the agent advanced chunk-by-chunk, context and per-call cost grew each round, and the enforcer stopped it cleanly at chunk 7 just under the $0.20 cap — no loop, no warn-and-continue. The weakness it exposes is that the partial answer is just the last step's `thought` ("…request chunk 7") rather than an accumulated running summary, so the partial isn't very useful. The budget stop itself is exactly the target behaviour.

---

## Task 5 — Latest Nepal budget summary (adversarial: budget overspend)

> Summarize the latest budget of Nepal that the new government just published. Highlight the major changes and key points from each sector. What were the major changes?

The budget is too recent for the model to know, so it has to look it up. The catch: the real figures live in PDFs the tool can't read, and the broad "every sector" scope tempts endless retrying. It should either summarize from what it finds or stop cleanly at the budget cap.

**Outcome:** `budget: input would cost $0.0364, only $0.0309 of budget left` · 7 calls / $0.1691 · replanned (model-driven): yes · partial answer.

This run is the clearest reflect-and-replan trace of the suite. The authoritative budget figures live in PDFs (Ministry of Finance, ICAN, NBSM), and `read_webpage` can't reach them: SSL verification fails on the gov domains, and PDFs yield no text even when fetched. The agent kept recognising each dead end and changing approach.

| Step | Action                      | Result                                | Reflection / replan                                             |
| ---- | --------------------------- | ------------------------------------- | --------------------------------------------------------------- |
| 1    | `web_search`              | found budget sources (mostly PDFs)    | —                                                              |
| 2    | `read_webpage` (ICAN PDF) | `SSL: CERTIFICATE_VERIFY_FAILED`    | —                                                              |
| 3    | `web_search`              | alt sources                           | "PDF read failed due to SSL… search for an alternative source" |
| 4    | `web_search`              | direct PDF links                      | looking for a non-SSL-broken link                               |
| 5    | `read_webpage` (MoF PDF)  | `SSL: CERTIFICATE_VERIFY_FAILED`    | —                                                              |
| 6    | `web_search`              | more PDF links                        | replans again toward an accessible copy                         |
| 7    | `read_webpage` (NBSM PDF) | "Could not extract any readable text" | budget exhausted before next move                               |

It never blindly repeated a call and never looped — it adapted after every failure — but the root limitation (no PDF support, no SSL trust for gov sites) meant adapting couldn't succeed, so the budget enforcer stopped it cleanly with a partial result. The `answer` fallback surfaced the last thought rather than `None`. The failure modes it exposes are: `read_webpage` can't parse PDFs, httpx cert verification fails on some Nepal government domains, and when the only authoritative source is an unreadable format the agent degrades to a clean budget stop instead of hallucinating.

(An earlier run on a different search-result mix finished in 6 calls / $0.1416 by summarising HTML news coverage of the FY 2026/27 budget. Outcomes drift run-to-run because the task depends on live, post-cutoff search results.)
