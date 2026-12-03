"""Twins: for each story of the radar, the past adaptations it resembles most, as they were
when the radar would have flagged them.

A story is compared with the 19 adapted stories of the test bench on what we know at the time:
  - format (book, webtoon; a manga or a manhua counts as close to a webtoon, a web novel to a book),
  - genres (data/seeds/bench_genres.csv: AniList for webtoons, labelled by hand for books),
  - age: months since first publication,
  - mainstream: Wikipedia page or not, and its monthly views,
  - trajectory (webtoons and manga): AniList fans over the last 2 years, relative to today.

Test (leave one out): for each bench story the radar would have flagged, are most of its 3
nearest bench stories adapted ones? If this predicts adaptation better than chance, the twins
carry information; if not, they are a way to explain a story, not a forecast.

Run:  python scripts/build_twins.py        (run_watchlist.py runs it after each collection)
Output: data/processed/twins.json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from radar.config import SEEDS, RAW, PROCESSED  # noqa: E402
import run_bench as rb  # noqa: E402

OUT = PROCESSED / "twins.json"
WEIGHTS = {"format": .25, "genres": .35, "age": .15, "mainstream": .10, "trajectory": .15}
TRAJ_MONTHS = (24, 18, 12, 9, 6, 3)          # fans then, relative to fans at the moment compared
SYNONYMS = {"sci-fi": "science fiction", "mystery": "thriller & mystery", "thriller": "thriller & mystery"}


def genre_set(text) -> set[str]:
    out = set()
    for g in str(text or "").split(","):
        g = g.strip().lower()
        if g:
            out.add(SYNONYMS.get(g, g))
    return out


# ---- profiles -----------------------------------------------------------------------------------
def bench_profiles() -> list[dict]:
    """Every bench story as it was at its first alert (or a year before the deal if none)."""
    titles = rb.load_titles()
    gt = pd.read_csv(RAW / "bench_gt.csv")
    views = pd.read_csv(RAW / "bench_wikipedia.csv")
    for d in (gt, views):
        d["date"] = pd.to_datetime(d["date"], format="mixed").dt.normalize()
    pages = pd.read_csv(RAW / "bench_wiki_pages.csv")
    al = pd.read_csv(RAW / "bench_anilist.csv")
    al["date"] = pd.to_datetime(al["date"])
    genres = pd.read_csv(SEEDS / "bench_genres.csv").set_index("title")["genres"].to_dict()
    adapted = pd.read_csv(SEEDS / "bench_adapted.csv").set_index("title")
    out = []
    for t in titles.itertuples():
        df = rb.signals(t, gt, views, pages, al)
        if df.empty:
            continue
        rules = rb.apply_rules(df)
        fired = (rules["otg1"] | rules["community"]).values
        if fired.any():
            i = int(np.argmax(fired))
        elif t.role == "adapted":
            i = max(0, len(df) - 12)
        else:
            i = len(df) - 1
        at = df.iloc[i]
        month = at["date"]
        p = {"title": t.title, "role": t.role, "format": t.format, "alerted": bool(fired.any()),
             "genres": genre_set(genres.get(t.title)), "month": month,
             "age": (month - t.first_published).days / 30.44,
             "has_page": bool(at["has_page"]), "views": float(at["views"]), "traj": None}
        if pd.notna(t.anilist_id):
            f = al[al["anilist_id"] == int(t.anilist_id)].set_index("date")["fans"]
            now = f.get(month)
            if now and now > 0:
                p["traj"] = [float(f.get(month - pd.DateOffset(months=k), np.nan)) / now for k in TRAJ_MONTHS]
                p["fans"] = float(now)
        if t.role == "adapted":
            a = adapted.loc[t.title]
            p.update(deal=str(t.announcement_date.date()), event=a["announcement_event"],
                     source_url=a["source_url"],
                     lead=round((t.announcement_date - (month + pd.offsets.MonthBegin(1))).days / 30.44, 1))
        out.append(p)
    return out


def radar_profiles(snapshot: pd.Timestamp) -> list[dict]:
    """The stories of this week's radar, described the same way."""
    w = pd.read_csv(PROCESSED / "watchlist.csv")
    raw = pd.read_csv(RAW / "watchlist_raw.csv").drop_duplicates("story_id")
    start_month = raw.set_index("story_id").get("start_month", pd.Series(dtype=float)).to_dict()
    hist = pd.read_csv(RAW / "watchlist_history.csv")
    fans = hist[hist["kind"] == "fans"].copy()
    fans["x"] = pd.to_datetime(fans["x"])
    out = []
    for r in w.itertuples():
        year = r.year if pd.notna(r.year) else None
        month = start_month.get(r.story_id)
        month = int(month) if pd.notna(month) and month else 7      # unknown month: mid-year
        pub = pd.Timestamp(int(year), month, 1) if year else None
        p = {"id": r.story_id, "title": r.title, "format": r.format, "genres": genre_set(r.genres),
             "age": (snapshot - pub).days / 30.44 if pub is not None else None,
             "has_page": pd.notna(r.wiki_views_month), "views": float(r.wiki_views_month or 0)
             if pd.notna(r.wiki_views_month) else 0.0, "traj": None}
        f = fans[fans["story_id"] == r.story_id].sort_values("x")
        if r.format != "Book" and len(f) >= 4 and pd.notna(r.fans_now) and r.fans_now > 0:
            s = f.groupby("x")["value"].last()   # one value per day
            traj = []
            for k in TRAJ_MONTHS:
                target = snapshot - pd.DateOffset(months=k)
                near = s.index[np.argmin(np.abs((s.index - target).days))]
                traj.append(float(s[near]) / r.fans_now if abs((near - target).days) <= 20 else np.nan)
            p["traj"] = traj
        out.append(p)
    return out


