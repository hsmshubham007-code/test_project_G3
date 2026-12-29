"""The three tools the agent can call."""

from .policy_tool import search_policies
from .schema_tool import inspect_schema
from .sql_tool import run_sql_readonly

TOOL_NAMES = ["inspect_schema", "run_sql_readonly", "search_policies"]

__all__ = [
    "TOOL_NAMES",
    "inspect_schema",
    "run_sql_readonly",
    "search_policies",
]
