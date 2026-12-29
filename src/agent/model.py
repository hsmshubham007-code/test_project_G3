
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from src.config import get_groq_model, get_ollama_base_url, get_ollama_model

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


class OllamaConfigurationError(RuntimeError):
    """The local Ollama server or model is not available."""


def _to_ollama_messages(messages: list[dict]) -> list[dict]:
    """Turns the loop's OpenAI-style messages into Ollama's chat format."""
    translated = []
    for message in messages:
        role = message.get("role")
        if role == "tool":
            translated.append({"role": "tool", "content": message.get("content") or ""})
        elif role == "assistant" and message.get("tool_calls"):
            tool_calls = []
            for call in message["tool_calls"]:
                function = call.get("function") or {}
                raw_arguments = function.get("arguments")
                if isinstance(raw_arguments, str):
                    try:
                        arguments = json.loads(raw_arguments or "{}")
                    except json.JSONDecodeError:
                        arguments = {"_raw_arguments": raw_arguments}
                else:
                    arguments = raw_arguments or {}
                tool_calls.append(
                    {"function": {"name": function.get("name"), "arguments": arguments}}
                )
            translated.append(
                {
                    "role": "assistant",
                    "content": message.get("content") or "",
                    "tool_calls": tool_calls,
                }
            )
        else:
            translated.append({"role": role, "content": message.get("content") or ""})
    return translated


def _urllib_transport(url: str, payload: dict, timeout: float = 300) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise OllamaConfigurationError(
            f"Ollama server at {url} returned HTTP {exc.code}: {detail}"
        ) from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise OllamaConfigurationError(
            f"Could not reach the Ollama server at {url} ({exc}). "
            "Is Ollama running? Start it with: ollama serve"
        ) from exc


class OllamaModel:
    """The model running locally through Ollama; it needs no API key and has no quota."""

    def __init__(
        self,
        model: str | None = None,
        base_url: str | None = None,
        transport=None,
        timeout: float = 300,
    ):
        _load_dotenv()
        self.model = get_ollama_model(model)
        self.base_url = get_ollama_base_url(base_url)
        self.timeout = timeout
        self._transport = transport or (
            lambda url, payload: _urllib_transport(url, payload, timeout=timeout)
        )

    def complete(self, messages: list[dict]) -> ModelResponse:
        payload = {
            "model": self.model,
            "messages": _to_ollama_messages(messages),
            "tools": TOOL_SCHEMAS,
            "stream": False,
            "options": {"temperature": 0},
        }
        data = self._transport(f"{self.base_url}/api/chat", payload)
        if data.get("error"):
            raise OllamaConfigurationError(
                f"Ollama model {self.model!r} error: {data.get('error')}"
            )
        message = data.get("message") or {}
        tool_calls: list[ToolCall] = []
        for call in message.get("tool_calls") or []:
            function = call.get("function") or {}
            raw_arguments = function.get("arguments")
            if isinstance(raw_arguments, str):
                try:
                    arguments = json.loads(raw_arguments or "{}")
                except json.JSONDecodeError:
                    arguments = {"_raw_arguments": raw_arguments}
            else:
                arguments = raw_arguments or {}
            tool_calls.append(
                ToolCall(name=function.get("name") or "", arguments=arguments)
            )
        return ModelResponse(content=message.get("content"), tool_calls=tool_calls)
