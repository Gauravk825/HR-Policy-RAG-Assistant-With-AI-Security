"""HR Policy Assistant package.

  config.py, interfaces.py, logging_config.py, tracing.py   shared by everything
  ingestion/   data files -> parsed text -> chunks
  retrieval/   embeddings, Supabase vector store, re-ranking
  agent/       LLM, search tool, prompts, memory, answer cache
  security/    input/output safety guardrails
  evaluation/  answer-quality scoring
  pipeline.py  wires them together; the entry-point scripts are at the repo root
"""
