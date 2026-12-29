# Requirements: R-MIND-2
"""One question to Claude through the program `claude`, on the user's own plan. The answer has a fixed form."""
from __future__ import annotations

import json
import subprocess


class ModelError(RuntimeError):
    """The model gave no usable answer. Trying again can help."""


class NotInstalled(Exception):
    """Trying again does not help."""


def ask(system: str, content: list | str, schema: dict, model: str, effort: str, cwd: str, timeout: int) -> tuple[dict, dict]:
    """The answer, and what it did cost: {"cost": US dollars at API prices, "ms": milliseconds}."""
    message = {"type": "user", "message": {"role": "user", "content": content}}
    cmd = ["claude", "-p", "--safe-mode", "--model", model, "--effort", effort, "--system-prompt", system, "--tools", "",
           "--strict-mcp-config", "--no-session-persistence", "--input-format", "stream-json", "--output-format",
           "stream-json", "--verbose", "--json-schema", json.dumps(schema)]
    try:
        r = subprocess.run(cmd, input=json.dumps(message) + "\n", capture_output=True, text=True, cwd=cwd, timeout=timeout)
    except FileNotFoundError:
        raise NotInstalled("Claude Code is not installed, or `claude` is not in the PATH: https://claude.com/claude-code") from None
    except subprocess.TimeoutExpired:
        raise ModelError(f"no answer after {timeout} seconds") from None
    for line in reversed(r.stdout.splitlines()):
        try:
            out = json.loads(line)
        except ValueError:
            continue
        if isinstance(out, dict) and out.get("type") == "result":
            if out.get("structured_output"):
                return out["structured_output"], {"cost": out.get("total_cost_usd", 0), "ms": out.get("duration_ms", 0)}
            raise ModelError(f"no usable answer: {out.get('result') or out.get('subtype')}"[:400])
    raise ModelError(f"no usable answer (exit {r.returncode}): {(r.stderr or r.stdout)[-400:]}")
