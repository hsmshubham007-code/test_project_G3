"""Tool 2: search policy documents and return relevant passages.

Thin entry point over the policy retrieval engine in ``src.policy``,
keeping the agent-facing tool surface uniform with the other tools.
"""

from src.policy.retriever import search_policies

__all__ = ["search_policies"]
