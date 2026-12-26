"""Tests for the read-only storage preview (`python ingest.py --check`)."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hr_assistant import config
from hr_assistant.ingestion.preview import find_unmatched_files


class PreviewTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        folders = {
            "SOURCE_DATA_DIR": root / "data",
            "RAW_HR_DIR": root / "raw" / "hr",
            "RAW_NOISE_DIR": root / "raw" / "other",
            "PROCESSED_HR_DIR": root / "processed" / "hr",
            "PROCESSED_NOISE_DIR": root / "processed" / "other",
        }
        for folder in folders.values():
            folder.mkdir(parents=True)
        (folders["SOURCE_DATA_DIR"] / config.SOURCE_NOISE_SUBDIR).mkdir()
        patcher = patch.multiple(config, **folders)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _record(self, path: Path, source: str) -> None:
        path.write_text(json.dumps({"source": source}), encoding="utf-8")

    def test_matching_files_are_not_listed(self):
        (config.SOURCE_DATA_DIR / "leave.txt").write_text("x")
        (config.RAW_HR_DIR / "leave.txt").write_text("x")
        self._record(config.PROCESSED_HR_DIR / "leave.json", "leave.txt")
        self.assertEqual(find_unmatched_files(), [])

    def test_lists_old_json_even_after_raw_copy_is_removed(self):
        old = config.PROCESSED_NOISE_DIR / "old.json"
        self._record(old, "old.pdf")
        self.assertEqual(find_unmatched_files(), [old])

    def test_lists_old_raw_and_json_without_deleting_them(self):
        raw = config.RAW_HR_DIR / "old.txt"
        record = config.PROCESSED_HR_DIR / "old.json"
        raw.write_text("x")
        self._record(record, "old.txt")
        self.assertEqual(find_unmatched_files(), [raw, record])
        self.assertTrue(raw.exists() and record.exists())


if __name__ == "__main__":
    unittest.main()
