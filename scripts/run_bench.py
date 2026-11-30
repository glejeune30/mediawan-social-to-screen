"""Test bench: replays the radar's rules month by month, as if we had run it in the past.

Two groups of stories:
  - adapted:  19 books and webtoons adapted for the screen, with the date the deal was announced
              (data/seeds/bench_adapted.csv, one trade-press source each). Did a rule fire before
              the deal, and how many months before?
  - controls: popular books and webtoons that were never adapted (data/seeds/control_titles.csv
              and data/seeds/bench_extra_controls.csv, selected by a rule fixed in advance and
              checked in the trade press). Every alert there is a false alarm.

Signals, all with a public history and only what was known at the time (no look-ahead):
  - AniList:        number of fans of a webtoon, sampled each month (daily history kept by AniList)
  - Google Trends:  searches for the title (relative 0-100 scale, only ratios are used)
  - Wikipedia:      date the English article was created and its monthly views

The rules are written below before looking at the results and applied identically to every title.

Run:  python scripts/run_bench.py                     fetch what is missing, then compute
      python scripts/run_bench.py --offline           compute from the saved data only
      python scripts/run_bench.py --extend-controls   select more control titles (same rule)

Outputs:
  data/raw/bench_*.csv                    saved signals (Google Trends, Wikipedia, AniList)
  data/processed/bench_results.csv        one line per title and rule: first alert, lead, verdict
  data/processed/bench_summary.json       per rule: adaptations seen, lead time, false alarms
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from radar.config import SEEDS, RAW, PROCESSED  # noqa: E402
from radar.indicators import source_alerts, momentum, known_at  # noqa: E402
from radar.sources import google_trends, wikipedia, anilist  # noqa: E402

START = pd.Timestamp("2015-07-01")      # Wikipedia pageviews start here
HORIZON_MONTHS = 46                     # controls: watched for 46 months after publication
LAST_MONTH = (pd.Timestamp.today().to_period("M") - 1).start_time

# ---- the rules' parameters, fixed before looking at the results -----------------------------
UNAWARE_VIEWS = 6_000      # the mainstream ignores a story below 6,000 Wikipedia views a month
FAN_GROWTH = 0.30          # AniList: +30 % fans in 3 months = today's top 10 % of webtoons
FAN_FLOOR = 1_000          # ... with at least 1,000 fans (the smallest in this week's radar)
WINDOW = 3                 # "at the same time" = within the same 3 months
SLOW_GROWTH = 1.5          # slow burn: last 12 months at least 1.5 x the 12 months before
SLOW_FAN_FLOOR = 5_000

RULES = {
    "otg1": "Google searches double (last 3 months vs the 6 before), two months in a row "
            "(the rule presented at On the Grill 1)",
    "community": "The community accelerates (AniList fans or Google searches) while the "
                 "mainstream ignores the story (closest to the live radar's 'Act now', which "
                 "ranks stories against each other and cannot be replayed exactly)",
    "double": "Double confirmation: two independent sources light up within 3 months "
              "(AniList fans, Google searches, a new or rising Wikipedia page) while the "
              "mainstream still ignores the story",
    "double_slow": "Double confirmation, plus a path for slow burners: 12 months of steady "
                   "growth while the mainstream ignores the story",
}


# ---- titles ---------------------------------------------------------------------------------
def anilist_id(url) -> float:
    if isinstance(url, str) and "anilist.co/manga/" in url:
        return float(url.rstrip("/").split("/")[-1])
    return np.nan


def load_titles() -> pd.DataFrame:
    adapted = pd.read_csv(SEEDS / "bench_adapted.csv")
    adapted["role"] = "adapted"
    ctrl = pd.read_csv(SEEDS / "control_titles.csv")
    extra = SEEDS / "bench_extra_controls.csv"
    if extra.exists():
        ctrl = pd.concat([ctrl, pd.read_csv(extra)], ignore_index=True)
    checks = pd.read_csv(SEEDS / "control_checks.csv")
    found = set(checks.loc[checks["adaptation_found"].astype(bool), "title"])
    ctrl = ctrl[~ctrl["title"].isin(found)].copy()   # optioned after all: not a control
    ctrl["role"] = "control"
    ctrl["anilist_id"] = ctrl["source_url"].map(anilist_id)
    if "wikipedia_article" not in ctrl:
        ctrl["wikipedia_article"] = np.nan
    titles = pd.concat([adapted, ctrl], ignore_index=True)
    titles["first_published"] = pd.to_datetime(titles["first_published"])
    titles["announcement_date"] = pd.to_datetime(titles.get("announcement_date"))
    return titles


def window(t) -> tuple[pd.Timestamp, pd.Timestamp]:
    """First and last month watched. Adapted: up to the deal. Controls: 46 months."""
    start = max(t.first_published.to_period("M").start_time - pd.DateOffset(months=12), START)
    if t.role == "adapted":
        end = (t.announcement_date.to_period("M") - 1).start_time   # last complete month
    else:
        end = min((t.first_published + pd.DateOffset(months=HORIZON_MONTHS)).to_period("M")
                  .start_time, LAST_MONTH)
    return start, end


# ---- fetching (only what is not saved yet) --------------------------------------------------
def _cached(name: str, cols: list[str]) -> pd.DataFrame:
    path = RAW / name
    return pd.read_csv(path) if path.exists() else pd.DataFrame(columns=cols)


def fetch_google_trends(titles: pd.DataFrame) -> None:
    path = RAW / "bench_gt.csv"
    gt = _cached("bench_gt.csv", ["title", "date", "value"])
    if gt.empty:   # start from the series already collected for the first two tests
        poc = pd.read_csv(RAW / "poc_raw.csv")
        poc = poc[(poc["source"] == "google_trends") & (poc["window"] == "backtest")]
        gt = pd.concat([poc[["title", "date", "value"]],
                        pd.read_csv(RAW / "control_gt.csv")[["title", "date", "value"]]])
        gt.to_csv(path, index=False)
    for t in titles.itertuples():
        if t.title in set(gt["title"]):
            continue
        start, end = window(t)
        print(f"   google trends: {t.title}", flush=True)
        s = google_trends.interest_over_time(t.gt_keyword, start.strftime("%Y-%m-%d"),
                                             (end + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d"))
        if s.empty:
            s = pd.DataFrame({"date": [start], "value": [np.nan]})   # remember: no data
        gt = pd.concat([gt, s.assign(title=t.title)[["title", "date", "value"]]])
        gt.to_csv(path, index=False)
        time.sleep(12)


def patient(call, waits=(60, 120, 240)):
    """Wikipedia answers '429 Too Many Requests' after a burst: wait a minute or more, retry."""
    for w in waits:
        try:
            out = call()
            time.sleep(1.5)
            return out
        except Exception as e:   # noqa: BLE001
            print(f"   (Wikipedia busy: {e.__class__.__name__}, waiting {w} s)", flush=True)
            time.sleep(w)
    return call()


def resolve_articles(titles: pd.DataFrame) -> dict[str, str | None]:
    """The English article about each story. Adapted titles: given in the seed file (checked by
    hand). Controls: found with the live radar's matching rules (same title or same author)."""
    from radar.watchlist import resolve_wikipedia
    out = {t.title: (t.wikipedia_article if isinstance(t.wikipedia_article, str) else None)
           for t in titles.itertuples()}
    ctrl = titles[titles["role"] == "control"].copy()
    if not ctrl.empty:
        ctrl["story_id"] = [f"c{i}" for i in range(len(ctrl))]
        ctrl["year"] = ctrl["first_published"].dt.year
        found = resolve_wikipedia(ctrl)
        for r in found.itertuples():
            out[r.title] = r.wiki_article.replace(" ", "_") if isinstance(r.wiki_article, str) else None
    return out


