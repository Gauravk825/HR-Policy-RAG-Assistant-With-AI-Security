"""05 · processor — parse raw files to plain text, once.

    storage/raw/<zone>/file.pdf|docx|pptx|txt  --parse-->  storage/processed/<zone>/file.json

Called by the ingestion pipeline (09) so PDFs/DOCX/PPTX are parsed a single
time, not on every vector-store rebuild. document_loader.py (04) then reads
the JSON back. .txt needs no parsing and is just read.
"""

import json
import logging
from pathlib import Path

from docx import Document as DocxReader
from pptx import Presentation
from pypdf import PdfReader

from hr_assistant import config
from hr_assistant.ingestion.document_loader import extract_policy_category

logger = logging.getLogger(__name__)

_RAW_TO_PROCESSED = {
    config.RAW_HR_DIR: config.PROCESSED_HR_DIR,
    config.RAW_NOISE_DIR: config.PROCESSED_NOISE_DIR,
}


def _parse_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _parse_docx(path: Path) -> str:
    doc = DocxReader(str(path))
    lines = [p.text for p in doc.paragraphs]
    for table in doc.tables:  # tables hold real content in policy documents
        for row in table.rows:
            lines.append(" | ".join(cell.text.strip() for cell in row.cells))
    return "\n".join(lines)


def _parse_pptx(path: Path) -> str:
    prs = Presentation(str(path))
    lines = []
    for slide in prs.slides:
        if slide.shapes.title is not None:
            lines.append(slide.shapes.title.text)
        for shape in slide.shapes:
            if shape.has_text_frame and shape != slide.shapes.title:
                lines.append(shape.text_frame.text)
            elif getattr(shape, "has_table", False) and shape.has_table:
                for row in shape.table.rows:
                    lines.append(" | ".join(cell.text.strip() for cell in row.cells))
    return "\n".join(lines)


def _parse_txt(path: Path) -> str:
    return path.read_text(encoding="utf-8")


_PARSERS = {".pdf": _parse_pdf, ".docx": _parse_docx, ".pptx": _parse_pptx, ".txt": _parse_txt}


def parse_file(path: Path) -> str:
    """Return a file's plain text, dispatching on extension."""
    parser = _PARSERS.get(path.suffix.lower())
    if parser is None:
        raise ValueError(f"No parser registered for file extension {path.suffix!r} ({path.name})")
    return parser(path)


def process_raw_to_json() -> int:
    """Parse every raw file (any format) and write it as a processed JSON
    record. Returns how many records were written.

    The record holds exactly what load_processed_documents() reads back:
    source, policy_category, text, raw_path.
    """
    count = 0
    for raw_dir, processed_dir in _RAW_TO_PROCESSED.items():
        if not raw_dir.is_dir():
            continue
        processed_dir.mkdir(parents=True, exist_ok=True)
        for path in sorted(raw_dir.iterdir()):
            if not path.is_file() or path.suffix.lower() not in _PARSERS:
                continue
            text = parse_file(path)
            record = {
                "source": path.name,
                "policy_category": extract_policy_category(text),
                "text": text,
                "raw_path": str(path),
            }
            out = processed_dir / f"{path.stem}.json"
            out.write_text(json.dumps(record, indent=2), encoding="utf-8")
            logger.info("  %s  ->  %s", path.name, out.relative_to(config.DATA_DIR))
            count += 1

    return count
