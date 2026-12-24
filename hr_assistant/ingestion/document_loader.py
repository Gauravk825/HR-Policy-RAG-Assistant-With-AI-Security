"""04 · document_loader — read documents from local storage.

Two readers, nothing else:
  load_documents()            — the raw .txt HR policies (storage/raw zone)
  load_processed_documents()  — the parsed JSON records (storage/processed
                        zone), written by processor.py (05)

Binary formats (.pdf/.docx/.pptx) are parsed in processor.py, not here —
this file only loads text that is already text.
"""

import json
from pathlib import Path

from langchain_core.documents import Document

# A langchain Document holds two things:
# 1) page_content: the text of the document
# 2) metadata: a dict about it, such as the source file

from hr_assistant import config


def extract_policy_category(text: str) -> str:
    """Every policy file starts with a 'Policy Category: X' line (HR docs)
    or a 'Category: X' line (noise docs) — pull whichever is present out.
    Shared with processor.py (05)."""
    for line in text.splitlines()[:5]:
        stripped = line.strip().lower()
        if stripped.startswith("policy category:"):
            return line.split(":", 1)[1].strip()
        if stripped.startswith("category:"):
            return line.split(":", 1)[1].strip()
    return "Unknown"


def load_documents(directory: Path = config.RAW_HR_DIR) -> list[Document]:
    """Read every .txt file in `directory`, returning one LangChain Document
    per file with source + category metadata."""
    documents = []
    for path in sorted(Path(directory).glob("*.txt")):
        text = path.read_text(encoding="utf-8")
        documents.append(Document(
            page_content=text,
            metadata={
                "source": path.name,
                "policy_category": extract_policy_category(text),
                "path": str(path),
            },
        ))
    return documents


def load_processed_documents(
    directories: tuple[Path, ...] = (config.PROCESSED_HR_DIR, config.PROCESSED_NOISE_DIR),
) -> list[Document]:
    """Read the processed zone (JSON records written by processor.py) and
    return LangChain Documents. No parsing here — just reading already-parsed
    text out of JSON. This is what the ingestion pipeline (09) calls."""
    documents = []
    for directory in directories:
        for path in sorted(Path(directory).glob("*.json")):
            record = json.loads(path.read_text(encoding="utf-8"))
            documents.append(Document(
                page_content=record["text"],
                metadata={
                    "source": record["source"],
                    "policy_category": record["policy_category"],
                    "path": record["raw_path"],
                },
            ))
    return documents
