from __future__ import annotations

import subprocess
import sys

from .base import Tool


class CodeExecution(Tool):
    """Run a Python 3 snippet in a subprocess."""

    name = "code_execution"
    description = (
        "Execute a Python 3 snippet in an isolated subprocess and return its "
        "stdout, stderr, and exit code. Use for calculations, data wrangling, or "
        "checking logic. Print what you want to see; there is no network access."
    )
    parameters = {
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "the Python 3 source to run"},
        },
        "required": ["code"],
    }

    def __init__(self, timeout: float = 10.0):
        self.exec_timeout = timeout

    def run(self, code: str) -> str:
        """Run the code and return combined stdout/stderr (+ exit code on failure)."""
        try:
            proc = subprocess.run(
                [sys.executable, "-c", code],
                capture_output=True,
                text=True,
                timeout=self.exec_timeout,
            )
        except subprocess.TimeoutExpired:
            return f"Execution timed out after {self.exec_timeout}s."

        parts = []
        if proc.stdout.strip():
            parts.append(proc.stdout.strip())
        if proc.stderr.strip():
            parts.append(f"[stderr]\n{proc.stderr.strip()}")
        if proc.returncode != 0:
            parts.append(f"[exit code {proc.returncode}]")
        return "\n".join(parts) if parts else "(no output)"
