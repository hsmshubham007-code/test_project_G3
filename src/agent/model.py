
import json
import os
import time
from dataclasses import dataclass, field

from src.config import get_groq_model

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "inspect_schema",
            "description": (
                "Inspect the SQLite database schema: list tables with columns, "
                "types, foreign keys and row counts, or describe one table."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": "Optional single table to describe. Omit to describe all tables.",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_sql_readonly",
            "description": (
                "Run one read-only SQLite SELECT query against the orders/"
                "customers database. Non-SELECT queries are rejected before "
                "execution and results are capped at 100 rows."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "sql": {
                        "type": "string",
                        "description": "A single SQLite SELECT query.",
                    }
                },
                "required": ["sql"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_policies",
            "description": (
                "Search the policy documents and return the most relevant "
                "passages, each with its source file."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Natural-language policy question or keywords.",
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "How many passages to return (default 5, max 10).",
                    },
                },
                "required": ["query"],
            },
        },
    },
]


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict
    call_id: str = ""


@dataclass(frozen=True)
class ModelResponse:
    content: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)


class GroqConfigurationError(RuntimeError):
    """Raised when the Groq client cannot be configured (e.g. no API key)."""


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass


class GroqModel:
    """Live model backed by the Groq chat-completions tool-calling API."""

    def __init__(self, api_key: str | None = None, model: str | None = None, client=None):
        _load_dotenv()
        self.model = get_groq_model(model)
        if client is not None:
            self.client = client
            return
        api_key = api_key or os.environ.get("GROQ_API_KEY")
        if not api_key or not api_key.strip():
            raise GroqConfigurationError(
                "GROQ_API_KEY is not set. Copy .env.example to .env and set "
                "GROQ_API_KEY, or pass a model client to run_agent()."
            )
        try:
            import groq
        except ImportError as exc:  # pragma: no cover - handled by requirements
            raise GroqConfigurationError(
                "The 'groq' package is not installed. Run: pip install -r requirements.txt"
            ) from exc
        self.client = groq.Groq(api_key=api_key)

    def _create_with_retry(self, messages: list[dict], attempts: int = 3):
        """Calls Groq, waiting and retrying if it answers 429 (rate limited)."""
        for attempt in range(attempts):
            try:
                return self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=TOOL_SCHEMAS,
                    tool_choice="auto",
                    temperature=0.0,
                )
            except Exception as exc:
                is_rate_limit = "429" in str(exc) or "rate limit" in str(exc).lower()
                if not is_rate_limit or attempt == attempts - 1:
                    raise
                time.sleep(20 * (attempt + 1))

    def complete(self, messages: list[dict]) -> ModelResponse:
        completion = self._create_with_retry(messages)
        message = completion.choices[0].message
        tool_calls: list[ToolCall] = []
        for call in getattr(message, "tool_calls", None) or []:
            function = call.function
            try:
                arguments = json.loads(function.arguments or "{}")
                if not isinstance(arguments, dict):
                    arguments = {"_raw_arguments": function.arguments}
            except (TypeError, json.JSONDecodeError):
                arguments = {"_raw_arguments": function.arguments}
            tool_calls.append(
                ToolCall(
                    name=function.name,
                    arguments=arguments,
                    call_id=getattr(call, "id", "") or "",
                )
            )
        return ModelResponse(content=message.content, tool_calls=tool_calls)
