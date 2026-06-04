from __future__ import annotations

from abc import ABC, abstractmethod
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from dataclasses import dataclass


@dataclass
class ToolResult:
    ok: bool
    output: str = ""
    error: str | None = None


class Tool(ABC):
    """Base class for tools: declares a schema and runs under a timeout."""

    name: str
    description: str
    parameters: dict         
    timeout: float | None = None

    @abstractmethod
    def run(self, **kwargs) -> str:
        """Do the work and return output. Raise on failure."""

    def schema(self) -> dict:
        """tool schema that the model sees."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def execute(self, args: dict, default_timeout: float) -> ToolResult:
        """Run the tool with a timeout, returning a ToolResult indicating success or failure."""
        timeout = self.timeout or default_timeout
        executor = ThreadPoolExecutor(max_workers=1)
        future = executor.submit(lambda: str(self.run(**args)))
        try:
            return ToolResult(ok=True, output=future.result(timeout=timeout))
        except FuturesTimeout:
            return ToolResult(ok=False, error=f"tool '{self.name}' timed out after {timeout}s")
        except Exception as exc:
            return ToolResult(ok=False, error=f"{type(exc).__name__}: {exc}")
        finally:
            executor.shutdown(wait=False)
