# HR Policy Assistant — Basic RAG

> **This is the `basic-rag` branch — stage 1 of 3.**
> A plain, working RAG agent: ingestion, hybrid search, re-ranking, an
> agent with memory, a CLI and a Streamlit UI, LangGraph Studio. No
> guardrails, no evaluation, no deployment — those come next.
>
> | Branch | Adds |
> |---|---|
> | **`basic-rag`** *(here)* | the RAG pipeline end to end |
> | `security` | safety guardrails, scope filter, semantic cache, evaluation, red-team, LLM fallback |
> | `deployment` | Docker, Cloud Run, Google OAuth |

A RAG agent that answers HR-policy questions from real policy documents —
retrieval, metadata plumbing, hybrid (vector + keyword) search, and Jina
re-ranking for grounded, cited answers. The default setup is **free and needs
no Google Cloud project**: Gemini through a free Google AI Studio key, with
Jina embeddings + reranker (free key; local models also supported), Supabase
(Postgres + pgvector) as the vector store and local document storage.

## Quick start

```bash
cp .env.example .env          # then put your GOOGLE_API_KEY in it
pip install -r requirements.txt

python ingest.py              # data/ -> storage/ -> Supabase (run once)
python main.py                # CLI demo
streamlit run app.py          # chat UI
```

`.env` needs `GOOGLE_API_KEY` (free: https://aistudio.google.com/apikey),
`JINA_API_KEY` (free: https://jina.ai) for embeddings + reranking, and
`SUPABASE_DB_URL` (free project: https://supabase.com — see QUICK_START.md).
No Jina key? Set `EMBEDDING_PROVIDER=local` and `RERANKER_PROVIDER=local`.
To use another model set `LLM_PROVIDER` to `openai`, `groq` or `ollama` — see `.env.example`.
`LANGSMITH_API_KEY` + `LANGSMITH_TRACING=true` are optional.

## Project layout

```
hr_assistant/
├── config.py  interfaces.py  logging_config.py  tracing.py   shared
├── pipeline.py  studio_graph.py                              wiring
├── ingestion/   document_loader, processor, splitter, ingest
├── retrieval/   db, pg_schema, vector_store, embeddings, reranker
├── agent/       builder, tools, prompts, llm, thread_memory, semantic_cache
├── security/    guardrails
└── evaluation/  runner, dataset
tests/           offline tests
```

Read in this order: `config.py`, `ingestion/`, `retrieval/`, `agent/`, `security/`, then
`pipeline.py`. The entry scripts (`ingest.py`, `main.py`, `app.py`) are at the repo root.

## The scripts

| Command | What it does |
|---|---|
| `python ingest.py` | Ingest the corpus: `data/` → `storage/raw` → `storage/processed` (pdf/docx/pptx parsed once) → Supabase. Builds **both** collections. `--force` to rebuild, `--hr-only` / `--noisy-only` to limit scope. |
| `python main.py` | CLI demo — a few questions through the agent. Bootstraps ingestion on first run if needed. |
| `streamlit run app.py` | The chat UI. One conversation thread per browser session. |
| `python -m hr_assistant.tracing` | Check that LangSmith tracing is wired up. |
| `langgraph dev` | Open LangGraph Studio on the agent graph. |

## How it works

```
question
  -> agent (LangChain create_agent + InMemorySaver memory)
       -> search_hr_policy tool
            -> Supabase hybrid retrieve (wide: RERANK_CANDIDATE_K)
            -> cross-encoder reranker (narrow: TOP_K_RESULTS)  ->  cited chunks
  -> the LLM writes the answer from those chunks  ->  answer + citation
```

Ingestion is a **separate** step — `hr_assistant/ingestion/ingest.py` is the only
writer to Supabase. Everything else connects to what it built.

## Security layers (Phase 2 — branch `phase-2-security`)

`ask()` in `hr_assistant/pipeline.py` now runs every question through:

```
input guardrail (question + last 6 user turns) -> semantic cache -> agent
  -> output guardrail -> cache store
```

| Layer | Where | What it stops |
|---|---|---|
| Safety guardrail | `guardrails.py` | prompt injection, jailbreaks, persona changes, unsafe / leaked content |
| Scope guardrail | `tools.py` | non-HR documents can't be retrieved; weak matches return NOT_FOUND |
| Identity lock | `prompts.py` | "you are now X" style persona hijacks |
| Semantic cache | `semantic_cache.py` | repeat questions skip the LLM (in memory, per process) |
| LLM fallback | `llm.py` | `LLM_PROVIDER=litellm`: Gemini, then Groq / OpenAI on failure |

Test it: `python demo_reliability.py` (walkthrough), `python redteam_test.py`
(7 attacks, plain vs guarded), `python evaluate.py` (LangSmith quality scores).

## Design (SOLID)

- **One job per module:** `db.py` (connection), `pg_schema.py` (tables), `vector_store.py` (search and upsert).
- **Extend without editing the dispatch:** `LLM_PROVIDERS`, `EMBEDDING_PROVIDERS`, `RERANKERS` and
  `GUARDRAIL_PROVIDERS` are registries. A new provider also needs its default model / key check in `config.py`.
- **Depend on contracts:** `interfaces.py`. The search tools, vector store, cache and `ask()` accept
  their collaborators as optional arguments, so tests pass in fakes.

Offline tests (no keys, no network): `pip install pytest`, then `python -m pytest tests`.

## Deployment

Google login with an employee allow-list, Docker for local runs, Streamlit
Community Cloud for hosting: see [DEPLOYMENT.md](DEPLOYMENT.md). For local use
without login, set `ALLOW_OPEN_MODE=true` in `.env`.

## Documentation

Read `docs/` in order — [01 Overview](docs/01-overview.md)–[08 The Agent](docs/08-the-agent.md)
for this stage. The `docs/` and `commands/` pages still describe the original Google Cloud +
Jina setup; the code now follows `.env.example`.
