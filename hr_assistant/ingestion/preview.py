"""Read-only preview of files in storage/ that no longer match data/.

Ingestion only adds and overwrites, so a renamed or removed document can leave
a copy behind in storage/raw/ or storage/processed/ and be indexed again.
This module only lists those files. It never changes or deletes anything.

Used by `python ingest.py --check`.
"""

import json
from pathlib import Path

from hr_assistant import config


def _file_names(directory: Path, pattern: str) -> set[str]:
    return {path.name for path in directory.glob(pattern) if path.is_file()}


def find_unmatched_files() -> list[Path]:
    """Return raw copies and processed JSON records with no source in data/."""
    zones = [
        (
            _file_names(config.SOURCE_DATA_DIR, config.SOURCE_HR_GLOB),
            config.RAW_HR_DIR,
            config.PROCESSED_HR_DIR,
        ),
        (
            _file_names(config.SOURCE_DATA_DIR / config.SOURCE_NOISE_SUBDIR, "*"),
            config.RAW_NOISE_DIR,
            config.PROCESSED_NOISE_DIR,
        ),
    ]
    unmatched = []
    for source_names, raw_dir, processed_dir in zones:
        unmatched += [raw_dir / name for name in sorted(_file_names(raw_dir, "*") - source_names)]
        for path in sorted(processed_dir.glob("*.json")):
            try:
                source = json.loads(path.read_text(encoding="utf-8"))["source"]
            except (ValueError, KeyError, TypeError):
                source = None  # unreadable record: list it for review
            if source not in source_names:
                unmatched.append(path)
    return unmatched
