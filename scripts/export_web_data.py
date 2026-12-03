"""Exports everything the web interface needs into web/data/radar.json.

Run:  python scripts/export_web_data.py      (run_watchlist.py calls it after each refresh too)

The interface recomputes scores and statuses itself (so its settings can change them live). It
receives the raw signals of every story, plus the Python result as a reference ("py").
"""
from __future__ import annotations

import html
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.config import RAW, PROCESSED, SEEDS  # noqa: E402
from radar.watchlist import clean_books, revalidate, score, wiki_checked, SCREEN_FORMATS  # noqa: E402
from radar.enrich import merge_enrichment  # noqa: E402

OUT = ROOT / "web" / "data" / "radar.json"


def clean(v):
    """JSON-safe value: NaN -> None, infinity -> 999 (a page that did not exist 6 months ago)."""
    if v is None:
        return None
    if isinstance(v, float):
        if math.isnan(v):
            return None
        if math.isinf(v):
            return 999.0
        # 9 decimals: rounding harder can turn close signals into ties and shift percentile ranks
        return round(v, 9)
    if hasattr(v, "item"):          # numpy scalars
        return clean(v.item())
    return v


def enrichment(r) -> dict:
    """Rights, series and reach of one story, with readable names for the interface."""
    g = lambda c: clean(getattr(r, c, None))  # noqa: E731
    items = getattr(r, "press_items", None)
    series = g("wd_series")
    return {
        "wdAdaptations": g("wd_adaptations"), "wdLiveAdaptations": g("wd_live_adaptations"),
        "wdSeries": None if isinstance(series, str) and re.fullmatch(r"Q\d+", series) else series,
        "wdSeriesParts": g("wd_series_parts"), "wdItem": g("wd_item"),
        "wdPublishers": g("wd_publishers"), "olPublishers": g("ol_publishers"),
        "muOriginalPublishers": g("mu_original_publishers"),
        "muUrl": g("mu_url"), "muLicensedEn": g("mu_licensed_en"), "muEnPublishers": g("mu_en_publishers"),
        "muForeignPublishers": g("mu_foreign_publishers"), "muCompleted": g("mu_completed"),
        "muChapters": g("mu_chapters"), "muAnime": g("mu_anime"),
        "olLanguages": g("ol_languages"), "olEditions": g("ol_editions"),
        "press": json.loads(items) if isinstance(items, str) else [],
    }


def load_history() -> dict[str, list]:
    """Status and score of each story at every archived collection (data/history)."""
    files = sorted((ROOT / "data" / "history").glob("watchlist_*.csv"))
    if not files:
        return {}
    h = pd.concat([pd.read_csv(f, usecols=["story_id", "status", "score", "snapshot"]) for f in files])
    out: dict[str, list] = {}
    for r in h.sort_values("snapshot").itertuples():
        out.setdefault(r.story_id, []).append([r.snapshot, r.status, clean(r.score)])
    return out


def bench() -> dict | None:
    """The test bench (scripts/run_bench.py): every rule replayed on adapted and control titles."""
    res_path, sum_path = PROCESSED / "bench_results.csv", PROCESSED / "bench_summary.json"
    if not (res_path.exists() and sum_path.exists()):
        return None
    res = pd.read_csv(res_path)
    seeds = pd.read_csv(SEEDS / "bench_adapted.csv")[["title", "source_url", "announcement_event"]]
    res = res.merge(seeds, on="title", how="left")
    cols = ["title", "format", "role", "rule", "first_published", "deal", "alert_month",
            "lead_months", "months_after_publication", "verdict", "announcement_event", "source_url"]
    return {"summary": json.loads(sum_path.read_text(encoding="utf-8")),
            "results": [{k: clean(v) for k, v in row.items()} for row in res[cols].to_dict("records")]}


