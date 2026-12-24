"""09 · ingestion — the one place documents get loaded into Supabase.
Orchestrates steps 04–08.

    data/ files (in the repo)
        -> storage/raw/hr-policies/   +  storage/raw/other-data/    (copy)
        -> storage/processed/...      (pdf/docx/pptx parsed to JSON, once — 05)
        -> chunk (06) -> embed (07) -> Supabase collections (08)

Idempotent by default: a collection that already has rows in it is
left alone. Pass force=True to rebuild it from scratch. `ingest.py` (16) is
the runnable entry point; the app never ingests — it connects to what this
built.
"""

import logging
import shutil

from hr_assistant import config
from hr_assistant.ingestion.document_loader import load_documents, load_processed_documents
from hr_assistant.ingestion.processor import process_raw_to_json
from hr_assistant.ingestion.splitter import split_into_chunks
from hr_assistant.retrieval.vector_store import build_vector_store, collection_exists

logger = logging.getLogger(__name__)


def copy_corpus_to_storage() -> None:
    """Copy the repo's data/ files into the storage/raw zone. Overwrites —
    cheap, and keeps the working copy in sync with the repo."""
    pairs = [
        (config.SOURCE_DATA_DIR, config.SOURCE_HR_GLOB, config.RAW_HR_DIR),
        (config.SOURCE_DATA_DIR / config.SOURCE_NOISE_SUBDIR, "*", config.RAW_NOISE_DIR),
    ]
    for source_dir, pattern, target_dir in pairs:
        target_dir.mkdir(parents=True, exist_ok=True)
        files = [f for f in source_dir.glob(pattern) if f.is_file()]
        for path in files:
            shutil.copy2(path, target_dir / path.name)
        logger.info("Copied %d file(s) -> %s", len(files), target_dir)


def ingest_hr_policies(force: bool = False) -> None:
    """The clean HR-only collection the app connects to."""
    name = config.COLLECTION_NAME
    if collection_exists(name) and not force:
        logger.info("Collection '%s' already populated — skipping (use --force to rebuild).", name)
        return

    documents = load_documents()
    if not documents:
        raise RuntimeError(
            f"No HR policy .txt files found in {config.RAW_HR_DIR}. "
            f"Check that {config.SOURCE_DATA_DIR} contains the policies."
        )
    chunks = split_into_chunks(documents)
    build_vector_store(chunks, hybrid=True, collection_name=name, recreate=force)
    logger.info("Ingested %d HR document(s) -> %d chunk(s) into '%s'.", len(documents), len(chunks), name)


def ingest_noisy_corpus(force: bool = False) -> None:
    """The mixed HR + noise collection — built alongside the clean one so a
    later stage can test retrieval against real cross-domain noise.

    Raw pdf/docx/pptx are parsed into the processed JSON zone first —
    always on force=True, otherwise only when that zone is still empty."""
    name = config.NOISY_COLLECTION_NAME
    if collection_exists(name) and not force:
        logger.info("Collection '%s' already populated — skipping (use --force to rebuild).", name)
        return

    if force:
        logger.info("Parsing raw files into the processed zone...")
        process_raw_to_json()

    documents = load_processed_documents()
    if not documents:
        logger.info("Processed zone is empty — parsing raw files...")
        process_raw_to_json()
        documents = load_processed_documents()

    if not documents:
        raise RuntimeError(f"Still no processed documents after parsing — check {config.RAW_HR_DIR} and {config.RAW_NOISE_DIR}.")

    chunks = split_into_chunks(documents)
    build_vector_store(chunks, hybrid=True, collection_name=name, recreate=force)
    logger.info(
        "Ingested %d document(s) (HR + noise) -> %d chunk(s) into '%s'.",
        len(documents), len(chunks), name,
    )


def run_ingestion(force: bool = False,
    hr: bool = True,
    noisy: bool = True,
    upload: bool = True) -> None:
    config.check_api_keys()
    if upload:
        copy_corpus_to_storage()
    if hr:
        ingest_hr_policies(force=force)
    if noisy:
        ingest_noisy_corpus(force=force)
