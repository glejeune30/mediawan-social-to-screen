"""Enriches the last collection with what the buzz does not tell: rights, series, translations,
trade press (src/radar/enrich.py). About 5 minutes. run_watchlist.py calls it after each collection.

Run:  python scripts/run_enrich.py
Output: data/raw/enrich.csv, data/raw/press_headlines.csv (archive, grows at each run)
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from radar.config import RAW  # noqa: E402
from radar.enrich import enrich  # noqa: E402
from radar.watchlist import revalidate  # noqa: E402


def main() -> None:
    raw = pd.read_csv(RAW / "watchlist_raw.csv").drop_duplicates("story_id")
    print("Enrichment: Wikidata, MangaUpdates, Open Library editions, trade press", flush=True)
    enrich(revalidate(raw))


if __name__ == "__main__":
    main()
