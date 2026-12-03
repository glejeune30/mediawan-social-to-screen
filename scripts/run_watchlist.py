"""Builds this week's watchlist from live public data (no API key needed). About 5 minutes.

Run:  python scripts/run_watchlist.py              collect + score
      python scripts/run_watchlist.py --offline    re-score the last collection (no internet)
      python scripts/run_watchlist.py --wikipedia  redo only Wikipedia on the last collection, then
                                                   enrich and re-score (after a refusal or a network cut)

Sources: AniList (fans of webtoons, manga, manhua, light and web novels, anime), Open Library (book
readers), Wikidata and Wikipedia (foreign series and films rising at home, for their remake rights:
src/radar/sources/screen.py), Wikipedia (mainstream gauge).
Raw collection (data/raw):
  watchlist_raw.csv               one line per story with its raw signals
  watchlist_history.csv           small time series (AniList fans, Wikipedia views)
  watchlist_raw_meta.json         collection date
Outputs (data/processed):
  watchlist.csv                   one line per story: signals, score, status, reasons
  watchlist_series.csv            time series for the story pages of the app
  watchlist_meta.json             snapshot date and counts
History (data/history):
  watchlist_<date>.csv            the signals and statuses of each collection, kept
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from radar.config import PROCESSED, RAW  # noqa: E402
from radar.sources import anilist, openlibrary, screen  # noqa: E402
from radar.watchlist import (resolve_wikipedia, wikipedia_views, wikipedia_metrics,  # noqa: E402
                             score, clean_books, revalidate, wiki_checked, WIKIDATA_PAGES)
from radar.enrich import merge_enrichment  # noqa: E402

KEEP = ["story_id", "format", "title", "author", "year", "genres", "status", "score",
        "accel", "unaware", "spreading", "fan_signal", "mainstream", "adaptation", "why",
        "cover_url", "source_url", "wiki_article", "wiki_description", "wiki_views_month",
        "wiki_momentum",
        "wiki_page_age_months", "fans_now", "growth_90d", "trending", "readers",
        "want_to_read", "last_24h", "previous_days_avg", "trending_z", "publication_status"]
# one small file per collection in data/history/
HISTORY = Path(__file__).resolve().parents[1] / "data" / "history"
ARCHIVE = ["story_id", "format", "title", "status", "score", "accel", "unaware", "spreading",
           "fans_now", "growth_90d", "trending", "readers", "want_to_read", "last_24h",
           "previous_days_avg", "wiki_article", "wiki_views_month", "wiki_momentum",
           "wiki_page_age_months"]


def anime_first_seasons(n: int) -> pd.DataFrame:
    """The n trending anime that are not a later season of another one."""
    a = anilist.trending_webtoons(2 * n, country=None, formats=("TV", "ONA", "MOVIE"), media_type="ANIME")
    return a[~a["sequel"].astype(bool)].head(n).assign(format="Anime")


def collect(n_webtoons: int = 100, n_manga: int = 60, n_manhua: int = 40, n_novels: int = 40,
            n_anime: int = 40, books_per_genre: int = 60):
    today = pd.Timestamp.today().normalize()
    last_month = (today.to_period("M") - 1).start_time   # last complete month

    print("1/5 AniList: trending webtoons (Korea), manga (Japan), manhua (China), web novels, anime", flush=True)
    web = pd.concat([
        anilist.trending_webtoons(n_webtoons, country="KR").assign(format="Webtoon"),
        anilist.trending_webtoons(n_manga, country="JP").assign(format="Manga"),
        anilist.trending_webtoons(n_manhua, country="CN").assign(format="Manhua"),
        # light novels (in practice Japanese: AniList lists almost no Korean or Chinese web novels),
        # where many manga and anime come from
        anilist.trending_webtoons(n_novels, country=None, formats=("NOVEL",)).assign(format="Novel"),
        # anime (series, web series and films), watched for their live-action remake rights; one entry
        # per series (later seasons left out)
        anime_first_seasons(n_anime),
    ], ignore_index=True).drop_duplicates("source_id")
    # fans 30 days to 2 years ago: growth now, growth 1, 2 and 3 months ago (does the acceleration
    # last?), and the trajectory used to find "twins"
    hist = anilist.popularity_history(web["source_id"].tolist(),
                                      days_ago=(30, 60, 90, 120, 150, 180, 270, 365, 545, 730))
    fans = {d: web["source_id"].map(hist[hist.days_ago == d].set_index("source_id")["fans"])
            for d in (30, 60, 90, 120, 150, 180)}
    web["growth_90d"] = web["fans_now"] / fans[90] - 1
    for m in (1, 2, 3):   # the same 3-month growth, measured m months ago
        web[f"fans_m{m}"] = fans[30 * m]
        web[f"growth_m{m}"] = fans[30 * m] / fans[30 * m + 90] - 1
    web["accel_signal"] = web["growth_90d"]       # acceleration: fan growth over 90 days
    web["activity_now"] = web["trending"]         # volume: AniList activity right now
    web["story_id"] = "al-" + web["source_id"].astype(str)

    print("2/5 Open Library: trending recent fiction", flush=True)
    books = openlibrary.trending_books(per_genre=books_per_genre)
    books["accel_signal"] = books["trending_z"]   # acceleration: last 24 h vs previous week
    books["activity_now"] = books["last_24h"]     # volume: reader logs in the last 24 h
    books["format"] = "Book"
    books["story_id"] = "ol-" + books["source_id"].str.replace("/works/", "", regex=False)

    print("3/5 Wikidata and Wikipedia: foreign series and films rising at home", flush=True)
    try:
        tv, tv_curves = screen.trending_screen(today)
    except Exception as e:  # noqa: BLE001  (the rest of the collection does not depend on it)
        print(f"   series and films unavailable this time ({e})", flush=True)
        tv, tv_curves = pd.DataFrame(), pd.DataFrame(columns=["story_id", "x", "value"])

    # AniList pages can overlap when the ranking moves during collection: one line per story
    stories = pd.concat([web, books, tv], ignore_index=True).drop_duplicates("story_id")
    print("   " + ", ".join(f"{n} {f}" for f, n in stories["format"].value_counts().items()), flush=True)

    print("4/5 Wikipedia: matching pages and reading monthly views", flush=True)
    # each story searched at most once a week; series and films have their English page from Wikidata
    known = stories["format"].isin(WIKIDATA_PAGES)
    stories = pd.concat([resolve_wikipedia(stories[~known], use_cache=True), stories[known]], ignore_index=True)
    arts = sorted(stories["wiki_article"].dropna().unique())
    print(f"   {len(arts)} stories have an English Wikipedia page", flush=True)
    start = (last_month - pd.DateOffset(months=23)).strftime("%Y-%m-%d")
    end = (last_month + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d")
    views = wikipedia_views(arts, start=start, end=end)
    stories = stories.merge(wikipedia_metrics(views, last_month), on="wiki_article", how="left")

    # time series keyed by story
    h = hist.merge(web[["source_id", "story_id"]], on="source_id")
    rows = [{"story_id": r.story_id, "kind": "fans", "x": r.date.date().isoformat(),
             "value": r.fans} for r in h.itertuples()]
    rows += [{"story_id": r.story_id, "kind": "fans", "x": today.date().isoformat(),
              "value": r.fans_now} for r in web.itertuples()]
    # series and films: their views at home, added up month after month (the interface's "fans")
    rows += [{"story_id": r.story_id, "kind": "fans", "x": r.x, "value": r.value} for r in tv_curves.itertuples()]
    v = views.merge(stories[["story_id", "wiki_article"]].dropna(), on="wiki_article")
    rows += [{"story_id": r.story_id, "kind": "wikipedia_views",
              "x": pd.Timestamp(r.date).date().isoformat(), "value": r.value}
             for r in v.itertuples()]
    history = pd.DataFrame(rows)

    # synopses are the publishers' or fans' text: kept on this computer, not in the repository
    if "synopsis" in stories:
        stories[["story_id", "synopsis"]].dropna().to_csv(RAW / "synopses.csv", index=False)
    stories.drop(columns=["subjects", "synopsis"], errors="ignore").to_csv(
        RAW / "watchlist_raw.csv", index=False)
    history.to_csv(RAW / "watchlist_history.csv", index=False)
    (RAW / "watchlist_raw_meta.json").write_text(json.dumps({
        "snapshot": today.date().isoformat(),
        "wikipedia_last_month": last_month.strftime("%B %Y")}, indent=2), encoding="utf-8")


def refresh_wikipedia() -> None:
    """Wikipedia only, on the last collection: searches the stories not checked in the last week
    and reads every page's monthly views again. For a collection hit by Wikipedia's refusals or a
    network cut; the AniList and Open Library signals are kept."""
    stories = pd.read_csv(RAW / "watchlist_raw.csv").drop_duplicates("story_id")
    meta = json.loads((RAW / "watchlist_raw_meta.json").read_text(encoding="utf-8"))
    last_month = (pd.Timestamp(meta["snapshot"]).to_period("M") - 1).start_time
    print("Wikipedia: matching pages and reading monthly views (last collection)", flush=True)
    known = stories["format"].isin(WIKIDATA_PAGES)        # series and films: page from Wikidata, kept
    pages = stories.loc[known, ["story_id", "wiki_article"]]
    stories = stories.drop(columns=[c for c in ("wiki_article", "wiki_description", "wiki_adapted",
                                                "wiki_views_month", "wiki_momentum", "wiki_page_age_months")
                                    if c in stories])
    stories = pd.concat([resolve_wikipedia(stories[~known], use_cache=True),
                         stories[known].merge(pages, on="story_id", how="left").assign(wiki_adapted=False)],
                        ignore_index=True)
    arts = sorted(stories["wiki_article"].dropna().unique())
    views = wikipedia_views(arts, start=(last_month - pd.DateOffset(months=23)).strftime("%Y-%m-%d"),
                            end=(last_month + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d"))
    stories = stories.merge(wikipedia_metrics(views, last_month), on="wiki_article", how="left")
    print(f"   {len(arts)} stories have an English Wikipedia page, "
          f"{stories['wiki_views_month'].notna().sum()} with their views", flush=True)
    stories.to_csv(RAW / "watchlist_raw.csv", index=False)
    hist = pd.read_csv(RAW / "watchlist_history.csv")
    v = views.merge(stories[["story_id", "wiki_article"]].dropna(), on="wiki_article")
    rows = [{"story_id": r.story_id, "kind": "wikipedia_views", "x": pd.Timestamp(r.date).date().isoformat(),
             "value": r.value} for r in v.itertuples()]
    pd.concat([hist[hist["kind"] != "wikipedia_views"], pd.DataFrame(rows)], ignore_index=True).to_csv(
        RAW / "watchlist_history.csv", index=False)


def build() -> pd.DataFrame:
    stories = pd.read_csv(RAW / "watchlist_raw.csv").drop_duplicates("story_id")
    history = pd.read_csv(RAW / "watchlist_history.csv").drop_duplicates()
    raw_meta = json.loads((RAW / "watchlist_raw_meta.json").read_text(encoding="utf-8"))
    stories["adaptation"] = stories["adaptation"].where(stories["adaptation"].notna(), None)
    stories["wiki_adapted"] = stories["wiki_adapted"].fillna(False).astype(bool)

    print("5/5 Scoring", flush=True)
    stories = merge_enrichment(clean_books(revalidate(stories)))
    stories["wiki_checked"] = wiki_checked(stories)        # Wikipedia answered for it, page or not
    # drop Wikipedia curves of pages that no longer match, and of removed stories
    matched = set(stories.loc[stories["wiki_article"].notna(), "story_id"])
    history = history[(history["kind"] != "wikipedia_views") | history["story_id"].isin(matched)]
    history = history[history["story_id"].isin(set(stories["story_id"]))]
    wl = score(stories)
    wl = wl[[c for c in KEEP if c in wl.columns]]
    wl.to_csv(PROCESSED / "watchlist.csv", index=False)
    # keep every collection: in a few weeks we can check that an alert holds week after week,
    # and test the live signals (Open Library has no history of its own)
    HISTORY.mkdir(parents=True, exist_ok=True)
    wl[[c for c in ARCHIVE if c in wl.columns]].assign(snapshot=raw_meta["snapshot"]).to_csv(
        HISTORY / f"watchlist_{raw_meta['snapshot']}.csv", index=False)

    books = stories[stories["format"] == "Book"]
    extra = []
    for r in books.itertuples():
        extra.append({"story_id": r.story_id, "kind": "reader_activity",
                      "x": "Average day, previous week", "value": r.previous_days_avg})
        extra.append({"story_id": r.story_id, "kind": "reader_activity",
                      "x": "Last 24 hours", "value": r.last_24h})
    pd.concat([history, pd.DataFrame(extra)], ignore_index=True).to_csv(
        PROCESSED / "watchlist_series.csv", index=False)

    meta = {
        **raw_meta,
        "stories": int(len(wl)),
        "books": int((wl["format"] == "Book").sum()),
        "webtoons": int((wl["format"] == "Webtoon").sum()),
        "manga": int((wl["format"] == "Manga").sum()),
        "manhua": int((wl["format"] == "Manhua").sum()),
        "light_novels": int((wl["format"] == "Novel").sum()),
        "anime": int((wl["format"] == "Anime").sum()),
        "series": int((wl["format"] == "Series").sum()),
        "films": int((wl["format"] == "Film").sum()),
        "with_wikipedia_page": int(wl["wiki_article"].notna().sum()),
        "status_counts": wl["status"].value_counts().to_dict(),
        "sources": ["AniList (fans of webtoons, manga, manhua, light novels, anime)", "Open Library (book readers)",
                    "Wikidata and Wikipedia (foreign series and films: audience at home)",
                    "Wikipedia (mainstream gauge)"],
    }
    (PROCESSED / "watchlist_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta, indent=2))
    return wl


if __name__ == "__main__":
    import runpy
    repair = "--wikipedia" in sys.argv     # redo only Wikipedia on the last collection, then rebuild
    if repair:
        refresh_wikipedia()
    elif "--offline" not in sys.argv:
        collect()
    if repair or "--offline" not in sys.argv:
        # rights, series, translations, trade press (Wikidata, MangaUpdates, Open Library, RSS)
        runpy.run_path(str(Path(__file__).with_name("run_enrich.py")), run_name="__main__")
    build()
    # the past adaptations each story resembles (scripts/build_twins.py), then the genre trends
    print("Twins and genre trends", flush=True)
    runpy.run_path(str(Path(__file__).with_name("build_twins.py")), run_name="__main__")
    if "--offline" not in sys.argv and not repair:
        runpy.run_path(str(Path(__file__).with_name("run_genres.py")), run_name="__main__")
    # the web interface (server.py) reads web/data/radar.json: rebuild it from the new files
    runpy.run_path(str(Path(__file__).with_name("export_web_data.py")), run_name="__main__")
