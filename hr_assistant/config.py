"""01 · config — every setting, read from .env. Everything imports this.

config.py holds values only (keys, URLs, model ids, sizes). The
system-prompt text lives next door in prompts.py (02).

Free-tier setup — no Google Cloud project, no billing account:
  - LLM         : Gemini (Google AI Studio key) / OpenAI / Groq / Ollama,
                  or "litellm" = Gemini primary + automatic fallback chain
  - Embeddings  : Jina (default) / local fastembed model (no key) / OpenAI / Ollama
  - Reranker    : Jina (default) / local fastembed cross-encoder (no key) / none
  - Vector store: Supabase (Postgres + pgvector)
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

## LLM PROVIDER — gemini (default), openai, groq, ollama or litellm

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
    "litellm": "gemini-2.5-flash",  # litellm = this Gemini model first, then FALLBACK_MODELS
}
if LLM_PROVIDER not in _LLM_DEFAULT_MODELS:
    raise ValueError(f"Unknown LLM_PROVIDER: {LLM_PROVIDER!r}. Use: {', '.join(_LLM_DEFAULT_MODELS)}")
LLM_MODEL_NAME = os.getenv("LLM_MODEL_NAME") or _LLM_DEFAULT_MODELS[LLM_PROVIDER]

# LLM_PROVIDER=litellm only: models tried, in order, if the primary (Gemini)
# keeps failing after its retries — rate limit, timeout, outage. Written as
# "<provider>/<model>"; providers: groq, openai, ollama, gemini. A fallback
# whose API key is missing is skipped with a warning (see hr_assistant/agent/llm.py).
FALLBACK_MODELS = [
    m.strip()
    for m in os.getenv("FALLBACK_MODELS", "groq/llama-3.3-70b-versatile,openai/gpt-4o-mini").split(",")
    if m.strip()
]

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

## VECTOR STORE — Supabase (Postgres + pgvector)

# Use the POOLER connection string
# (Project Settings -> Database -> Connection string -> "Session pooler").
SUPABASE_DB_URL = os.getenv("SUPABASE_DB_URL")

# Each collection is one Supabase table, named chunks_<collection name>.
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "hr_policies")  # HR policies only — the app uses this
NOISY_COLLECTION_NAME = os.getenv("NOISY_COLLECTION_NAME", "hr_policies_noisy_demo")  # HR + unrelated docs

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

## SCOPE GUARDRAIL — see hr_assistant/agent/tools.py

# Exact values used in each policy file's "Policy Category:" line. The guarded
# search tool hard-filters retrieval to these, so Finance/Sales/Operations
# chunks can never be returned, however similar they look.
HR_POLICY_CATEGORIES = {
    "Leave", "Work From Home", "Probation", "Notice Period", "Reimbursement",
    "Code of Conduct", "Holidays", "Maternity Paternity", "Travel Expense", "Exit Process",
}

# Post-rerank score floor (0-1). Below it the tool answers NOT_FOUND instead of
# returning a weak match. Calibrated for Jina scores; the local reranker's
# scores are squashed to 0-1 with a sigmoid but sit on a different scale —
# re-tune this against real questions if you change RERANKER_PROVIDER.
RELEVANCE_THRESHOLD = float(os.getenv("RELEVANCE_THRESHOLD", "0.35"))

## SAFETY GUARDRAIL — screens every question and every answer

# "llm"  : one cheap structured-output call to the app's own LLM classifies the
#          text safe/unsafe (prompt injection, jailbreak, harmful content,
#          leaked personal data, persona reassignment). No extra service.
# "promptguard+llm" : Meta's Llama Prompt Guard 2 (a small local classifier,
#          run through `transformers`) screens each INPUT first, then the LLM
#          check runs as above. Output is checked by the LLM only. Optional,
#          heavier install (torch + transformers) and a Hugging Face login with
#          Meta's license accepted — see hr_assistant/security/guardrails.py.
# "none" : disabled.
GUARDRAIL_PROVIDER = os.getenv("GUARDRAIL_PROVIDER", "llm").lower()
if GUARDRAIL_PROVIDER not in ("llm", "promptguard+llm", "none"):
    raise ValueError(f"Unknown GUARDRAIL_PROVIDER: {GUARDRAIL_PROVIDER!r}. Use: llm, promptguard+llm, none")

# promptguard+llm only. The input is blocked when the model's "malicious"
# probability reaches this (0-1). Lower = stricter. Tune with redteam_test.py.
PROMPT_GUARD_MODEL = os.getenv("PROMPT_GUARD_MODEL", "meta-llama/Llama-Prompt-Guard-2-86M")
PROMPT_GUARD_THRESHOLD = float(os.getenv("PROMPT_GUARD_THRESHOLD", "0.5"))

# What to do when the guardrail call ITSELF errors (not a content block).
# Input fails closed (an unscreened prompt never reaches the model); output
# fails open (don't throw away an answer the model already produced).
GUARDRAIL_FAIL_OPEN_INPUT = os.getenv("GUARDRAIL_FAIL_OPEN_INPUT", "false").strip().lower() == "true"
GUARDRAIL_FAIL_OPEN_OUTPUT = os.getenv("GUARDRAIL_FAIL_OPEN_OUTPUT", "false").strip().lower() == "true"

# The input check also sees this many recent USER turns (0 = off), so a
# multi-turn attack that looks harmless message by message is caught.
GUARDRAIL_HISTORY_TURNS = int(os.getenv("GUARDRAIL_HISTORY_TURNS", "6"))

## SEMANTIC CACHE — in memory, per process

SEMANTIC_CACHE_THRESHOLD = float(os.getenv("SEMANTIC_CACHE_THRESHOLD", "0.93"))  # cosine similarity = hit
SEMANTIC_CACHE_MAX_ENTRIES = int(os.getenv("SEMANTIC_CACHE_MAX_ENTRIES", "500"))
SEMANTIC_CACHE_TTL_SECONDS = int(os.getenv("SEMANTIC_CACHE_TTL_SECONDS", "3600"))  # 0 = never expire

## EVALUATION JUDGE — Groq, used only by evaluate.py

# A different model family from the app's Gemini, so it isn't grading itself.
# Needs GROQ_API_KEY and LANGSMITH_API_KEY.
GROQ_BASE_URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
JUDGE_MODEL_NAME = os.getenv("JUDGE_MODEL_NAME", "openai/gpt-oss-120b")

## ACCESS CONTROL — Google login (see app.py and security/access.py)

# Comma-separated emails allowed past the login. Empty = nobody gets in.
ALLOWED_EMPLOYEE_EMAILS = frozenset(
    e.strip().lower() for e in os.getenv("ALLOWED_EMPLOYEE_EMAILS", "").split(",") if e.strip()
)
# Run the web app with NO login when [auth] secrets are absent. For local
# development only — never set this on a hosted deployment.
ALLOW_OPEN_MODE = os.getenv("ALLOW_OPEN_MODE", "false").strip().lower() == "true"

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
    llm_keys["litellm"] = ("GOOGLE_API_KEY", GOOGLE_API_KEY)  # primary; fallbacks are optional
    if LLM_PROVIDER in llm_keys:
        name, value = llm_keys[LLM_PROVIDER]
        if _is_missing(value):
            missing.append(f"{name} (LLM_PROVIDER={LLM_PROVIDER})")

    if EMBEDDING_PROVIDER == "openai" and _is_missing(OPENAI_API_KEY):
        missing.append("OPENAI_API_KEY (EMBEDDING_PROVIDER=openai)")

    if "jina" in (EMBEDDING_PROVIDER, RERANKER_PROVIDER) and _is_missing(JINA_API_KEY):
        missing.append("JINA_API_KEY (EMBEDDING_PROVIDER or RERANKER_PROVIDER is jina)")

    if _is_missing(SUPABASE_DB_URL):
        missing.append("SUPABASE_DB_URL")

    if missing:
        raise ValueError(
            "Missing required .env values for your configuration: " + ", ".join(missing)
            + ". See .env.example."
        )
