"""Where things live: the database, the policy folder, and the other settings."""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "ecommerce-sales-v1.0.2.sqlite"
DEFAULT_POLICY_DIR = PROJECT_ROOT / "data" / "policies"

SQL_TIMEOUT_SECONDS = 5.0
MAX_ROWS = 100

DEFAULT_MAX_ITERATIONS = 6
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"


def get_max_iterations(value: int | None = None) -> int:
    """How many loop steps are allowed. Explicit value first, then the env var, then 6."""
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
    """Which Groq model to use. Explicit value first, then GROQ_MODEL, then the default."""
    return value or os.environ.get("GROQ_MODEL") or DEFAULT_GROQ_MODEL


def _resolve(value: str | Path) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path.resolve()


def get_db_path(db_path: str | Path | None = None) -> Path:
    """Finds the database file. Explicit path first, then DB_PATH, then data/."""
    if db_path:
        return _resolve(db_path)
    env_path = os.environ.get("DB_PATH")
    if env_path:
        return _resolve(env_path)
    return DEFAULT_DB_PATH


def get_policy_dir(policy_dir: str | Path | None = None) -> Path:
    """Finds the policy folder. Explicit path first, then POLICY_DIR, then data/policies/."""
    if policy_dir:
        return _resolve(policy_dir)
    env_path = os.environ.get("POLICY_DIR")
    if env_path:
        return _resolve(env_path)
    return DEFAULT_POLICY_DIR
