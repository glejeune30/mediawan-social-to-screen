"""Genres on screen: how many films and series based on a book, a manga or a webtoon came out each
year, by genre of the original story (Wikidata: screen works with "based on", P144, and the genre,
P136, of the work they adapt). Tells whether a genre is already crowded on screen or still rare.

One query per year (Wikidata limits a query to 60 seconds). Past years are kept in
data/raw/genres_screen_raw.csv; the current and previous years are asked again at each run.

Run:  python scripts/run_genres.py        (run_watchlist.py runs it after each collection)
Output: data/processed/genres_screen.json
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from radar.config import RAW, PROCESSED, USER_AGENT  # noqa: E402

FIRST_YEAR = 2018
CACHE = RAW / "genres_screen_raw.csv"
OUT = PROCESSED / "genres_screen.json"
# film, TV series, anime TV series, web series, animated series, animated film, TV film
SCREEN_TYPES = "wd:Q11424 wd:Q5398426 wd:Q63952888 wd:Q526877 wd:Q581714 wd:Q202866 wd:Q506240"
# Wikidata genre labels -> the radar's genres (a label can count for several)
RULES = [
    ("Romantasy", ("romantic fantasy", "romantasy", "fantasy romance")),
    ("Romance", ("romance", "romantic")),
    ("Fantasy", ("fantasy",)),
    ("Thriller & mystery", ("thriller", "mystery", "crime", "detective", "suspense", "noir")),
    ("Horror", ("horror",)),
    ("Science fiction", ("science fiction", "cyberpunk", "dystopia", "space opera")),
    ("Young adult", ("young adult", "coming-of-age", "teen")),
    ("Action", ("action", "martial arts", "wuxia", "murim")),
    ("Adventure", ("adventure", "isekai")),
    ("Comedy", ("comedy", "humor", "humour", "satire", "parody")),
    ("Drama", ("drama",)),
    ("Supernatural", ("supernatural", "paranormal", "ghost", "vampire")),
    ("Slice of Life", ("slice of life",)),
    ("Historical", ("historical",)),
]


def query_year(y: int) -> pd.DataFrame:
    q = f"""SELECT ?genre (COUNT(DISTINCT ?screen) AS ?n) WHERE {{
      VALUES ?stype {{ {SCREEN_TYPES} }}
      ?screen wdt:P31 ?stype ; wdt:P577 ?date .
      FILTER(?date >= "{y}-01-01T00:00:00Z"^^xsd:dateTime && ?date < "{y + 1}-01-01T00:00:00Z"^^xsd:dateTime)
      ?screen wdt:P144 ?src . ?src wdt:P136 ?genre .
    }} GROUP BY ?genre"""
    for attempt in range(3):
        r = requests.get("https://query.wikidata.org/sparql", params={"query": q, "format": "json"},
                         headers={"User-Agent": USER_AGENT}, timeout=120)
        if r.ok:
            rows = [{"year": y, "genre": b["genre"]["value"].split("/")[-1], "n": int(b["n"]["value"])}
                    for b in r.json()["results"]["bindings"]]
            return pd.DataFrame(rows, columns=["year", "genre", "n"])
        time.sleep(20 * (attempt + 1))
    raise RuntimeError(f"Wikidata did not answer for {y} ({r.status_code})")


def labels(qids: list[str]) -> dict[str, str]:
    """English names of the genres (25 per call; a call that keeps failing is skipped)."""
    out = {}
    for i in range(0, len(qids), 25):
        for attempt in range(4):
            r = requests.get("https://www.wikidata.org/w/api.php", params={
                "action": "wbgetentities", "ids": "|".join(qids[i:i + 25]), "props": "labels",
                "languages": "en", "format": "json"}, headers={"User-Agent": USER_AGENT}, timeout=60)
            try:
                for q, e in r.json().get("entities", {}).items():
                    out[q] = e.get("labels", {}).get("en", {}).get("value", "")
                break
            except ValueError:
                time.sleep(15 * (attempt + 1))
        time.sleep(1.5)
    return out


def main() -> None:
    today = pd.Timestamp.today()
    cache = pd.read_csv(CACHE) if CACHE.exists() else pd.DataFrame(columns=["year", "genre", "n", "label"])
    for y in range(FIRST_YEAR, today.year + 1):
        if y >= today.year - 1 or y not in set(cache["year"]):
            print(f"   genres on screen: {y}", flush=True)
            got = query_year(y)
            cache = pd.concat([cache[cache["year"] != y], got], ignore_index=True)
            cache.to_csv(CACHE, index=False)   # saved year by year: a later failure loses nothing
            time.sleep(3)
    missing = sorted(set(cache.loc[cache["label"].isna() | (cache["label"] == ""), "genre"]))
    if missing:
        lab = labels(missing)
        cache["label"] = cache.apply(lambda r: r["label"] if isinstance(r["label"], str) and r["label"]
                                     else lab.get(r["genre"], ""), axis=1)
    cache.to_csv(CACHE, index=False)

    # the radar's genres, year by year
    rows = []
    for r in cache.itertuples():
        lab = str(r.label).lower()
        for ours, words in RULES:
            if any(w in lab for w in words):
                rows.append({"year": int(r.year), "genre": ours, "n": int(r.n)})
    g = pd.DataFrame(rows).groupby(["genre", "year"])["n"].sum().unstack(fill_value=0)
    last = today.year - 1                       # last complete year
    recent = g[[y for y in g.columns if last - 2 <= y <= last]].sum(axis=1)
    before = g[[y for y in g.columns if last - 5 <= y <= last - 3]].sum(axis=1)
    order = recent.sort_values(ascending=False)
    third = max(1, len(order) // 3)
    level = {k: ("crowded" if i < third else "common" if i < 2 * third else "rare")
             for i, k in enumerate(order.index)}
    out = {"updated": today.date().isoformat(), "recent_years": [last - 2, last], "before_years": [last - 5, last - 3],
           "genres": {k: {"recent": int(recent[k]), "before": int(before[k]),
                          "trend": round(float(recent[k] / before[k]), 2) if before[k] else None,
                          "level": level[k], "by_year": {str(y): int(g.loc[k, y]) for y in g.columns}}
                      for k in order.index}}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("   " + ", ".join(f"{k} {v['recent']} ({v['level']})" for k, v in out["genres"].items()), flush=True)


if __name__ == "__main__":
    main()