def fetch_wikipedia(titles: pd.DataFrame) -> None:
    views = _cached("bench_wikipedia.csv", ["title", "date", "value"])
    pages = _cached("bench_wiki_pages.csv", ["title", "article", "created"])
    todo = titles[~titles["title"].isin(set(pages["title"]))]
    if todo.empty:
        return
    articles = resolve_articles(todo)
    for t in todo.itertuples():
        art = articles.get(t.title)
        created = patient(lambda: wikipedia.creation_date(art)) if art else None
        print(f"   wikipedia: {t.title} -> {art} ({created.date() if created is not None else '-'})",
              flush=True)
        pages = pd.concat([pages, pd.DataFrame([{"title": t.title, "article": art,
                                                 "created": created}])])
        if art:
            start, end = window(t)
            v = patient(lambda: wikipedia.monthly_pageviews(art, start=start,
                                                            end=end + pd.offsets.MonthEnd(0)))
            views = pd.concat([views, v.assign(title=t.title)[["title", "date", "value"]]])
        views.to_csv(RAW / "bench_wikipedia.csv", index=False)
        pages.to_csv(RAW / "bench_wiki_pages.csv", index=False)


def fetch_anilist(titles: pd.DataFrame) -> None:
    """Fans of each webtoon on the 1st of each month (AniList keeps a daily history)."""
    path = RAW / "bench_anilist.csv"
    have = _cached("bench_anilist.csv", ["anilist_id", "date", "fans"])
    web = titles[titles["anilist_id"].notna()]
    todo = [int(i) for i in web["anilist_id"] if int(i) not in set(have["anilist_id"].astype(int))]
    if not todo:
        return
    first = min(window(t)[0] for t in web.itertuples())
    days = pd.date_range(first, LAST_MONTH + pd.DateOffset(months=1), freq="MS")
    print(f"   anilist: {len(todo)} webtoons x {len(days)} months", flush=True)
    rows = []
    for d in days:
        centre = int(d.timestamp())
        page = 1
        while True:
            data = anilist._post(anilist.TRENDS_QUERY, {"ids": todo, "gt": centre - 2 * 86400,
                                                        "lt": centre + 2 * 86400, "page": page})
            for r in data["Page"]["mediaTrends"]:
                if r["popularity"] is not None:
                    rows.append({"anilist_id": r["mediaId"], "day": d,
                                 "date": pd.to_datetime(r["date"], unit="s"), "fans": r["popularity"]})
            if not data["Page"]["pageInfo"]["hasNextPage"]:
                break
            page += 1
    got = pd.DataFrame(rows)
    if not got.empty:
        # closest record to the 1st of the month; the 1st of month m+1 = the end of month m
        got["gap"] = (got["date"] - got["day"]).abs()
        got = got.sort_values("gap").groupby(["anilist_id", "day"], as_index=False).first()
        got["date"] = got["day"] - pd.DateOffset(months=1)
        have = pd.concat([have, got[["anilist_id", "date", "fans"]]])
    have.to_csv(path, index=False)


