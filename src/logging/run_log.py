"""Writes down everything an agent run did, step by step, as JSONL."""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config import PROJECT_ROOT

MAX_FIELD_CHARS = 8000


def _truncate(value: Any) -> Any:
    text = json.dumps(value, default=str, ensure_ascii=False)
    if len(text) <= MAX_FIELD_CHARS:
        return value
    return {
        "_truncated": True,
        "preview": text[:MAX_FIELD_CHARS],
        "original_chars": len(text),
    }


class RunLogger:
    """One log file per run. Defaults to a new file in ``logs/`` each time."""

    def __init__(self, log_dir: str | Path | None = None, run_id: str | None = None):
        self.run_id = run_id or (
            datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            + "-"
            + uuid.uuid4().hex[:8]
        )
        directory = Path(log_dir) if log_dir else PROJECT_ROOT / "logs"
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / f"run_{self.run_id}.jsonl"

    def _write(self, entry: dict) -> None:
        entry = {
            "run_id": self.run_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **entry,
        }
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, default=str, ensure_ascii=False) + "\n")

    def log_question(self, question: str) -> None:
        self._write({"type": "question", "question": question})

    def log_tool_call(self, step: int, tool: str, arguments: dict) -> None:
        self._write(
            {
                "type": "tool_call",
                "step": step,
                "tool": tool,
                "arguments": _truncate(arguments),
            }
        )

    def log_observation(self, step: int, tool: str, observation: Any) -> None:
        self._write(
            {
                "type": "observation",
                "step": step,
                "tool": tool,
                "observation": _truncate(observation),
            }
        )

    def log_final(self, answer: str, tools_used: list[str], steps: int, stop_reason: str) -> None:
        self._write(
            {
                "type": "final_answer",
                "answer": _truncate(answer),
                "tools_used": tools_used,
                "steps": steps,
                "stop_reason": stop_reason,
            }
        )

    def log_error(self, step: int, error: str) -> None:
        self._write({"type": "error", "step": step, "error": error})