# ---- similarity ---------------------------------------------------------------------------------
FAMILY = {"Book": "text", "Novel": "text", "Webtoon": "comic", "Manga": "comic", "Manhua": "comic"}


def format_closeness(fa: str, fb: str) -> float:
    """1 same format; 0.7 same family (webtoon, manga, manhua; or book and web novel); 0.4 a web
    novel and a comic (web novels often become webtoons); 0 a book and a comic."""
    if fa == fb:
        return 1.0
    if FAMILY.get(fa) == FAMILY.get(fb):
        return 0.7
    return 0.4 if "Novel" in (fa, fb) else 0.0


def similarity(a: dict, b: dict) -> tuple[float, list[str]]:
    why = []
    parts = {}
    parts["format"] = format_closeness(a["format"], b["format"])
    if parts["format"] == 1.0:
        why.append("même format")
    common = a["genres"] & b["genres"]
    union = a["genres"] | b["genres"]
    parts["genres"] = len(common) / len(union) if union else 0.0
    if common:
        why.append("genres communs : " + ", ".join(sorted(g.capitalize() for g in common)))
    if a.get("age") is not None and b.get("age") is not None:
        parts["age"] = math.exp(-abs(a["age"] - b["age"]) / 24)
        if abs(a["age"] - b["age"]) <= 12:
            why.append("au même âge, " + (f"environ {round(b['age'] / 12)} an{'s' if b['age'] >= 18 else ''} après parution"
                                          if b["age"] >= 12 else "moins d'un an après parution"))
    else:
        parts["age"] = 0.5
    if a["has_page"] == b["has_page"]:
        parts["mainstream"] = 1.0 if not a["has_page"] else math.exp(-abs(
            math.log10(max(a["views"], 1)) - math.log10(max(b["views"], 1))))
        why.append("pas encore de page Wikipedia" if not a["has_page"] else "même notoriété sur Wikipedia")
    else:
        parts["mainstream"] = 0.3
    ta, tb = a.get("traj"), b.get("traj")
    if ta and tb:
        pairs = [(x, y) for x, y in zip(ta, tb) if x and y and not (math.isnan(x) or math.isnan(y))]
        if len(pairs) >= 3:
            rmse = math.sqrt(sum((math.log(x) - math.log(y)) ** 2 for x, y in pairs) / len(pairs))
            parts["trajectory"] = math.exp(-2 * rmse)
            if parts["trajectory"] >= 0.5:
                why.append("courbe de fans proche")
    used = {k: v for k, v in parts.items()}
    total = sum(WEIGHTS[k] for k in used)
    score = sum(WEIGHTS[k] * v for k, v in used.items()) / total
    return score, why


