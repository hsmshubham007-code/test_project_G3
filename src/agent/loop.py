"""The agent loop, in plain terms:

the model asks for a tool, we run it, the result goes back to the model,
and that repeats until the model has what it needs to answer — or it runs
out of steps. Everything is written to the run log along the way.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

from src.config import PROJECT_ROOT, get_db_path, get_max_iterations, get_policy_dir
from src.logging.run_log import RunLogger
from src.tools.policy_tool import search_policies
from src.tools.schema_tool import inspect_schema
from src.tools.sql_tool import run_sql_readonly

_PROMPT_PATH = PROJECT_ROOT / "prompts" / "system_prompt.txt"
MAX_OBSERVATION_CHARS = 12000


def _load_system_prompt() -> str:
    if _PROMPT_PATH.exists():
        return _PROMPT_PATH.read_text(encoding="utf-8")
    return "You are a support assistant. Use the available tools before answering."


@dataclass
class AgentResult:
    run_id: str
    question: str
    answer: str
    tools_used: list[str] = field(default_factory=list)
    steps: int = 0
    stop_reason: str = "answered"  # answered | loop_cap | error
    log_path: str = ""


def _execute_tool(name: str, arguments: dict, db_path, policy_dir) -> dict:
    """Runs one tool call. If anything goes wrong, the problem goes back to
    the model as an error result instead of crashing the loop."""
    try:
        if name == "inspect_schema":
            return inspect_schema(table_name=arguments.get("table_name"), db_path=db_path)
        if name == "run_sql_readonly":
            sql = arguments.get("sql")
            if not sql or not str(sql).strip():
                return {"error": "run_sql_readonly requires a non-empty 'sql' argument."}
            return run_sql_readonly(str(sql), db_path=db_path)
        if name == "search_policies":
            query = arguments.get("query")
            if not query or not str(query).strip():
                return {"error": "search_policies requires a non-empty 'query' argument."}
            top_k = arguments.get("top_k") or 5
            return search_policies(str(query), top_k=int(top_k), policy_dir=policy_dir)
        return {"error": f"Unknown tool '{name}'."}
    except Exception as exc:  # tool errors are observations, not crashes
        return {"error": f"{type(exc).__name__}: {exc}", "tool": name}


def _observation_text(observation: dict) -> str:
    text = json.dumps(observation, default=str, ensure_ascii=False)
    if len(text) > MAX_OBSERVATION_CHARS:
        text = text[:MAX_OBSERVATION_CHARS] + "\n...[observation truncated]"
    return text


def run_agent(
    question: str,
    model=None,
    max_iterations: int | None = None,
    log_dir: str | Path | None = None,
    db_path: str | Path | None = None,
    policy_dir: str | Path | None = None,
) -> AgentResult:
    """Answers one question by looping between the model and the tools.

    ``model`` can be anything with a ``complete(messages)`` method — a real
    model, or a fake one in tests. Leave it out and a model is built from
    the settings in ``.env`` (Groq by default, Ollama when
    ``MODEL_PROVIDER=ollama``).
    """
    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    if model is None:
        from src.config import get_model_provider
        from src.agent.model import GroqModel, OllamaModel

        if get_model_provider() == "ollama":
            model = OllamaModel()
        else:
            model = GroqModel()

    cap = get_max_iterations(max_iterations)
    resolved_db = get_db_path(db_path)
    resolved_policy_dir = get_policy_dir(policy_dir)

    logger = RunLogger(log_dir=log_dir)
    logger.log_question(question.strip())

    messages: list[dict] = [
        {"role": "system", "content": _load_system_prompt()},
        {"role": "user", "content": question.strip()},
    ]
    result = AgentResult(
        run_id=logger.run_id,
        question=question.strip(),
        answer="",
        log_path=str(logger.path),
    )

    for step in range(1, cap + 1):
        result.steps = step
        try:
            response = model.complete(messages)
        except Exception as exc:
            logger.log_error(step, f"{type(exc).__name__}: {exc}")
            result.answer = f"Could not complete the request: {exc}"
            result.stop_reason = "error"
            logger.log_final(result.answer, result.tools_used, result.steps, result.stop_reason)
            return result

        if not response.tool_calls:
            result.answer = (response.content or "").strip()
            result.stop_reason = "answered"
            logger.log_final(result.answer, result.tools_used, result.steps, result.stop_reason)
            return result

        messages.append(
            {
                "role": "assistant",
                "content": response.content or "",
                "tool_calls": [
                    {
                        "id": call.call_id or f"call_{step}_{i}",
                        "type": "function",
                        "function": {
                            "name": call.name,
                            "arguments": json.dumps(call.arguments),
                        },
                    }
                    for i, call in enumerate(response.tool_calls)
                ],
            }
        )

        for i, call in enumerate(response.tool_calls):
            logger.log_tool_call(step, call.name, call.arguments)
            if call.name not in result.tools_used:
                result.tools_used.append(call.name)
            observation = _execute_tool(
                call.name,
                call.arguments,
                db_path=resolved_db,
                policy_dir=resolved_policy_dir,
            )
            logger.log_observation(step, call.name, observation)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.call_id or f"call_{step}_{i}",
                    "name": call.name,
                    "content": _observation_text(observation),
                }
            )

    result.answer = (
        "I reached the maximum number of steps without being able to answer "
        "confidently from the database and policy sources. "
        "See the run log for the steps taken."
    )
    result.stop_reason = "loop_cap"
    logger.log_final(result.answer, result.tools_used, result.steps, result.stop_reason)
    return result
