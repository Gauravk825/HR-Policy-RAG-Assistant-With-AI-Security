"""10 · reranker — re-rank retrieved candidates with a cross-encoder.

Retrieval (08) is fast but rough; the reranker reads the question and each
candidate chunk *together* and re-scores the shortlist.

config.RERANKER_PROVIDER picks the implementation:

  local  fastembed cross-encoder on your CPU — free, no key. The default.
  jina   Jina's hosted reranker (plain REST call; needs JINA_API_KEY)
  none   skip re-ranking; keep the retriever's own order
"""

import logging
from functools import lru_cache

from hr_assistant import config

logger = logging.getLogger(__name__)

JINA_RERANK_URL = "https://api.jina.ai/v1/rerank"


@lru_cache(maxsize=1)
def _local_model():
    """Load the cross-encoder once per process (downloads on first use)."""
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    return TextCrossEncoder(model_name=config.RERANKER_MODEL_NAME)


def _rerank_local(query: str, candidates: list, top_n: int) -> list:
    scores = list(_local_model().rerank(query, [c.page_content for c in candidates]))
    order = sorted(range(len(candidates)), key=lambda i: scores[i], reverse=True)
    return [candidates[i] for i in order[:top_n]]


def _rerank_jina(query: str, candidates: list, top_n: int) -> list:
    import requests

    response = requests.post(
        JINA_RERANK_URL,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.JINA_API_KEY}",
        },
        json={
            "model": config.RERANKER_MODEL_NAME,
            "query": query,
            "top_n": top_n,
            "documents": [c.page_content for c in candidates],
            "return_documents": False,
        },
        timeout=30,
    )
    response.raise_for_status()

    # each result carries an "index" back into the original candidates list
    return [candidates[r["index"]] for r in response.json()["results"]]


def rerank(query: str, candidates: list, top_n: int = config.TOP_K_RESULTS) -> list:
    """Re-rank `candidates` (a wide shortlist — see RERANK_CANDIDATE_K) and
    return the top `top_n` Documents, best first. If the reranker fails, fall
    back to the retriever's own order so the user still gets an answer."""
    if not candidates:
        return []

    provider = config.RERANKER_PROVIDER
    if provider == "none":
        return candidates[:top_n]

    try:
        if provider == "local":
            return _rerank_local(query, candidates, top_n)
        if provider == "jina":
            return _rerank_jina(query, candidates, top_n)
        raise ValueError(f"Unknown RERANKER_PROVIDER: {provider!r}")
    except Exception:
        logger.exception("Re-ranking failed — falling back to retrieval order.")
        return candidates[:top_n]
