"""08a · db — the Postgres connection to Supabase, and nothing else.

Connection: SUPABASE_DB_URL — use the *pooler* string from Supabase
(Project Settings -> Database -> Connection string). The direct connection is
IPv6-only on the free tier and often fails on home networks.
"""

from functools import lru_cache

import psycopg

from hr_assistant import config


class PostgresDatabase:
    """One connection, reopened if Supabase drops it."""

    def __init__(self, url: str):
        self._url = url
        self._conn: "psycopg.Connection | None" = None

    def _connect(self) -> psycopg.Connection:
        if self._conn is None or self._conn.closed:
            # prepare_threshold=None: Supabase's pooler (transaction mode) does
            # not support prepared statements.
            self._conn = psycopg.connect(self._url, autocommit=True, prepare_threshold=None)
        return self._conn

    def _reset(self) -> None:
        try:
            if self._conn is not None:
                self._conn.close()
        except Exception:
            pass
        self._conn = None

    def execute(self, sql: str, params=None, fetch: bool = False, many: bool = False):
        """Run one statement; reconnect and retry once if the connection died."""
        for attempt in (1, 2):
            try:
                with self._connect().cursor() as cur:
                    if many:
                        cur.executemany(sql, params)
                    else:
                        cur.execute(sql, params)
                    return cur.fetchall() if fetch else None
            except psycopg.OperationalError:
                self._reset()
                if attempt == 2:
                    raise


@lru_cache(maxsize=1)
def default_database() -> PostgresDatabase:
    """The process-wide database, built from config on first use."""
    return PostgresDatabase(config.SUPABASE_DB_URL)
