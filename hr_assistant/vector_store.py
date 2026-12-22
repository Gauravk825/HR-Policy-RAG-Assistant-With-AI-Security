"""08 · vector_store — one door to the vector database.

config.VECTOR_STORE picks the backend:

  supabase  Postgres + pgvector on Supabase (free tier)  -> pg_store.py     (08b)
  qdrant    Qdrant, local folder / Docker / Cloud        -> qdrant_store.py (08a)

Both expose the same four functions, so the rest of the app (ingestion,
pipeline, tools) never knows which one is running. The backend module is
imported lazily, so you only need the packages of the one you use.

  - build_vector_store(chunks, ...)  — embed + upsert. Only ingestion (09) calls this.
  - load_vector_store(name)          — connect to an EXISTING collection, no
                            embedding. pipeline / evaluation use this.
  - collection_exists(name)          — True if it exists and has data.
  - get_retriever(store, k, ...)     — a LangChain retriever, optionally
                            filtered to a set of policy categories.
"""

from hr_assistant import config


def _backend():
    if config.VECTOR_STORE == "supabase":
        from hr_assistant import pg_store

        return pg_store
    if config.VECTOR_STORE == "qdrant":
        from hr_assistant import qdrant_store

        return qdrant_store
    raise ValueError(f"Unknown VECTOR_STORE: {config.VECTOR_STORE!r}")


def collection_exists(collection_name: str) -> bool:
    return _backend().collection_exists(collection_name)


def load_vector_store(collection_name: str = config.QDRANT_COLLECTION_NAME, hybrid: bool = True):
    return _backend().load_vector_store(collection_name, hybrid)


def build_vector_store(
    chunks,
    hybrid: bool = True,
    collection_name: str = config.QDRANT_COLLECTION_NAME,
    recreate: bool = False,
):
    return _backend().build_vector_store(
        chunks, hybrid=hybrid, collection_name=collection_name, recreate=recreate
    )


def get_retriever(vector_store, k: int = config.TOP_K_RESULTS, filter_categories=None):
    return _backend().get_retriever(vector_store, k=k, filter_categories=filter_categories)
