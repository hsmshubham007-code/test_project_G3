"""TF-IDF passage search over the policy corpus (offline, stdlib only)."""

import math
import re
from collections import Counter
from pathlib import Path

from src.config import get_policy_dir
from src.policy.ingest import Passage, load_policy_passages

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "how", "i", "in", "is", "it", "me", "my", "of", "on", "or",
    "the", "to", "was", "what", "when", "where", "who", "will", "with",
}

_cache: dict[tuple, tuple[tuple, list[Passage]]] = {}


def _tokenize(text: str) -> list[str]:
    return [
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if token not in STOPWORDS
    ]


def _folder_signature(root: Path) -> tuple:
    items = []
    for path in sorted(root.rglob("*")):
        if path.is_file():
            stat = path.stat()
            items.append((str(path), stat.st_mtime_ns, stat.st_size))
    return tuple(items)


def _get_passages(policy_dir: Path) -> list[Passage]:
    signature = _folder_signature(policy_dir)
    cached = _cache.get(policy_dir)
    if cached and cached[0] == signature:
        return cached[1]
    passages = load_policy_passages(policy_dir)
    _cache[policy_dir] = (signature, passages)
    return passages


def search_policies(
    query: str,
    top_k: int = 5,
    policy_dir: str | Path | None = None,
) -> dict:
    """Return the most relevant policy passages for ``query``.

    Returns {"query": str, "passages": [{"text", "source", "chunk_id",
    "score"}], "total_chunks": int}. No match yields an empty passages list.
    """
    if not query or not query.strip():
        raise ValueError("Policy search query cannot be empty.")
    top_k = max(1, min(int(top_k), 10))

    root = get_policy_dir(policy_dir)
    passages = _get_passages(root)
    if not passages:
        return {"query": query.strip(), "passages": [], "total_chunks": 0}

    query_tokens = _tokenize(query)
    if not query_tokens:
        return {"query": query.strip(), "passages": [], "total_chunks": len(passages)}

    doc_tokens = [_tokenize(p.text) for p in passages]
    doc_freq: Counter = Counter()
    for tokens in doc_tokens:
        doc_freq.update(set(tokens))
    total_docs = len(passages)

    def idf(term: str) -> float:
        return math.log((total_docs + 1) / (doc_freq.get(term, 0) + 1)) + 1.0

    query_counts = Counter(query_tokens)
    query_vec = {t: c * idf(t) for t, c in query_counts.items()}
    query_norm = math.sqrt(sum(v * v for v in query_vec.values())) or 1.0

    scored: list[tuple[float, Passage]] = []
    for passage, tokens in zip(passages, doc_tokens):
        if not tokens:
            continue
        counts = Counter(tokens)
        dot = sum(
            query_vec[t] * (counts.get(t, 0) / len(tokens)) * idf(t)
            for t in query_vec
        )
        doc_norm = math.sqrt(
            sum(((c / len(tokens)) * idf(t)) ** 2 for t, c in counts.items())
        ) or 1.0
        score = dot / (query_norm * doc_norm)
        if score > 0:
            scored.append((score, passage))

    scored.sort(key=lambda item: item[0], reverse=True)
    return {
        "query": query.strip(),
        "passages": [
            {
                "text": passage.text,
                "source": passage.source,
                "chunk_id": passage.chunk_id,
                "score": round(score, 4),
            }
            for score, passage in scored[:top_k]
        ],
        "total_chunks": total_docs,
    }
