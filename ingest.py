"""16 · ingest.py — entry point: run the data ingestion pipeline (09).

    data/ files  ->  storage/raw/  ->  storage/processed/  ->  Supabase

Idempotent: a collection that already has data is left alone.

  python ingest.py                 # ingest whatever is missing
  python ingest.py --force         # rebuild both collections from scratch
  python ingest.py --hr-only       # only the clean HR collection
  python ingest.py --noisy-only    # only the mixed HR + noise collection
  python ingest.py --no-upload     # skip re-copying data/ into storage/raw/
  python ingest.py --check         # only list files in storage/ with no source in data/

Run this once after filling in .env. main.py / app.py / evaluate.py assume
it has already been run.
"""

import argparse

from hr_assistant.ingestion.ingest import run_ingestion
from hr_assistant.ingestion.preview import find_unmatched_files
from hr_assistant.logging_config import configure_logging


def main():
    configure_logging()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true", help="rebuild collections even if they already exist")
    parser.add_argument("--hr-only", action="store_true", help="only ingest the clean HR collection")
    parser.add_argument("--noisy-only", action="store_true", help="only ingest the mixed HR + noise collection")
    parser.add_argument("--no-upload", action="store_true", help="skip re-copying data/ into storage/raw/")
    parser.add_argument("--check", action="store_true", help="list unmatched files in storage/ and exit; changes nothing")
    args = parser.parse_args()

    if args.check:
        unmatched = find_unmatched_files()
        print(f"{len(unmatched)} file(s) in storage/ with no source in data/:" if unmatched
              else "No unmatched files in storage/.")
        for path in unmatched:
            print(f"  {path}")
        return

    hr = not args.noisy_only
    noisy = not args.hr_only

    run_ingestion(force=args.force, hr=hr, noisy=noisy, upload=not args.no_upload)
    print("\nIngestion complete.")


if __name__ == "__main__":
    main()
