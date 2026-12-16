"""Index everything in data/docs. Run from backend/:  python scripts/ingest.py
Only new or changed files are embedded; saved answers that cite a changed or deleted
file are removed from the answer cache."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import config  # noqa: E402
from app.cache import get_cache  # noqa: E402
from app.ingest import ingest  # noqa: E402


def main() -> int:
    print(f"Ingesting {config.DOCS_DIR}")
    start = time.perf_counter()
    invalidated = {"n": 0}

    def on_files_changed(files):
        invalidated["n"] = get_cache().invalidate_files(files)

    report = ingest(on_files_changed=on_files_changed)
    print("\nSummary")
    print(f"  processed: {len(report.processed)}")
    print(f"  skipped (unchanged): {len(report.skipped)}")
    print(f"  removed (deleted files): {len(report.removed)}")
    print(f"  failed: {len(report.failed)}")
    for name, reason in report.failed:
        print(f"    - {name}: {reason}")
    print(f"  total chunks in store: {report.total_chunks}")
    print(f"  saved answers removed (their documents changed): {invalidated['n']}")
    print(f"  time: {time.perf_counter() - start:.1f}s")
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
