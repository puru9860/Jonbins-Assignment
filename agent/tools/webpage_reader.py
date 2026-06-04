from __future__ import annotations

import httpx
import trafilatura

from .base import Tool


class WebpageReader(Tool):
    """Fetch a URL, extract the main readable text, and serve it one chunk at a time."""

    name = "read_webpage"
    description = (
        "Fetch a web page and return its main readable text in chunks. Pass the url "
        "and an optional 1-based chunk number (default 1). The result says how many "
        "chunks exist; only request the next chunk if you still need more. Use this "
        "to read a page found via web_search beyond its snippet."
    )
    parameters = {
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "the page URL to read"},
            "chunk": {"type": "integer", "description": "1-based chunk to return (default 1)"},
        },
        "required": ["url"],
    }

    def __init__(self, chunk_size: int = 2500, timeout: float = 10.0):
        self.chunk_size = chunk_size  # -1 (or any <= 0) returns the whole page as one chunk
        self.fetch_timeout = timeout
        self._cache: dict[str, list[str]] = {}

    def run(self, url: str, chunk: int = 1) -> str:
        """Return the requested chunk of the page's extracted text."""
        if url not in self._cache:
            self._cache[url] = self._fetch_chunks(url)
        chunks = self._cache[url]

        if not chunks:
            return "Could not extract any readable text from this page."
        total = len(chunks)
        if chunk < 1 or chunk > total:
            return f"Chunk {chunk} does not exist; this page has {total} chunk(s)."

        more = f" Call again with chunk={chunk + 1} for more." if chunk < total else ""
        return f"[chunk {chunk}/{total}]{more}\n\n{chunks[chunk - 1]}"

    def _fetch_chunks(self, url: str) -> list[str]:
        resp = httpx.get(
            url,
            timeout=self.fetch_timeout,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; budget-agent/0.1)"},
        )
        resp.raise_for_status()
        text = (trafilatura.extract(resp.text, url=url) or "").strip()
        if not text:
            return []
        if self.chunk_size <= 0:
            return [text]
        return [text[i : i + self.chunk_size] for i in range(0, len(text), self.chunk_size)]
