"""08 · vector_store — store chunk embeddings in Supabase (Postgres + pgvector)
and search them.

One table per collection, e.g. `chunks_hr_policies`:

    id uuid | content text | metadata jsonb | embedding vector(N) | fts tsvector

Hybrid search = DENSE (pgvector cosine) + SPARSE (Postgres full-text), the two
ranked lists merged with Reciprocal Rank Fusion. The `policy_category`
metadata filter works on both halves.

Four entry points:
  - build_vector_store(chunks, ...)  — embed + upsert. Only ingestion (09) calls this.
  - load_vector_store(name)          — connect to an EXISTING collection, no
                            embedding. pipeline / evaluation use this.
  - collection_exists(name)          — True if the table exists and has rows.
  - get_retriever(store, k, ...)     — a LangChain retriever, optionally
                            filtered to a set of policy categories.

Connection: SUPABASE_DB_URL — use the *pooler* string from Supabase
(Project Settings -> Database -> Connection string). The direct connection is
IPv6-only on the free tier and often fails on home networks.
"""

import json
import logging
import re
import uuid
from typing import Any

import psycopg
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from hr_assistant import config
from hr_assistant.embeddings import get_embeddings_model

logger = logging.getLogger(__name__)

_ID_NAMESPACE = uuid.UUID("5b9c1a1e-8b1a-4f7d-9d5e-2b6a7c9d1e3f")  # fixed, arbitrary
_RRF_K = 60  # standard Reciprocal Rank Fusion constant
_EMBED_BATCH = 64


## connection — one per process, reopened if Supabase drops it

_conn: "psycopg.Connection | None" = None


def _connect() -> psycopg.Connection:
    global _conn
    if _conn is None or _conn.closed:
        # prepare_threshold=None: Supabase's pooler (transaction mode) does
        # not support prepared statements.
        _conn = psycopg.connect(config.SUPABASE_DB_URL, autocommit=True, prepare_threshold=None)
    return _conn


def _reset_connection() -> None:
    global _conn
    try:
        if _conn is not None:
            _conn.close()
    except Exception:
        pass
    _conn = None


def _execute(sql: str, params=None, fetch: bool = False, many: bool = False):
    """Run one statement; reconnect and retry once if the connection died."""
    for attempt in (1, 2):
        try:
            with _connect().cursor() as cur:
                if many:
                    cur.executemany(sql, params)
                else:
                    cur.execute(sql, params)
                return cur.fetchall() if fetch else None
        except psycopg.OperationalError:
            _reset_connection()
            if attempt == 2:
                raise


## helpers


def _table(collection_name: str) -> str:
    """Collection name -> a safe table name (letters, digits, underscores)."""
    return "chunks_" + re.sub(r"[^a-z0-9_]", "_", collection_name.lower())


def _vec(values) -> str:
    """pgvector's text format; cast with ::vector in the SQL."""
    return "[" + ",".join(f"{float(x):.8g}" for x in values) + "]"


def _stable_chunk_id(chunk) -> str:
    """Deterministic ID from (source, chunk text): re-running ingest.py
    overwrites instead of inserting duplicates."""
    key = f"{chunk.metadata.get('source', '')}::{chunk.page_content}"
    return str(uuid.uuid5(_ID_NAMESPACE, key))


## the store


class PgVectorStore:
    """A handle on one collection's table. Created by load/build_vector_store."""

    def __init__(self, collection_name: str, hybrid: bool = True):
        self.collection_name = collection_name
        self.table = _table(collection_name)
        self.hybrid = hybrid
        self.embeddings = get_embeddings_model()

    def add_documents(self, chunks, ids: list[str]) -> None:
        sql = (
            f"insert into {self.table} (id, content, metadata, embedding) "
            "values (%s, %s, %s::jsonb, %s::vector) "
            "on conflict (id) do update set content = excluded.content, "
            "metadata = excluded.metadata, embedding = excluded.embedding"
        )
        for start in range(0, len(chunks), _EMBED_BATCH):
            batch = chunks[start:start + _EMBED_BATCH]
            vectors = self.embeddings.embed_documents([c.page_content for c in batch])
            rows = [
                (ids[start + i], c.page_content, json.dumps(c.metadata), _vec(vectors[i]))
                for i, c in enumerate(batch)
            ]
            _execute(sql, rows, many=True)

    def search(self, query: str, k: int, filter_categories: "list[str] | None" = None) -> list[Document]:
        t = self.table
        params: dict[str, Any] = {
            "qv": _vec(self.embeddings.embed_query(query)),
            "qt": query,
            "k": k,
            "n": max(k * 3, 20),  # candidates taken from each ranked list
        }
        flt = ""
        if filter_categories:
            flt = " and metadata->>'policy_category' = any(%(cats)s)"
            params["cats"] = list(filter_categories)

        dense = (
            f"select id, row_number() over (order by embedding <=> %(qv)s::vector) as rn "
            f"from {t} where true{flt} order by embedding <=> %(qv)s::vector limit %(n)s"
        )

        if not self.hybrid:
            sql = (
                f"select t.content, t.metadata from ({dense}) d join {t} t on t.id = d.id "
                f"order by d.rn limit %(k)s"
            )
        else:
            # '&' -> '|': a natural-language question should match chunks that
            # contain ANY of its words (ranked by ts_rank_cd), not all of them.
            sparse = (
                f"select id, row_number() over (order by ts_rank_cd(fts, q) desc) as rn "
                f"from {t}, (select replace(plainto_tsquery('english', %(qt)s)::text, '&', '|')::tsquery as q) s "
                f"where fts @@ q{flt} order by ts_rank_cd(fts, q) desc limit %(n)s"
            )
            sql = (
                f"with dense as ({dense}), sparse as ({sparse}), "
                f"fused as (select id, 1.0 / ({_RRF_K} + rn) as s from dense "
                f"           union all select id, 1.0 / ({_RRF_K} + rn) from sparse) "
                f"select t.content, t.metadata from fused f join {t} t on t.id = f.id "
                f"group by t.id, t.content, t.metadata order by sum(f.s) desc limit %(k)s"
            )

        rows = _execute(sql, params, fetch=True) or []
        return [Document(page_content=content, metadata=metadata or {}) for content, metadata in rows]


