"""Delete every saved answer. Run from backend/:  python scripts/clear_cache.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.cache import get_cache  # noqa: E402

if __name__ == "__main__":
    print(f"Removed {get_cache().clear()} saved answer(s).")
