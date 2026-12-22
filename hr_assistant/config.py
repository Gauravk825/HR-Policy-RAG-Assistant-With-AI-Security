"""01 · config — every setting, read from .env. Everything imports this.

config.py holds values only (keys, URLs, model ids, sizes). The
system-prompt text lives next door in prompts.py (02).

Free-tier setup — no Google Cloud project, no billing account:
  - LLM         : Gemini (Google AI Studio key) / OpenAI / Groq / Ollama
  - Embeddings  : Jina (default) / local fastembed model (no key) / OpenAI / Ollama
  - Reranker    : Jina (default) / local fastembed cross-encoder (no key) / none
  - Vector store: Supabase pgvector (default) / Qdrant (local folder, Docker or Cloud)
  - Documents   : local disk (data/ -> storage/)

Every name below is ALWAYS defined (None when unused), so other modules can
import it without caring which provider is selected.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _path(env_name: str, default: str) -> Path:
    """A path setting. Relative values are resolved against the project root,
    so the app works no matter which folder it is started from."""
    p = Path(os.getenv(env_name, default))
    return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()


## DOCUMENT STORAGE — local disk

SOURCE_DATA_DIR = _path("SOURCE_DATA_DIR", "data")  # the files shipped in the repo
SOURCE_HR_GLOB = "*.txt"
SOURCE_NOISE_SUBDIR = "noise"

DATA_DIR = _path("DATA_DIR", "storage")  # working copy + parsed text (git-ignored)
RAW_HR_DIR = DATA_DIR / "raw" / "hr-policies"
RAW_NOISE_DIR = DATA_DIR / "raw" / "other-data"
PROCESSED_HR_DIR = DATA_DIR / "processed" / "hr-policies"
PROCESSED_NOISE_DIR = DATA_DIR / "processed" / "other-data"

## LLM PROVIDER — gemini (default), openai, groq or ollama

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").lower()

# Keys. Gemini accepts either GOOGLE_API_KEY or GEMINI_API_KEY.
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

_LLM_DEFAULT_MODELS = {
    "gemini": "gemini-2.5-flash",
    "openai": "gpt-4o-mini",
    "groq": "llama-3.3-70b-versatile",
    "ollama": "llama3.1",
}
if LLM_PROVIDER not in _LLM_DEFAULT_MODELS:
    raise ValueError(f"Unknown LLM_PROVIDER: {LLM_PROVIDER!r}. Use: {', '.join(_LLM_DEFAULT_MODELS)}")
LLM_MODEL_NAME = os.getenv("LLM_MODEL_NAME") or _LLM_DEFAULT_MODELS[LLM_PROVIDER]

## JINA — one key serves both embeddings and the reranker (free tier)

JINA_API_KEY = os.getenv("JINA_API_KEY")

## EMBEDDINGS — jina (default), local, openai or ollama

EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "jina").lower()

_EMBEDDING_DEFAULT_MODELS = {
    "jina": "jina-embeddings-v2-base-en",  # 768 dims
    "local": "BAAI/bge-small-en-v1.5",  # fastembed / ONNX, ~130 MB, 384 dims, no key
    "openai": "text-embedding-3-small",
    "ollama": "nomic-embed-text",
}
if EMBEDDING_PROVIDER not in _EMBEDDING_DEFAULT_MODELS:
    raise ValueError(
        f"Unknown EMBEDDING_PROVIDER: {EMBEDDING_PROVIDER!r}. Use: {', '.join(_EMBEDDING_DEFAULT_MODELS)}"
    )
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME") or _EMBEDDING_DEFAULT_MODELS[EMBEDDING_PROVIDER]

## RERANKER — jina (default), local or none

RERANKER_PROVIDER = os.getenv("RERANKER_PROVIDER", "jina").lower()

_RERANKER_DEFAULT_MODELS = {
    "jina": "jina-reranker-v2-base-multilingual",
    "local": "Xenova/ms-marco-MiniLM-L-6-v2",  # fastembed cross-encoder, no key
    "none": None,
}
if RERANKER_PROVIDER not in _RERANKER_DEFAULT_MODELS:
    raise ValueError(
        f"Unknown RERANKER_PROVIDER: {RERANKER_PROVIDER!r}. Use: {', '.join(_RERANKER_DEFAULT_MODELS)}"
    )
RERANKER_MODEL_NAME = os.getenv("RERANKER_MODEL_NAME") or _RERANKER_DEFAULT_MODELS[RERANKER_PROVIDER]

## VECTOR STORE — supabase (default) or qdrant

VECTOR_STORE = os.getenv("VECTOR_STORE", "supabase").lower()
if VECTOR_STORE not in ("supabase", "qdrant"):
    raise ValueError(f"Unknown VECTOR_STORE: {VECTOR_STORE!r}. Use: supabase, qdrant")

# Supabase = Postgres + pgvector. Use the POOLER connection string
# (Project Settings -> Database -> Connection string -> "Session pooler").
SUPABASE_DB_URL = os.getenv("SUPABASE_DB_URL")

# The collection names below are used by both backends (for Supabase each
# becomes a table called chunks_<name>).

## QDRANT (only when VECTOR_STORE=qdrant)
#
#  QDRANT_URL empty  -> local mode: Qdrant runs inside this process and saves
#                       to QDRANT_PATH. Nothing to install. Only ONE process
#                       can open the folder at a time (stop the app before
#                       re-running ingest.py).
#  QDRANT_URL set    -> a Qdrant server: Docker (http://localhost:6333) or
#                       Qdrant Cloud (add QDRANT_API_KEY).

QDRANT_URL = os.getenv("QDRANT_URL") or None
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY") or None
QDRANT_PATH = _path("QDRANT_PATH", "qdrant_storage")

QDRANT_COLLECTION_NAME = os.getenv("QDRANT_COLLECTION_NAME", "hr_policies")
QDRANT_NOISY_COLLECTION_NAME = os.getenv("QDRANT_NOISY_COLLECTION_NAME", "hr_policies_noisy_demo")

## CHUNK / TEXT SPLITTING

CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "60"))

## RETRIEVAL RESULTS

# Broad questions ("list all maternity leave provisions") need enough
# chunks in context to answer in full; at CHUNK_SIZE=500 a single
# multi-section policy doc is often 4-5 chunks, so a small top_k can't
# return the whole thing no matter how the prompt is worded.
TOP_K_RESULTS = int(os.getenv("TOP_K_RESULTS", "5"))
RERANK_CANDIDATE_K = int(os.getenv("RERANK_CANDIDATE_K", "12"))  # wider shortlist before re-ranking

## LANGSMITH — request tracing (env-var based; langchain auto-traces)

LANGSMITH_TRACING = os.getenv("LANGSMITH_TRACING", "false")
LANGSMITH_ENDPOINT = os.getenv("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com")
LANGSMITH_API_KEY = os.getenv("LANGSMITH_API_KEY")
LANGSMITH_PROJECT = os.getenv("LANGSMITH_PROJECT", "hr-policy-assistant")


def _is_missing(value: "str | None") -> bool:
    """Empty, or still the 'your-...-here' placeholder from .env.example."""
    if not value or not value.strip():
        return True
    v = value.strip().lower()
    return v.startswith("your-") or v.endswith("-here")


def check_api_keys() -> None:
    """Stop early with a clear message if a required key/config is missing."""
    missing = []

    llm_keys = {
        "gemini": ("GOOGLE_API_KEY", GOOGLE_API_KEY),
        "openai": ("OPENAI_API_KEY", OPENAI_API_KEY),
        "groq": ("GROQ_API_KEY", GROQ_API_KEY),
    }
    if LLM_PROVIDER in llm_keys:
        name, value = llm_keys[LLM_PROVIDER]
        if _is_missing(value):
            missing.append(f"{name} (LLM_PROVIDER={LLM_PROVIDER})")

    if EMBEDDING_PROVIDER == "openai" and _is_missing(OPENAI_API_KEY):
        missing.append("OPENAI_API_KEY (EMBEDDING_PROVIDER=openai)")

    if "jina" in (EMBEDDING_PROVIDER, RERANKER_PROVIDER) and _is_missing(JINA_API_KEY):
        missing.append("JINA_API_KEY (EMBEDDING_PROVIDER or RERANKER_PROVIDER is jina)")

    if VECTOR_STORE == "supabase" and _is_missing(SUPABASE_DB_URL):
        missing.append("SUPABASE_DB_URL (VECTOR_STORE=supabase)")

    if VECTOR_STORE == "qdrant" and QDRANT_URL and QDRANT_URL.startswith("https") and _is_missing(QDRANT_API_KEY):
        missing.append("QDRANT_API_KEY (QDRANT_URL points at Qdrant Cloud)")

    if missing:
        raise ValueError(
            "Missing required .env values for your configuration: " + ", ".join(missing)
            + ". See .env.example."
        )