# ---- the test -----------------------------------------------------------------------------------
def loo_test(profiles: list[dict], k: int = 3) -> dict:
    pool = [p for p in profiles if p["alerted"]]
    hits = rows = 0
    pred_adapted = correct_adapted = 0
    detail = []
    for p in pool:
        others = sorted((q for q in pool if q is not p), key=lambda q: -similarity(p, q)[0])[:k]
        votes = sum(q["role"] == "adapted" for q in others)
        guess = votes * 2 > k
        truth = p["role"] == "adapted"
        rows += 1
        hits += guess == truth
        if guess:
            pred_adapted += 1
            correct_adapted += truth
        detail.append({"title": p["title"], "role": p["role"], "format": p["format"], "guess_adapted": guess,
                       "neighbours": [q["title"] for q in others]})
    base = sum(p["role"] == "adapted" for p in pool) / len(pool)
    by_format = {}
    for fmt in ("Book", "Webtoon"):
        d = [x for x in detail if x["format"] == fmt]
        if d:
            by_format[fmt] = {"stories": len(d), "right": sum(x["guess_adapted"] == (x["role"] == "adapted") for x in d)}
    return {"stories": rows, "k": k, "accuracy": round(hits / rows, 2),
            "precision": round(correct_adapted / pred_adapted, 2) if pred_adapted else None,
            "predicted_adapted": pred_adapted, "base_rate": round(base, 2),
            "majority_rate": round(max(base, 1 - base), 2), "by_format": by_format, "detail": detail}


def clean(values):
    return [None if v is None or (isinstance(v, float) and math.isnan(v)) else round(v, 4) for v in values]


def main() -> None:
    meta = json.loads((PROCESSED / "watchlist_meta.json").read_text(encoding="utf-8"))
    snapshot = pd.Timestamp(meta["snapshot"])
    bench = bench_profiles()
    test = loo_test(bench)
    library = [p for p in bench if p["role"] == "adapted"]
    twins = {}
    for s in radar_profiles(snapshot):
        if s["format"] not in FAMILY:      # anime, series and films: no adapted story to compare with
            continue
        scored = sorted(((similarity(s, b), b) for b in library), key=lambda x: -x[0][0])[:2]
        twins[s["id"]] = [{
            "title": b["title"], "format": b["format"], "sim": round(sc, 2), "why": why,
            "alert": str(b["month"].date()), "deal": b["deal"], "lead": b["lead"],
            "event": b["event"], "source_url": b["source_url"],
            "traj": {"mine": clean(s["traj"]), "twin": clean(b["traj"]), "months": list(TRAJ_MONTHS)}
            if s.get("traj") and b.get("traj") else None,
        } for (sc, why), b in scored]
    OUT.write_text(json.dumps({"twins": twins, "test": test}, ensure_ascii=False, default=str),
                   encoding="utf-8")
    print(f"twins: {len(twins)} stories; leave-one-out on {test['stories']} flagged bench stories: "
          f"{test['accuracy']:.0%} right (always guessing the majority: {test['majority_rate']:.0%}), "
          f"precision {test['precision']} vs base rate {test['base_rate']}; by format {test['by_format']}")


if __name__ == "__main__":
    main()