class HybridRetriever(BaseRetriever):
    """LangChain retriever over a PgVectorStore (what the search tool calls)."""

    store: Any
    k: int = 5
    filter_categories: "list[str] | None" = None

    def _get_relevant_documents(self, query: str, *, run_manager=None) -> list[Document]:
        return self.store.search(query, self.k, self.filter_categories)


## the four entry points


def collection_exists(collection_name: str) -> bool:
    """True only if the table exists AND has at least one row in it."""
    t = _table(collection_name)
    rows = _execute("select to_regclass(%s)", (f"public.{t}",), fetch=True)
    if not rows or rows[0][0] is None:
        return False
    return _execute(f"select count(*) from {t}", fetch=True)[0][0] > 0


def load_vector_store(
    collection_name: str = config.COLLECTION_NAME,
    hybrid: bool = True,
) -> PgVectorStore:
    """Connect to an existing collection — no embedding, no writes.

    Raises if it isn't there yet; the fix is always `python ingest.py`."""
    if not collection_exists(collection_name):
        raise RuntimeError(
            f"Supabase table for collection '{collection_name}' is missing or empty. "
            f"Run `python ingest.py` once to ingest the corpus."
        )
    return PgVectorStore(collection_name, hybrid)


def _create_table(table: str, dim: int) -> None:
    _execute("create extension if not exists vector")
    _execute(
        f"create table if not exists {table} ("
        f" id uuid primary key,"
        f" content text not null,"
        f" metadata jsonb not null default '{{}}'::jsonb,"
        f" embedding vector({dim}) not null,"
        f" fts tsvector generated always as (to_tsvector('english', content)) stored)"
    )
    _execute(f"create index if not exists {table}_emb on {table} using hnsw (embedding vector_cosine_ops)")
    _execute(f"create index if not exists {table}_fts on {table} using gin (fts)")
    _execute(f"create index if not exists {table}_cat on {table} ((metadata->>'policy_category'))")
    # Supabase exposes public tables through its REST API. RLS on with no
    # policies = the public anon key can read nothing. Our direct Postgres
    # connection is unaffected.
    _execute(f"alter table {table} enable row level security")


def build_vector_store(
    chunks,
    hybrid: bool = True,
    collection_name: str = config.COLLECTION_NAME,
    recreate: bool = False,
) -> PgVectorStore:
    """Embed every chunk and upsert into the collection's table.

    recreate=True drops the table first — a true rebuild: stale chunks vanish
    and a new embedding model (different vector size) works.
    """
    table = _table(collection_name)
    store = PgVectorStore(collection_name, hybrid)

    if recreate:
        _execute(f"drop table if exists {table}")
        logger.info("Dropped table '%s' for a clean rebuild.", table)

    dim = len(store.embeddings.embed_query("dimension probe"))
    _create_table(table, dim)

    store.add_documents(chunks, ids=[_stable_chunk_id(c) for c in chunks])
    return store


def get_retriever(
    vector_store: PgVectorStore,
    k: int = config.TOP_K_RESULTS,
    filter_categories: "set[str] | list[str] | None" = None,
) -> HybridRetriever:
    """Turn a store into a retriever. filter_categories restricts results to
    an allow-list of policy categories."""
    return HybridRetriever(
        store=vector_store,
        k=k,
        filter_categories=list(filter_categories) if filter_categories else None,
    )
