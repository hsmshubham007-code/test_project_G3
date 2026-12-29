

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "ecommerce-sales-v1.0.2.sqlite"
DEFAULT_POLICY_DIR = PROJECT_ROOT / "data" / "policies"

SQL_TIMEOUT_SECONDS = 5.0
MAX_ROWS = 100

DEFAULT_MAX_ITERATIONS = 6
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
DEFAULT_MODEL_PROVIDER = "groq"
DEFAULT_OLLAMA_MODEL = "qwen2.5:7b"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"


def get_max_iterations(value: int | None = None) -> int:
    """How many loop steps are allowed: the explicit value, MAX_ITERATIONS, or 6."""
    if value is not None:
        return max(1, int(value))
    env_value = os.environ.get("MAX_ITERATIONS")
    if env_value:
        try:
            return max(1, int(env_value))
        except ValueError:
            pass
    return DEFAULT_MAX_ITERATIONS


def get_groq_model(value: str | None = None) -> str:
    """Which Groq model to use: the explicit value, GROQ_MODEL, or the default."""
    return value or os.environ.get("GROQ_MODEL") or DEFAULT_GROQ_MODEL


def get_model_provider(value: str | None = None) -> str:
    """Which provider runs the model: ollama (local, free) or groq."""
    provider = (value or os.environ.get("MODEL_PROVIDER") or DEFAULT_MODEL_PROVIDER).strip().lower()
    if provider not in {"ollama", "groq"}:
        raise ValueError(f"Unknown MODEL_PROVIDER {provider!r}. Use 'ollama' or 'groq'.")
    return provider


def get_ollama_model(value: str | None = None) -> str:
    """Which local Ollama model to use: the explicit value, OLLAMA_MODEL, or the default."""
    return value or os.environ.get("OLLAMA_MODEL") or DEFAULT_OLLAMA_MODEL


def get_ollama_base_url(value: str | None = None) -> str:
    """Where the local Ollama server lives: the explicit value, OLLAMA_BASE_URL, or localhost."""
    return (value or os.environ.get("OLLAMA_BASE_URL") or DEFAULT_OLLAMA_BASE_URL).rstrip("/")


def _resolve(value: str | Path) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path.resolve()


def get_db_path(db_path: str | Path | None = None) -> Path:
    """Finds the database file: the explicit path, DB_PATH, or data/."""
    if db_path:
        return _resolve(db_path)
    env_path = os.environ.get("DB_PATH")
    if env_path:
        return _resolve(env_path)
    return DEFAULT_DB_PATH


def get_policy_dir(policy_dir: str | Path | None = None) -> Path:
    """Finds the policy folder: the explicit path, POLICY_DIR, or data/policies/."""
    if policy_dir:
        return _resolve(policy_dir)
    env_path = os.environ.get("POLICY_DIR")
    if env_path:
        return _resolve(env_path)
    return DEFAULT_POLICY_DIR
