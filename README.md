# HR Policy Assistant — RAG with AI Security

A chat assistant that answers HR-policy questions from real policy documents,
with cited sources, safety guardrails and a Google login restricted to approved
employees. The default stack needs **no Google Cloud billing account**.

## Project phases

The project was built in three phases. Each builds on the one before it, and
`main` has all three.

| Phase | Branch | What it adds |
|---|---|---|
| 1. RAG | `phase-1-rag` | Ingestion, hybrid search, reranking, agent with memory, CLI and Streamlit UI on Supabase |
| 2. AI security | `phase-2-security` | Guardrails, HR scope filter, semantic cache, LLM fallback, red-team tests, subpackage layout |
| 3. Deployment | `phase-3-deployment` | Google login with allow-list, Docker, deployment guide |

The [Future enhancements](#future-enhancements) section lists what is planned next.

## Features

- **Grounded, cited answers** from hybrid search (pgvector + Postgres full-text,
  merged with Reciprocal Rank Fusion) and cross-encoder reranking.
- **Conversation memory**, so follow-up questions work.
- **Layered security:** input and output guardrails, an HR-only scope filter,
  a hardened system prompt and a red-team script.
- **Model fallback** through LiteLLM: Gemini first, then Groq or OpenAI.
- **Semantic cache**, per user, that answers a repeated opening question without a new agent run.
- **Access control:** Google login with an email allow-list.
- **Docker** support and a Streamlit Community Cloud deployment guide.

## Tech stack

| Part | Choice |
|---|---|
| LLM | Gemini 2.5 Flash (Google AI Studio key); Groq / OpenAI fallback |
| Agent | LangChain `create_agent`, LangGraph memory |
| Embeddings and reranker | Jina (local models optional) |
| Vector store | Supabase (Postgres + pgvector) |
| UI | Streamlit |
| Tracing | LangSmith (optional) |

## How it works

```
Google login + allow-list
  -> input guardrail (question + last 6 user turns)
  -> semantic cache ------------------------------> hit: return cached answer
  -> agent (with conversation memory)
       -> search_hr_policy tool
            -> hybrid search, 12 candidates (HR categories only)
            -> rerank to 5, drop weak matches (NOT_FOUND)
       -> the LLM writes a cited answer
  -> output guardrail
  -> cache store
```

| Layer | Where | Purpose |
|---|---|---|
| Access control | `security/access.py` | Only listed, verified emails get in |
| Safety guardrail | `security/guardrails.py` | Screens for prompt injection, jailbreaks, persona changes, unsafe or leaked content |
| Scope filter | `agent/tools.py` | Restricts retrieval to HR categories and rejects weak matches |
| Identity lock | `agent/prompts.py` | Resists "you are now X" persona hijacks |
| Semantic cache | `agent/semantic_cache.py` | In memory, one per user, first question of a conversation only |

If the guardrail itself errors, the input check **fails closed** (the question is
refused) and the output check **fails closed** (the answer is withheld).

The browser never shows error details, and the app stops if `secrets.toml`
exists but cannot be read.

## Quick start

You need Python 3.11 and three keys: [Gemini](https://aistudio.google.com/apikey),
[Jina](https://jina.ai) and a [Supabase](https://supabase.com) database URL.
[QUICK_START.md](QUICK_START.md) walks through the Supabase setup.

```bash
python -m venv venv
venv\Scripts\activate              # macOS / Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env               # then fill it in

python ingest.py                   # data/ -> Supabase (run once)
python main.py                     # command-line demo
streamlit run app.py               # chat UI at http://localhost:8501
```

The web app stays closed until you choose how to run it:

- **Local development, no login:** set `ALLOW_OPEN_MODE=true` in `.env`.
- **Google login:** follow [DEPLOYMENT.md](DEPLOYMENT.md), step 2.

## Configuration

Settings live in `.env`. See [.env.example](.env.example) for the full list.

| Setting | Purpose |
|---|---|
| `GOOGLE_API_KEY` | Gemini (required) |
| `JINA_API_KEY` | Embeddings and reranker (required with the default providers) |
| `SUPABASE_DB_URL` | Database, use the "Session pooler" string (required) |
| `ALLOWED_EMPLOYEE_EMAILS` | Comma-separated emails allowed to log in |
| `ALLOW_OPEN_MODE` | `true` runs without login, for local development only |
| `LLM_PROVIDER` | `gemini` (default), `openai`, `groq`, `ollama` or `litellm` |
| `FALLBACK_MODELS` | Fallback chain for `litellm`, with `GROQ_API_KEY` / `OPENAI_API_KEY` |
| `GUARDRAIL_PROVIDER` | `llm` (default), `promptguard+llm` or `none` |
| `EMBEDDING_PROVIDER`, `RERANKER_PROVIDER` | `local` runs on your CPU with no Jina key (needs `fastembed`) |
| `LANGSMITH_TRACING`, `LANGSMITH_API_KEY` | Optional tracing. It sends questions and answers to LangSmith. |

The login settings (`client_id`, `client_secret`, `cookie_secret`,
`redirect_uri`) go in `.streamlit/secrets.toml`, not in `.env`. Both files are
git-ignored. In TOML, every text value needs quotes.

## Data ingestion

Ingestion is a separate step that you run with `python ingest.py`. The web app
does not re-read the files when answering; it searches the Supabase tables.

### Source files

- `data/*.txt` — the HR policies. Each has a `Policy Category:` line.
- `data/noise/` — unrelated business files (PDF, DOCX, PPTX, TXT) used to test
  that the scope filter keeps them out of answers.

### Pipeline

```
data/*.txt     --copy-->  storage/raw/hr-policies/ --------------> chunk -> embed -> chunks_hr_policies
                                     |                                               (used by the app)
                                     | parse to JSON
data/noise/*   --copy-->  storage/raw/other-data/  --+
                                                     v
                                          storage/processed/ ----> chunk -> embed -> chunks_hr_policies_noisy_demo
                                                                                     (demo and red-team)
```

| Step | What happens | Code (`hr_assistant/`) |
|---|---|---|
| 1. Copy | Files are copied from `data/` to `storage/raw/` | `ingestion/ingest.py` |
| 2. Parse | For the mixed table, raw files are converted to JSON holding the text, source and category (PDF with `pypdf`, DOCX with `python-docx`, PPTX with `python-pptx`) | `ingestion/processor.py` |
| 3. Load | Each file becomes a document with `source` and `policy_category` metadata | `ingestion/document_loader.py` |
| 4. Chunk | Text is split into pieces of up to 500 characters with 60 overlapping | `ingestion/splitter.py` |
| 5. Embed | Chunks are sent to the embedding model in batches of 64 | `retrieval/embeddings.py` |
| 6. Store | Rows are written to Supabase, with an ID derived from the chunk so re-runs don't duplicate it | `retrieval/vector_store.py` |

### What is stored

Each table has these columns (`retrieval/pg_schema.py`):

| Column | Contents |
|---|---|
| `id` | Chunk ID |
| `content` | Chunk text |
| `metadata` | JSON with the source file and category |
| `embedding` | Vector for meaning search (HNSW index) |
| `fts` | Keyword index, generated by Postgres from `content` (GIN index) |

Row Level Security is enabled with no policies, so Supabase's public API key
cannot read the rows. The app connects directly to Postgres.

### Re-running

| Command | Effect |
|---|---|
| `python ingest.py` | Builds only the tables that are missing or empty |
| `python ingest.py --force` | Re-parses the files and rebuilds both tables |
| `python ingest.py --hr-only` / `--noisy-only` | Limits the run to one table |
| `python ingest.py --no-upload` | Skips the copy step |
| `python ingest.py --check` | Lists files in `storage/` with no source in `data/`; changes nothing |

Use `--force` after adding or editing a document, or after changing the chunk
size or embedding model.

Renaming or removing a file in `data/` leaves its old copy in `storage/raw/`
and its old JSON in `storage/processed/`. Before rebuilding, run
`python ingest.py --check`, review the list, and delete the files you no longer
want from **both** folders.

**Limitation:** the app's table reads only `.txt` files, so an HR policy in PDF,
DOCX or PPTX is not searchable yet.

## Commands

| Command | What it does |
|---|---|
| `python ingest.py` | Load documents into Supabase (`--force`, `--hr-only`, `--noisy-only`) |
| `python main.py` | Command-line demo |
| `streamlit run app.py` | Chat UI |
| `python demo_reliability.py` | Walkthrough of guardrails, scope filter, cache and memory |
| `python redteam_test.py` | 7 attacks against a plain and a guarded agent; results in `results/` |
| `python evaluate.py` | LangSmith quality scores (needs `langchain-openai`, `openevals`, `GROQ_API_KEY`) |
| `python -m pytest tests` | Offline tests, no keys or network (`pip install -r requirements-dev.txt`) |
| `langgraph dev` | LangGraph Studio |

## Docker

```bash
docker compose up -d --build         # http://localhost:8501
docker compose run --rm ingest       # only if the Supabase tables are missing
```

After editing `.env`, run `docker compose up -d` again. `restart` does not
re-read it.

## Deployment

The target host is Streamlit Community Cloud. Steps, secrets and
troubleshooting are in [DEPLOYMENT.md](DEPLOYMENT.md).

## Project layout

```
hr_assistant/
├── config.py  interfaces.py  logging_config.py  tracing.py   shared
├── pipeline.py  studio_graph.py                              wiring
├── ingestion/   document_loader, processor, splitter, ingest
├── retrieval/   db, pg_schema, vector_store, embeddings, reranker
├── agent/       builder, tools, prompts, llm, thread_memory, semantic_cache
├── security/    guardrails, access
└── evaluation/  runner, dataset
tests/           offline tests
```

Read in this order: `config.py`, `ingestion/`, `retrieval/`, `agent/`,
`security/`, then `pipeline.py`.

**Design:** providers for the LLM, embeddings, reranker and guardrail are kept in
registries, and `interfaces.py` defines the contracts, so tests can pass in fakes.

## Known limits

- Each user has a separate answer cache, used only for the first question of a conversation.
- Chat memory and the cache are lost when the app restarts.
- Free-tier limits of Gemini, Jina and Supabase apply to all users together.
- The guardrail is an LLM classifier and can be wrong. The red-team set is small
  and does not prove the app is secure.

## Future enhancements

These are planned and **not implemented yet**.

- **All file types for HR policies:** make PDF, DOCX and PPTX policies in
  `data/` searchable by the app, not only `.txt`.
- **Tables in PDFs:** extract them with their column headings (for example with
  `pdfplumber`) and keep each table together when chunking.
- **Images, charts and scanned pages:** have a vision model such as Gemini
  transcribe them to text at ingestion, then index that text like any other chunk.
- **Safety check on extracted text:** screen it before storing, because text
  inside an image could carry a prompt injection.
- **Measure the improvement:** add table and image questions to the evaluation set.

## Older documentation

The `docs/` and `commands/` pages describe the original Google Cloud version of
this project. Where they differ, follow this README and `.env.example`.
