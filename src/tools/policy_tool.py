"""Tool 2: search the policy documents and return relevant passages.

The searching itself lives in ``src.policy``. This module is just the
tool-shaped door the agent calls.
"""

from src.policy.retriever import search_policies

__all__ = ["search_policies"]