def bench_large(name: str = "bench_large_summary.json") -> dict | None:
    """The large test bench (scripts/run_bench_large.py): its summary, per rule and per format; with
    name="bench_large_live_action_summary.json", its complement with films and series in live action."""
    path = PROCESSED / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def main() -> None:
    raw = pd.read_csv(RAW / "watchlist_raw.csv").drop_duplicates("story_id")
    raw["adaptation"] = raw["adaptation"].where(raw["adaptation"].notna(), None)
    raw["wiki_adapted"] = raw["wiki_adapted"].fillna(False).astype(bool)
    stories = merge_enrichment(clean_books(revalidate(raw)))
    stories["wiki_checked"] = wiki_checked(stories)        # Wikipedia answered for it, page or not
    ref = score(stories).set_index("story_id")

    series = pd.read_csv(PROCESSED / "watchlist_series.csv")
    history = load_history()
    tw = PROCESSED / "twins.json"
    twins = json.loads(tw.read_text(encoding="utf-8")) if tw.exists() else {}
    out_stories = []
    for r in stories.itertuples():
        p = ref.loc[r.story_id]
        wiki = r.wiki_article if isinstance(r.wiki_article, str) else None
        out_stories.append({
            "id": r.story_id,
            "title": r.title,
            "author": r.author if isinstance(r.author, str) else "",
            "format": r.format,
            "country": clean(getattr(r, "country", None)),
            "year": None if pd.isna(r.year) else int(r.year),
            "genres": [g.strip() for g in str(r.genres).split(",") if g.strip() and str(r.genres) != "nan"],
            "cover": r.cover_url if isinstance(r.cover_url, str) else None,
            "src": r.source_url,
            "wikiArticle": wiki,
            "wikiUrl": f"https://en.wikipedia.org/wiki/{wiki.replace(' ', '_')}" if wiki else None,
            "adapted": p["status"] == "Already adapted",
            "adaptation": p["adaptation"] if isinstance(p["adaptation"], str) else None,
            "s": {k: clean(getattr(r, c, None)) for k, c in [
                ("avgScore", "avg_score"), ("readingNow", "reading_now"),
                ("growth90d", "growth_90d"), ("fansNow", "fans_now"), ("trending", "trending"),
                ("accelSignal", "accel_signal"), ("activityNow", "activity_now"),
                ("last24h", "last_24h"), ("prevDaysAvg", "previous_days_avg"),
                ("trendingZ", "trending_z"), ("readers", "readers"), ("wantToRead", "want_to_read"),
                ("wikiViews", "wiki_views_month"), ("wikiMomentum", "wiki_momentum"),
                ("wikiAgeMonths", "wiki_page_age_months"), ("wikiChecked", "wiki_checked")]},
            "py": {"score": clean(p["score"]), "status": p["status"], "accel": clean(p["accel"]),
                   "unaware": clean(p["unaware"]), "spreading": clean(p["spreading"]),
                   "priority": bool(p.get("priority", False))},
            # fan growth percentile in its format now, 1, 2 and 3 months ago (does it last?)
            "gpct": ([clean(p.get(f"gpct_{i}")) for i in range(4)]
                     if r.format != "Book" and "gpct_0" in p else None),
            # anime, foreign series and films: original title, who made them, what they come from
            "screen": ({"native": clean(getattr(r, "native_title", None)), "lang": clean(getattr(r, "native_lang", None)),
                        "studio": clean(getattr(r, "studio", None)), "network": clean(getattr(r, "network", None)),
                        "basedOn": clean(getattr(r, "based_on", None)), "topRank": clean(getattr(r, "top_rank", None))}
                       if r.format in SCREEN_FORMATS else None),
            # what the buzz does not tell: rights, series, reach (src/radar/enrich.py)
            "x": enrichment(r),
            "history": history.get(r.story_id, []),
            "twins": twins.get("twins", {}).get(r.story_id, []),
        })

    ids = {s["id"] for s in out_stories}
    ser: dict[str, dict[str, list]] = {}
    for r in series[series["story_id"].isin(ids)].itertuples():
        ser.setdefault(r.story_id, {}).setdefault(r.kind, []).append([r.x, clean(float(r.value))])
    for kinds in ser.values():
        for k, pts in kinds.items():
            if k != "reader_activity":
                pts.sort(key=lambda p: p[0])

    bt = pd.read_csv(PROCESSED / "backtest_results.csv")
    ctrl = pd.read_csv(PROCESSED / "control_results.csv")
    payload = {
        "generated": datetime.now().isoformat(timespec="seconds"),
        "meta": json.loads((PROCESSED / "watchlist_meta.json").read_text(encoding="utf-8")),
        "stories": out_stories,
        "series": ser,
        "backtest": [{k: clean(v) for k, v in row.items()} for row in bt.to_dict("records")],
        "controls": [{k: clean(v) for k, v in row.items()} for row in ctrl[[
            "title", "format", "popularity", "radar_alert", "months_after_publication",
            "verdict", "deal", "source_url"]].to_dict("records")],
        "summary": json.loads((PROCESSED / "backtest_summary.json").read_text(encoding="utf-8")),
        "bench": bench(),
        "benchLarge": bench_large(),
        "benchLargeLive": bench_large("bench_large_live_action_summary.json"),
        "twinsTest": twins.get("test"),
        "genresScreen": (json.loads((PROCESSED / "genres_screen.json").read_text(encoding="utf-8"))
                         if (PROCESSED / "genres_screen.json").exists() else None),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # synopses: a separate file that stays on this computer (third-party text, see .gitignore)
    syn = RAW / "synopses.csv"
    if syn.exists():
        s = pd.read_csv(syn).dropna()
        s = s[s["story_id"].isin(ids)]
        text = s["synopsis"].map(html.unescape)         # older AniList texts kept "&mdash;" or "&lt;"
        (OUT.parent / "synopses.json").write_text(json.dumps(dict(zip(s["story_id"], text)),
                                                             ensure_ascii=False), encoding="utf-8")
    counts = pd.Series([s["py"]["status"] for s in out_stories]).value_counts().to_dict()
    print(f"saved {OUT} ({OUT.stat().st_size / 1e3:.0f} kB, {len(out_stories)} stories, {counts})")


if __name__ == "__main__":
    main()