# ---- signals, month by month ----------------------------------------------------------------
def signals(t, gt: pd.DataFrame, views: pd.DataFrame, pages: pd.DataFrame,
            al: pd.DataFrame) -> pd.DataFrame:
    start, end = window(t)
    df = pd.DataFrame({"date": pd.date_range(start, end, freq="MS")})

    # Google searches: the On the Grill 1 rule
    g = gt[gt["title"] == t.title][["date", "value"]].dropna()
    df["gt_alert"] = False
    df["gt_slow"] = False
    if not g.empty and g["value"].sum() > 0:
        a = source_alerts(g, "google_trends")
        y = g.sort_values("date").set_index("date")["value"].rolling(12, min_periods=12).mean()
        slow = (y / y.shift(12) >= SLOW_GROWTH) & (y >= 2)
        a["gt_slow"] = (slow & slow.shift(1, fill_value=False)).values
        df = df.drop(columns=["gt_alert", "gt_slow"]).merge(
            a[["date", "alert", "gt_slow"]].rename(columns={"alert": "gt_alert"}), on="date",
            how="left")
    df[["gt_alert", "gt_slow"]] = df[["gt_alert", "gt_slow"]].fillna(False).astype(bool)

    # AniList fans (webtoons)
    df["al_alert"] = False
    df["al_slow"] = False
    if pd.notna(t.anilist_id):
        f = al[al["anilist_id"] == int(t.anilist_id)].sort_values("date").set_index("date")["fans"]
        f = f.reindex(pd.date_range(f.index.min() if len(f) else start, end, freq="MS"))
        hot = (f / f.shift(3) - 1 >= FAN_GROWTH) & (f >= FAN_FLOOR)
        slow = (f / f.shift(12) >= 2) & (f >= SLOW_FAN_FLOOR)
        s = pd.DataFrame({"date": f.index, "al_alert": (hot & hot.shift(1, fill_value=False)).values,
                          "al_slow": (slow & slow.shift(1, fill_value=False)).values, "fans": f.values})
        df = df.drop(columns=["al_alert", "al_slow"]).merge(s, on="date", how="left")
    df[["al_alert", "al_slow"]] = df[["al_alert", "al_slow"]].fillna(False).astype(bool)

    # Wikipedia: does an article exist yet, is it new or rising, how many views
    p = pages[pages["title"] == t.title]
    created = pd.to_datetime(p["created"].iloc[0]) if len(p) and pd.notna(p["created"].iloc[0]) else None
    v = views[views["title"] == t.title][["date", "value"]]
    df = df.merge(v.rename(columns={"value": "views"}), on="date", how="left")
    df["views"] = df["views"].fillna(0.0)
    month_end = df["date"] + pd.offsets.MonthBegin(1)
    df["has_page"] = (created < month_end) if created is not None else False
    age = ((month_end - created).dt.days / 30.44) if created is not None else np.nan
    mom = momentum(df["views"]).replace(np.nan, 0)
    df["wiki_rising"] = df["has_page"] & ((age <= 12) | (mom >= 1.25))
    df["unaware"] = ~df["has_page"] | (df["views"] < UNAWARE_VIEWS)

    # only after publication (before: searches for a homonym)
    df = df[df["date"] >= t.first_published.to_period("M").start_time].reset_index(drop=True)
    return df


