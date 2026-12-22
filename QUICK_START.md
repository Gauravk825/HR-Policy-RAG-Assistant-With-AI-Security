# Quick Start

Costs $0 and needs no Google Cloud project, billing account or credit card.

## 1. Get three free keys
- **Gemini** (the LLM): https://aistudio.google.com/apikey
- **Jina** (embeddings + reranker): https://jina.ai
- **Supabase** (the vector database) — see step 2.

## 2. Set up Supabase
1. Sign up at https://supabase.com and click **New project**. Pick a name, a
   region near you, and a **database password** (save it).
2. Wait ~2 minutes for the project to start.
3. Open **Project Settings → Database → Connection string** and choose
   **Session pooler**. Copy the URI and replace `[YOUR-PASSWORD]` with your
   password. (Use the *pooler* string — the "direct connection" is IPv6-only
   on the free tier and often fails at home.)
4. If your password has special characters, URL-encode them (`@` → `%40`).

You do not need to create any tables: `python ingest.py` enables the
`vector` extension and creates the tables itself.

## 3. Install (inside your virtual environment)
```bash
pip install -r requirements.txt
```

## 4. Configure
```bash
cp .env.example .env
```
Edit `.env`:
```
GOOGLE_API_KEY=your-gemini-key
JINA_API_KEY=your-jina-key
SUPABASE_DB_URL=postgresql://postgres.xxxx:PASSWORD@aws-0-xx.pooler.supabase.com:5432/postgres
```
Everything else works with the defaults. No Jina key? Set
`EMBEDDING_PROVIDER=local` and `RERANKER_PROVIDER=local` (also
`pip install fastembed`).

## 5. Ingest the documents (once)
```bash
python ingest.py
```
This copies `data/` into `storage/`, parses it, embeds it with Jina and
stores it in Supabase (tables `chunks_hr_policies` and
`chunks_hr_policies_noisy_demo`). Check them in Supabase → **Table Editor**.

## 6. Run
```bash
streamlit run app.py      # chat UI at http://localhost:8501
python main.py            # or the CLI demo
```
Try: "How many days of annual leave do I get?"

## Using a different LLM
In `.env`:
```
LLM_PROVIDER=openai   # + OPENAI_API_KEY=...   (pip install langchain-openai)
LLM_PROVIDER=groq     # + GROQ_API_KEY=...     (pip install langchain-groq)
LLM_PROVIDER=ollama   # local, no key          (pip install langchain-ollama)
```

## Using Qdrant instead of Supabase
Set `VECTOR_STORE=qdrant` and `pip install langchain-qdrant qdrant-client
fastembed`. Details are in `.env.example`.

## Troubleshooting
- **"Missing required .env values"** — a key is empty or still the
  `your-...-here` placeholder.
- **Connection timeout / "Network is unreachable"** — you used the direct
  connection string. Use the **Session pooler** one.
- **"password authentication failed"** — wrong password, or special
  characters not URL-encoded. You can reset it in Supabase → Database settings.
- **"different vector dimensions"** — you changed the embedding provider or
  model. Run `python ingest.py --force`.
- **Worked last week, now can't connect** — the free project pauses after
  about 7 days without use. Open the Supabase dashboard and click **Restore**.
