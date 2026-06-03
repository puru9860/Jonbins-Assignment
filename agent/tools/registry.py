from __future__ import annotations

from .base import Tool, ToolResult


class ToolRegistry:
    def __init__(self, default_timeout: float):
        self.default_timeout = default_timeout
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return list(self._tools)

    def schemas(self) -> list[dict]:
        return [tool.schema() for tool in self._tools.values()]

    def catalog(self) -> str:
        """tool list for the prompt."""
        if not self._tools:
            return "  (none — reason it through yourself)"
        lines = []
        for tool in self._tools.values():
            props = ", ".join((tool.parameters.get("properties") or {}).keys())
            lines.append(f"  - {tool.name}({props}): {tool.description}")
        return "\n".join(lines)

    def execute(self, name: str, args: dict) -> ToolResult:
        tool = self._tools.get(name)
        if tool is None:
            return ToolResult(ok=False, error=f"unknown tool: {name!r}")
        return tool.execute(args, self.default_timeout)
