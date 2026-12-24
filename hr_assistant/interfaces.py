"""interfaces — the small contracts the high-level code depends on.

pipeline.py, tools.py and vector_store.py are written against these, not
against a particular class, so any object with the right methods can be
passed in (a different backend, or a fake in a test). They are typing
Protocols: nothing has to inherit from them.

Embeddings have no entry here — LangChain's `Embeddings` base class is
already that contract.
"""

from typing import Any, Protocol

from langchain_core.documents import Document


class Database(Protocol):
    """Runs SQL (see db.PostgresDatabase)."""

    def execute(self, sql: str, params: Any = None, fetch: bool = False, many: bool = False) -> Any: ...


class SearchableStore(Protocol):
    """Anything the retriever can search (see vector_store.PgVectorStore)."""

    def search(self, query: str, k: int, filter_categories: "list[str] | None" = None) -> list[Document]: ...


class Reranker(Protocol):
    """(query, candidates, top_n) -> [(Document, score or None)], best first."""

    def __call__(self, query: str, candidates: list, top_n: int) -> list[tuple]: ...


class SafetyCheck(Protocol):
    """text -> (allowed, reason). See guardrails.check_input / check_output."""

    def __call__(self, text: str) -> tuple[bool, str]: ...


class AnswerCache(Protocol):
    """See semantic_cache.SemanticCache."""

    def lookup(self, question: str) -> "str | None": ...

    def store(self, question: str, answer: str) -> None: ...