def lit(s: pd.Series) -> pd.Series:
    """True if the signal was on at least once in the last WINDOW months."""
    return s.astype(int).rolling(WINDOW, min_periods=1).max().astype(bool)


def apply_rules(df: pd.DataFrame) -> dict[str, pd.Series]:
    community = df["al_alert"] | df["gt_alert"]
    sources = lit(df["al_alert"]).astype(int) + lit(df["gt_alert"]).astype(int) \
        + lit(df["wiki_rising"]).astype(int)
    double = (sources >= 2) & (lit(df["al_alert"]) | lit(df["gt_alert"])) & df["unaware"]
    slow = (df["gt_slow"] | df["al_slow"]) & df["unaware"]
    return {
        "otg1": df["gt_alert"],
        "community": community & df["unaware"],
        "double": double,
        "double_slow": double | slow,
    }


# ---- evaluation -----------------------------------------------------------------------------
def evaluate(titles: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    gt = pd.read_csv(RAW / "bench_gt.csv")
    views = pd.read_csv(RAW / "bench_wikipedia.csv")
    for d in (gt, views):   # saved by different scripts: "2020-01-01" or "2020-01-01 00:00:00"
        d["date"] = pd.to_datetime(d["date"], format="mixed").dt.normalize()
    pages = pd.read_csv(RAW / "bench_wiki_pages.csv")
    al = _cached("bench_anilist.csv", ["anilist_id", "date", "fans"])
    al["date"] = pd.to_datetime(al["date"])
    rows = []
    for t in titles.itertuples():
        df = signals(t, gt, views, pages, al)
        for rule, fired in apply_rules(df).items():
            first = df.loc[fired.values, "date"].min() if fired.any() else None
            row = {"title": t.title, "format": t.format, "role": t.role, "rule": rule,
                   "first_published": t.first_published.date(),
                   "deal": t.announcement_date.date() if t.role == "adapted" else None,
                   "alert_month": first.date() if first is not None else None,
                   "has_google_trends": bool(gt[gt["title"] == t.title]["value"].sum() > 0),
                   "has_anilist": pd.notna(t.anilist_id)}
            if t.role == "adapted":
                lead = (t.announcement_date - known_at(first)).days / 30.44 if first is not None else None
                row["lead_months"] = round(lead, 1) if lead is not None else None
                row["verdict"] = "seen before the deal" if first is not None else "missed"
            else:
                row["months_after_publication"] = (round((known_at(first) - t.first_published).days
                                                         / 30.44, 1) if first is not None else None)
                row["verdict"] = "false alarm" if first is not None else "no alert"
            rows.append(row)
    res = pd.DataFrame(rows)

    summary = {"rules": RULES, "parameters": {
        "unaware_views": UNAWARE_VIEWS, "fan_growth_3_months": FAN_GROWTH, "fan_floor": FAN_FLOOR,
        "window_months": WINDOW, "control_horizon_months": HORIZON_MONTHS},
        "adapted_total": int((titles["role"] == "adapted").sum()),
        "controls_total": int((titles["role"] == "control").sum()),
        # a rule that fired for every title would reach this precision: the bar to beat
        "base_rate": round(float((titles["role"] == "adapted").mean()), 2),
        "live_rule": "community", "by_rule": {}}
    for rule in RULES:
        r = res[res["rule"] == rule]
        ad, ct = r[r["role"] == "adapted"], r[r["role"] == "control"]
        hits = int(ad["alert_month"].notna().sum())
        fa = int(ct["alert_month"].notna().sum())
        out = {"seen": hits, "adapted": len(ad), "median_lead_months":
               float(ad["lead_months"].median()) if hits else None,
               "false_alarms": fa, "controls": len(ct),
               "precision": round(hits / (hits + fa), 2) if hits + fa else None}
        for fmt in ["Book", "Webtoon"]:
            a, c = ad[ad["format"] == fmt], ct[ct["format"] == fmt]
            out[fmt] = {"seen": int(a["alert_month"].notna().sum()), "adapted": len(a),
                        "false_alarms": int(c["alert_month"].notna().sum()), "controls": len(c)}
        summary["by_rule"][rule] = out
    return res, summary


# ---- more control titles, same selection rule as the false-alarm test ------------------------
def extend_controls(n_books: int = 8, n_webtoons: int = 4) -> None:
    import run_control_test as rct
    from radar.sources import openlibrary
    from radar.watchlist import resolve_wikipedia, is_screen_adaptation
    known = set(pd.read_csv(SEEDS / "control_titles.csv")["title"]) \
        | set(pd.read_csv(SEEDS / "bench_adapted.csv")["title"])
    norm = lambda s: s.lower().replace("’", "'")  # noqa: E731
    known_n = {norm(k) for k in known}

    books = openlibrary.popular_books(2019, 2022)
    books["format"] = "Book"
    books["story_id"] = "ol-" + books["source_id"].str.replace("/works/", "", regex=False)
    books = books[~books["title"].map(norm).isin(known_n)]
    books = books.sort_values("want_to_read", ascending=False).head(4 * n_books)
    books = resolve_wikipedia(books)
    desc = books["wiki_description"].fillna("")
    adapted = books["wiki_adapted"] | pd.Series(
        [is_screen_adaptation(d, t, "Book") for d, t in zip(desc, books["title"])], index=books.index)
    books = books[~adapted]
    books = books[~books["story_id"].isin(rct._ambiguous(books))].head(n_books).copy()
    books["first_published"] = books["year"].astype(int).astype(str) + "-01-01"
    books["selection"] = "Open Library most wanted (2019-2022), no adaptation listed on Wikipedia (next 8)"
    books["popularity"] = books["want_to_read"].map(lambda v: f"{v:,.0f} want to read")

    raw = pd.read_csv(RAW / "watchlist_raw.csv").drop_duplicates("story_id")
    web = raw[(raw["format"] == "Webtoon") & raw["year"].between(2018, 2022)].copy()
    web = web[~web["title"].map(norm).isin(known_n)]
    desc = web["wiki_description"].fillna("")
    adapted = (web["adaptation"].notna() | web["wiki_adapted"].fillna(False).astype(bool)
               | pd.Series([is_screen_adaptation(d, t, "Webtoon") for d, t in
                            zip(desc, web["title"])], index=web.index))
    web = web[~adapted & ~web["title"].str.contains(r"[^\x00-\x7F’']", regex=True)]
    web = web[~web["story_id"].isin(rct._ambiguous(web))]
    web = web.sort_values("fans_now", ascending=False).head(n_webtoons).copy()
    ids = web["story_id"].str.replace("al-", "").astype(int).tolist()
    q = """query ($ids: [Int]) { Page(perPage: 50) { media(id_in: $ids) { id startDate { year month } } } }"""
    starts = {m["id"]: m["startDate"] for m in anilist._post(q, {"ids": ids})["Page"]["media"]}
    web["first_published"] = [f"{starts[i]['year']}-{(starts[i]['month'] or 1):02d}-01" for i in ids]
    web["selection"] = "AniList fans (next 4 started 2018-2022), no adaptation listed"
    web["popularity"] = web["fans_now"].map(lambda v: f"{v:,.0f} AniList fans")

    cols = ["title", "format", "author", "first_published", "popularity", "selection", "source_url"]
    extra = pd.concat([books[cols], web[cols]], ignore_index=True)
    extra["gt_keyword"] = extra["title"].str.lower().str.replace("’", "'")
    extra.to_csv(SEEDS / "bench_extra_controls.csv", index=False)
    print(extra[["format", "title", "author", "first_published", "popularity"]].to_string(index=False))


if __name__ == "__main__":
    if "--extend-controls" in sys.argv:
        extend_controls()
        sys.exit()
    titles = load_titles()
    if "--offline" not in sys.argv:
        print("Fetching what is missing", flush=True)
        fetch_anilist(titles)
        fetch_wikipedia(titles)
        fetch_google_trends(titles)
    res, summary = evaluate(titles)
    res.to_csv(PROCESSED / "bench_results.csv", index=False)
    (PROCESSED / "bench_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    pd.set_option("display.width", 200)
    for rule in RULES:
        print(f"\n== {rule}: {RULES[rule]}")
        print(res[res["rule"] == rule][["role", "format", "title", "alert_month", "verdict",
                                        "lead_months"]].to_string(index=False))
    print(json.dumps(summary["by_rule"], indent=2))
