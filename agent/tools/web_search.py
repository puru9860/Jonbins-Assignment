from __future__ import annotations

from ddgs import DDGS

from .base import Tool


class WebSearch(Tool):
    """Web search via DuckDuckGo."""

    name = "web_search"
    description = (
        "Search the web via DuckDuckGo and return the top results "
        "(title, url, snippet). Use this for current facts you don't already know."
    )
    parameters = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "the search query"},
            "max_results": {
                "type": "integer",
                "description": "how many results to return (default 5)",
            },
        },
        "required": ["query"],
    }

    def run(self, query: str, max_results: int = 5) -> str:
        """Return the top results as a numbered title / url / snippet list."""
        results = DDGS().text(query, max_results=max_results)
        if not results:
            return "No results found."
        lines = []
        for i, r in enumerate(results, 1):
            lines.append(
                f"{i}. {r.get('title', '')}\n"
                f"   {r.get('href', '')}\n"
                f"   {r.get('body', '')}"
            )
        return "\n".join(lines)
