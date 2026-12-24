"""10 · reranker — re-rank retrieved candidates with a cross-encoder.

Retrieval (08) is fast but rough; the reranker reads the question and each
candidate chunk *together* and re-scores the shortlist.

config.RERANKER_PROVIDER picks the implementation:

  jina   Jina's hosted reranker (plain REST call; needs JINA_API_KEY). Default.
  local  fastembed cross-encoder on your CPU — free, no key
  none   skip re-ranking; keep the retriever's own order

rerank_with_scores() returns (Document, score) pairs, with scores in 0-1 so
the guarded search tool (tools.py) can gate on RELEVANCE_THRESHOLD. The score
is None when no real score exists (provider "none", or the reranker failed);
the tool then skips the relevance gate and relies on the category filter.
"""

import logging
import math
from functools import lru_cache

from hr_assistant import config

logger = logging.getLogger(__name__)

JINA_RERANK_URL = "https://api.jina.ai/v1/rerank"


@lru_cache(maxsize=1)
def _local_model():
    """Load the cross-encoder once per process (downloads on first use)."""
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    return TextCrossEncoder(model_name=config.RERANKER_MODEL_NAME)


def _rerank_local(query: str, candidates: list, top_n: int) -> list[tuple]:
    raw = list(_local_model().rerank(query, [c.page_content for c in candidates]))
    scores = [1.0 / (1.0 + math.exp(-float(s))) for s in raw]  # logits -> 0-1
    order = sorted(range(len(candidates)), key=lambda i: scores[i], reverse=True)
    return [(candidates[i], scores[i]) for i in order[:top_n]]


def _rerank_jina(query: str, candidates: list, top_n: int) -> list[tuple]:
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
    return [(candidates[r["index"]], r["relevance_score"]) for r in response.json()["results"]]


def _rerank_none(query: str, candidates: list, top_n: int) -> list[tuple]:
    return [(c, None) for c in candidates[:top_n]]


# provider name -> a Reranker (see interfaces.py). Add one here, nothing else changes.
RERANKERS = {"jina": _rerank_jina, "local": _rerank_local, "none": _rerank_none}


def rerank_with_scores(query: str, candidates: list, top_n: int = config.TOP_K_RESULTS) -> list[tuple]:
    """Re-rank `candidates` (a wide shortlist — see RERANK_CANDIDATE_K) and
    return up to `top_n` (Document, score) pairs, best first. If the reranker
    fails, fall back to the retriever's own order (score None) so the user
    still gets an answer."""
    if not candidates:
        return []

    try:
        reranker = RERANKERS.get(config.RERANKER_PROVIDER)
        if reranker is None:
            raise ValueError(f"Unknown RERANKER_PROVIDER: {config.RERANKER_PROVIDER!r}")
        return reranker(query, candidates, top_n)
    except Exception:
        logger.exception("Re-ranking failed — falling back to retrieval order.")
        return _rerank_none(query, candidates, top_n)


def rerank(query: str, candidates: list, top_n: int = config.TOP_K_RESULTS) -> list:
    """Just the re-ordered Documents, no scores."""
    return [doc for doc, _score in rerank_with_scores(query, candidates, top_n)]
