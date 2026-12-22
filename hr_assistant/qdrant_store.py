"""08a · qdrant_store — Qdrant implementation of the vector store (VECTOR_STORE=qdrant).

Covers retrieval, metadata filtering, and hybrid (dense + sparse) search.

DENSE  - vector search (meaning)
SPARSE - BM25 keyword search

Qdrant runs one of two ways (see config.py):
  - local  : inside this process, saved to config.QDRANT_PATH. No server.
  - server : config.QDRANT_URL (Docker or Qdrant Cloud).

Two entry points:
  - build_vector_store(chunks, ...)  — embed + upsert. Only ingestion (09) calls this.
  - load_vector_store(name)          — connect to an EXISTING collection, no
                            embedding. pipeline / evaluation use this.

Everything shares ONE QdrantClient per process: local mode locks the storage
folder, so two clients on the same folder would fail.
"""

import logging
import uuid
from functools import lru_cache

from langchain_qdrant import FastEmbedSparse, QdrantVectorStore, RetrievalMode
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchAny,
    PayloadSchemaType,
    SparseVectorParams,
    VectorParams,
)

from hr_assistant import config
from hr_assistant.embeddings import get_embeddings_model

logger = logging.getLogger(__name__)

_ID_NAMESPACE = uuid.UUID("5b9c1a1e-8b1a-4f7d-9d5e-2b6a7c9d1e3f")  # fixed, arbitrary
_SPARSE_MODEL = "Qdrant/bm25"  # keyword search

# Fixed vector names, so a collection built by build_vector_store() is always
# readable by load_vector_store().
_DENSE_NAME = "dense"
_SPARSE_NAME = "sparse"


@lru_cache(maxsize=1)
def _qdrant_client() -> QdrantClient:
    """One client for the whole process."""
    if config.QDRANT_URL:
        return QdrantClient(url=config.QDRANT_URL, api_key=config.QDRANT_API_KEY)
    config.QDRANT_PATH.mkdir(parents=True, exist_ok=True)
    return QdrantClient(path=str(config.QDRANT_PATH))


def collection_exists(collection_name: str) -> bool:
    """True only if the collection exists AND has at least one point in it."""
    client = _qdrant_client()
    if not client.collection_exists(collection_name):
        return False
    return client.count(collection_name).count > 0


def _make_store(collection_name: str, hybrid: bool) -> QdrantVectorStore:
    """Wrap an existing collection (which must already have been created
    with the same hybrid setting)."""
    kwargs = dict(
        client=_qdrant_client(),
        collection_name=collection_name,
        embedding=get_embeddings_model(),
        vector_name=_DENSE_NAME,
    )
    if hybrid:
        kwargs["sparse_embedding"] = FastEmbedSparse(model_name=_SPARSE_MODEL)
        kwargs["sparse_vector_name"] = _SPARSE_NAME
        kwargs["retrieval_mode"] = RetrievalMode.HYBRID
    else:
        kwargs["retrieval_mode"] = RetrievalMode.DENSE
    return QdrantVectorStore(**kwargs)


def load_vector_store(
    collection_name: str = config.QDRANT_COLLECTION_NAME,
    hybrid: bool = True,
) -> QdrantVectorStore:
    """Connect to an existing Qdrant collection — no embedding, no upsert.

    Raises if the collection isn't there yet; the fix is always to run the
    ingestion pipeline once (`python ingest.py`)."""
    if not collection_exists(collection_name):
        raise RuntimeError(
            f"Qdrant collection '{collection_name}' is missing or empty. "
            f"Run `python ingest.py` once to ingest the corpus."
        )
    return _make_store(collection_name, hybrid)


def _stable_chunk_id(chunk) -> str:
    """Deterministic point ID from (source, chunk text) — the same chunk
    always maps to the same Qdrant point ID, so re-running `ingest.py`
    overwrites instead of inserting duplicates."""
    key = f"{chunk.metadata.get('source', '')}::{chunk.page_content}"
    return str(uuid.uuid5(_ID_NAMESPACE, key))


def _create_collection(collection_name: str, vector_size: int, hybrid: bool) -> None:
    client = _qdrant_client()
    client.create_collection(
        collection_name=collection_name,
        vectors_config={_DENSE_NAME: VectorParams(size=vector_size, distance=Distance.COSINE)},
        sparse_vectors_config={_SPARSE_NAME: SparseVectorParams()} if hybrid else None,
    )
    # Qdrant needs a payload index to filter on a field — get_retriever's
    # filter_categories fails with "Index required but not found" without it.
    client.create_payload_index(
        collection_name=collection_name,
        field_name="metadata.policy_category",
        field_schema=PayloadSchemaType.KEYWORD,
    )


def build_vector_store(
    chunks,
    hybrid: bool = True,
    collection_name: str = config.QDRANT_COLLECTION_NAME,
    recreate: bool = False,
) -> QdrantVectorStore:
    """Embed every chunk and upsert into a Qdrant collection.

    recreate=True drops the collection first — a true rebuild: stale chunks
    from deleted/edited documents disappear, and a new embedding model (a
    different vector size) works. Without it, an existing collection is
    upserted into.

    hybrid=True (the default, matching load_vector_store) also stores sparse
    (BM25) vectors — a dense-only collection can't later be opened in hybrid
    mode. ingestion also builds the mixed config.QDRANT_NOISY_COLLECTION_NAME.
    """
    client = _qdrant_client()
    embeddings_model = get_embeddings_model()

    if recreate and client.collection_exists(collection_name):
        client.delete_collection(collection_name)
        logger.info("Dropped collection '%s' for a clean rebuild.", collection_name)

    if not client.collection_exists(collection_name):
        vector_size = len(embeddings_model.embed_query("dimension probe"))
        _create_collection(collection_name, vector_size, hybrid)

    store = _make_store(collection_name, hybrid)
    store.add_documents(chunks, ids=[_stable_chunk_id(c) for c in chunks])
    return store


def get_retriever(
    vector_store: QdrantVectorStore,
    k: int = config.TOP_K_RESULTS,
    filter_categories: set[str] | list[str] | None = None,
):
    """Turn a vector store into a retriever.

    filter_categories restricts results to an allow-list of policy
    categories — pass a single-element set to search one category only.
    """
    search_kwargs = {"k": k}

    if filter_categories:
        search_kwargs["filter"] = Filter(
            must=[FieldCondition(key="metadata.policy_category",
                    match=MatchAny(any=list(filter_categories)))]
        )

    return vector_store.as_retriever(search_kwargs=search_kwargs)
