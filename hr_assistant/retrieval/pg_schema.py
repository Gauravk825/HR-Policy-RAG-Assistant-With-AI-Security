"""08b · pg_schema — the table layout of a collection.

One table per collection, e.g. `chunks_hr_policies`:

    id uuid | content text | metadata jsonb | embedding vector(N) | fts tsvector
"""

import re

from hr_assistant.interfaces import Database


def table_name(collection_name: str) -> str:
    """Collection name -> a safe table name (letters, digits, underscores)."""
    return "chunks_" + re.sub(r"[^a-z0-9_]", "_", collection_name.lower())


def has_rows(db: Database, table: str) -> bool:
    """True only if the table exists AND has at least one row in it."""
    rows = db.execute("select to_regclass(%s)", (f"public.{table}",), fetch=True)
    if not rows or rows[0][0] is None:
        return False
    return db.execute(f"select count(*) from {table}", fetch=True)[0][0] > 0


def drop_table(db: Database, table: str) -> None:
    db.execute(f"drop table if exists {table}")


def create_table(db: Database, table: str, dim: int) -> None:
    db.execute("create extension if not exists vector")
    db.execute(
        f"create table if not exists {table} ("
        f" id uuid primary key,"
        f" content text not null,"
        f" metadata jsonb not null default '{{}}'::jsonb,"
        f" embedding vector({dim}) not null,"
        f" fts tsvector generated always as (to_tsvector('english', content)) stored)"
    )
    db.execute(f"create index if not exists {table}_emb on {table} using hnsw (embedding vector_cosine_ops)")
    db.execute(f"create index if not exists {table}_fts on {table} using gin (fts)")
    db.execute(f"create index if not exists {table}_cat on {table} ((metadata->>'policy_category'))")
    # Supabase exposes public tables through its REST API. RLS on with no
    # policies = the public anon key can read nothing. Our direct Postgres
    # connection is unaffected.
    db.execute(f"alter table {table} enable row level security")
