"""The large test bench: about 480 manga, webtoons and manhua chosen by a fixed rule, replayed month
by month on AniList's own history.

Why: the first bench (scripts/run_bench.py) has 40 hand-picked stories. With so few, one story more
or less moves precision by 5 points, so it cannot tell a better rule from luck. This one is ten
times larger, selected automatically, and its rules were written down before any data was fetched
(committed on 1 Dec 2026 before the first run).

Who is in it:
  - AniList comics (format MANGA, not adult) first published in 2018-2022: the 200 most popular
    Japanese manga, the 200 most popular Korean webtoons and the 80 most popular Chinese manhua.
  - Adapted: AniList lists an anime adapted from it. Date of the deal: the day AniList's entry for
    that anime starts its history. AniList adds an anime when it is announced: for Solo Leveling and
    Viral Hit this matches the trade-press date to the day. Some entries only start at release
    (Lookism: 2.5 months late), so an alert must come at least 3 months before that date to count.
  - Never adapted (controls): no anime on AniList and no film or series "based on" it on Wikidata.
    Stories adapted in live action only (Korean dramas are not on AniList) are left out, as their
    date is unknown. Controls are watched 46 months after publication, like the first bench.

Signals, each month (1st of the month), only what was known then:
  - AniList: fans (popularity), average score, readers in progress (AniList keeps a daily history).
  - Wikipedia (English article linked to the AniList entry on Wikidata): created yet? monthly views.

The rules (parameters below, fixed before fetching):
  live              the live radar's "Act now": among the stories of its format that month (at least
                    1,000 fans), in the top 10 % for fan growth over 3 months, and the mainstream
                    ignores it (no English Wikipedia page, or under 6,000 views the month before)
  bench             the first bench's community rule: +30 % fans in 3 months, two months in a row,
                    mainstream unaware
  quality           live + average score of at least 75/100 (readers like it, not only talk about it)
  engaged           live + share of fans reading it right now above the format's median
  sustained         top 10 % in at least 3 of the last 4 months, mainstream unaware (not a launch blip)
  big               live + more fans than the format's median that month
  quality_sustained sustained + average score of at least 75
  no_filter         top 10 % growth alone, without the mainstream filter

A story counts once: its first alert. Precision = share of the stories alerted that were adapted;
the bar to beat is the share of adapted stories in the bench (a rule alerting on everything).

Run:  python scripts/run_bench_large.py            fetch what is missing (about 45 minutes the first time)
      python scripts/run_bench_large.py --offline  compute from the saved data only
Outputs: data/raw/bench_large_*.csv, data/processed/bench_large_results.csv,
         data/processed/bench_large_summary.json
"""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path
from urllib.parse import unquote

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.config import RAW, PROCESSED, USER_AGENT  # noqa: E402
from radar.sources import anilist, wikipedia  # noqa: E402

UNIVERSE = {"JP": 200, "KR": 200, "CN": 80}
FORMAT = {"JP": "Manga", "KR": "Webtoon", "CN": "Manhua"}
STARTED = (20180000, 20230000)                    # first published in 2018-2022
HISTORY_FROM = pd.Timestamp("2017-10-01")
LAST_MONTH = (pd.Timestamp.today().to_period("M") - 1).start_time
SCREEN_FORMATS = {"TV", "TV_SHORT", "MOVIE", "ONA", "OVA", "SPECIAL"}
SCREEN_TYPES = "wd:Q11424 wd:Q5398426 wd:Q63952888 wd:Q526877 wd:Q581714 wd:Q202866 wd:Q506240 wd:Q1259759"

# ---- the rules' parameters, fixed on 1 Dec 2026 before fetching the data ---------------------
UNAWARE_VIEWS = 6_000
FAN_FLOOR = 1_000
ABS_GROWTH = 0.30
TOP_SHARE = 0.10
GOOD_SCORE = 75
SUSTAIN = (3, 4)            # top 10 % in at least 3 of the last 4 months
HORIZON_MONTHS = 46
MARGIN_MONTHS = 3

RULES = {
    "live": "Live radar's 'Act now': top 10 % fan growth (3 months) in its format, mainstream unaware",
    "bench": "First bench's rule: +30 % fans in 3 months, two months in a row, mainstream unaware",
    "quality": "live + average score of at least 75/100",
    "engaged": "live + share of fans reading it now above the format's median",
    "sustained": "top 10 % in at least 3 of the last 4 months, mainstream unaware",
    "big": "live + more fans than the format's median",
    "quality_sustained": "sustained + average score of at least 75/100",
    "no_filter": "top 10 % fan growth alone, without the mainstream filter",
}

TITLES = RAW / "bench_large_titles.csv"
ANIME = RAW / "bench_large_anime.csv"
TRENDS = RAW / "bench_large_trends.csv"
WIKIDATA = RAW / "bench_large_wikidata.csv"
WIKI = RAW / "bench_large_wiki.csv"
VIEWS = RAW / "bench_large_views.csv"

LIST_QUERY = """
query ($page: Int, $c: CountryCode, $gt: FuzzyDateInt, $lt: FuzzyDateInt) {
  Page(page: $page, perPage: 50) {
    media(type: MANGA, format: MANGA, countryOfOrigin: $c, isAdult: false,
          startDate_greater: $gt, startDate_lesser: $lt, sort: POPULARITY_DESC) {
      id title { english romaji } startDate { year month day } popularity averageScore genres
      relations { edges { relationType node { id type format } } }
    }
  }
}"""
FIRST_QUERY = """query ($id: Int) { Page(perPage: 1) { mediaTrends(mediaId: $id, sort: DATE) { date } } }"""
MONTH_QUERY = """
query ($ids: [Int], $gt: Int, $lt: Int, $page: Int) {
  Page(page: $page, perPage: 50) {
    pageInfo { hasNextPage }
    mediaTrends(mediaId_in: $ids, date_greater: $gt, date_lesser: $lt) {
      mediaId date popularity averageScore inProgress
    }
  }
}"""


# ---- fetching (only what is not saved yet) ------------------------------------------------------
def select_titles() -> pd.DataFrame:
    if TITLES.exists():
        return pd.read_csv(TITLES)
    rows = []
    for country, n in UNIVERSE.items():
        page = 1
        while sum(r["country"] == country for r in rows) < n:
            media = anilist._post(LIST_QUERY, {"page": page, "c": country, "gt": STARTED[0],
                                               "lt": STARTED[1]})["Page"]["media"]
            if not media:
                break
            for m in media:
                sd = m["startDate"]
                anime = [e["node"]["id"] for e in m["relations"]["edges"]
                         if e["relationType"] == "ADAPTATION" and e["node"]["type"] == "ANIME"
                         and e["node"]["format"] in SCREEN_FORMATS]
                rows.append({"id": m["id"], "country": country, "format": FORMAT[country],
                             "title": m["title"]["english"] or m["title"]["romaji"],
                             "start": f"{sd['year']}-{sd['month'] or 1:02d}-{sd['day'] or 1:02d}",
                             "fans_now": m["popularity"], "score_now": m["averageScore"],
                             "genres": ", ".join(m["genres"] or []), "anime_ids": json.dumps(anime)})
            page += 1
        print(f"   {country}: {sum(r['country'] == country for r in rows)} titles", flush=True)
    df = pd.DataFrame(rows).drop_duplicates("id")
    df = pd.concat([df[df["country"] == c].head(n) for c, n in UNIVERSE.items()], ignore_index=True)
    df.to_csv(TITLES, index=False)
    return df


def fetch_anime_dates(titles: pd.DataFrame) -> pd.DataFrame:
    have = pd.read_csv(ANIME) if ANIME.exists() else pd.DataFrame(columns=["anime_id", "first_trend"])
    ids = sorted({i for s in titles["anime_ids"] for i in json.loads(s)} - set(have["anime_id"]))
    print(f"   anime adaptations to date: {len(ids)}", flush=True)
    for k, i in enumerate(ids):
        tr = anilist._post(FIRST_QUERY, {"id": int(i)})["Page"]["mediaTrends"]
        first = pd.to_datetime(tr[0]["date"], unit="s").normalize() if tr else pd.NaT
        have = pd.concat([have, pd.DataFrame([{"anime_id": i, "first_trend": first}])])
        if k % 20 == 19 or k == len(ids) - 1:
            have.to_csv(ANIME, index=False)
    return have


def is_date(d) -> bool:
    return isinstance(d, pd.Timestamp) and not pd.isna(d)


def deal_dates(titles: pd.DataFrame, anime: pd.DataFrame) -> pd.Series:
    first = pd.to_datetime(anime.set_index("anime_id")["first_trend"]).to_dict()
    out = {}
    for t in titles.itertuples():
        ids = json.loads(t.anime_ids)
        dates = [first.get(i) for i in ids if pd.notna(first.get(i))]
        out[t.id] = min(dates) if dates else (pd.NaT if not ids else "unknown")
    return pd.Series(out)


def windows(titles: pd.DataFrame, deal: pd.Series) -> dict[int, tuple[pd.Timestamp, pd.Timestamp]]:
    """Months watched: from publication (or the start of AniList's history) to the deal for adapted
    stories, to 46 months after publication for the others."""
    out = {}
    for t in titles.itertuples():
        start = max(pd.Timestamp(t.start).to_period("M").start_time - pd.DateOffset(months=1), HISTORY_FROM)
        d = deal.get(t.id)
        if is_date(d):
            end = d.to_period("M").start_time
        elif isinstance(d, str):          # an anime is listed but AniList has no date for it
            continue
        else:
            end = (pd.Timestamp(t.start) + pd.DateOffset(months=HORIZON_MONTHS)).to_period("M").start_time
        out[t.id] = (start, min(end, LAST_MONTH))
    return out


def fetch_trends(win: dict) -> None:
    """Fans, score and readers on the 1st of each month (AniList records each day at 15:00 UTC)."""
    have = pd.read_csv(TRENDS) if TRENDS.exists() else pd.DataFrame(columns=["id", "date"])
    done = set(zip(have["id"].astype(int), pd.to_datetime(have["date"])))
    months = pd.date_range(HISTORY_FROM, LAST_MONTH, freq="MS")
    for d in months:
        ids = [i for i, (a, b) in win.items() if a <= d <= b and (i, d) not in done]
        if not ids:
            continue
        c = int(d.timestamp())
        got = {}
        for k in range(0, len(ids), 50):
            batch, page = ids[k:k + 50], 1
            while True:
                data = anilist._post(MONTH_QUERY, {"ids": batch, "gt": c + 13 * 3600, "lt": c + 17 * 3600,
                                                   "page": page})["Page"]
                for r in data["mediaTrends"]:
                    got[r["mediaId"]] = r
                if not data["pageInfo"]["hasNextPage"]:
                    break
                page += 1
        rows = [{"id": i, "date": d.date(), "fans": got.get(i, {}).get("popularity"),
                 "score": got.get(i, {}).get("averageScore"), "reading": got.get(i, {}).get("inProgress")}
                for i in ids]
        pd.DataFrame(rows).to_csv(TRENDS, mode="a", header=not TRENDS.exists(), index=False)
        print(f"   anilist {d.date()}: {len(got)}/{len(ids)} stories", flush=True)


def fetch_wikidata(titles: pd.DataFrame) -> pd.DataFrame:
    if WIKIDATA.exists():
        return pd.read_csv(WIKIDATA)
    rows = []
    ids = titles["id"].astype(int).astype(str).tolist()
    for k in range(0, len(ids), 120):
        values = " ".join(f'"{i}"' for i in ids[k:k + 120])
        q = f"""SELECT ?alid (SAMPLE(?a) AS ?article) (COUNT(DISTINCT ?screen) AS ?screens) WHERE {{
          VALUES ?alid {{ {values} }}
          ?item wdt:P8731 ?alid .
          OPTIONAL {{ ?a schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> }}
          OPTIONAL {{ ?screen wdt:P144 ?item . ?screen wdt:P31 ?t . VALUES ?t {{ {SCREEN_TYPES} }} }}
        }} GROUP BY ?alid"""
        for attempt in range(4):
            r = requests.get("https://query.wikidata.org/sparql", params={"query": q, "format": "json"},
                             headers={"User-Agent": USER_AGENT}, timeout=120)
            if r.ok:
                break
            time.sleep(20 * (attempt + 1))
        r.raise_for_status()
        for b in r.json()["results"]["bindings"]:
            art = b.get("article", {}).get("value")
            rows.append({"id": int(b["alid"]["value"]),
                         "article": unquote(art.rsplit("/", 1)[-1]) if art else None,
                         "screens": int(b["screens"]["value"])})
        time.sleep(2)
    df = pd.DataFrame(rows, columns=["id", "article", "screens"])
    df.to_csv(WIKIDATA, index=False)
    print(f"   wikidata: {len(df)} linked, {df['article'].notna().sum()} English articles, "
          f"{(df['screens'] > 0).sum()} with a film or series", flush=True)
    return df


def patient(call, waits=(30, 90, 180)):
    for w in waits:
        try:
            out = call()
            time.sleep(0.5)
            return out
        except Exception as e:  # noqa: BLE001
            print(f"   (Wikipedia busy: {e.__class__.__name__}, waiting {w} s)", flush=True)
            time.sleep(w)
    return call()


def fetch_wikipedia(wd: pd.DataFrame) -> None:
    pages = pd.read_csv(WIKI) if WIKI.exists() else pd.DataFrame(columns=["id", "article", "created"])
    todo = wd[wd["article"].notna() & ~wd["id"].isin(set(pages["id"]))]
    for k, r in enumerate(todo.itertuples()):
        created = patient(lambda: wikipedia.creation_date(r.article))
        v = patient(lambda: wikipedia.monthly_pageviews(r.article, start=str(HISTORY_FROM.date()),
                                                        end=str((LAST_MONTH - pd.Timedelta(days=1)).date())))
        if v is not None and not v.empty:
            v.assign(id=r.id)[["id", "date", "value"]].to_csv(VIEWS, mode="a", header=not VIEWS.exists(),
                                                              index=False)
        pages = pd.concat([pages, pd.DataFrame([{"id": r.id, "article": r.article, "created": created}])])
        pages.to_csv(WIKI, index=False)
        if k % 25 == 24:
            print(f"   wikipedia: {k + 1}/{len(todo)}", flush=True)


# ---- signals and rules --------------------------------------------------------------------------
def monthly(titles: pd.DataFrame, win: dict) -> pd.DataFrame:
    tr = pd.read_csv(TRENDS)
    tr["date"] = pd.to_datetime(tr["date"])
    tr = tr.drop_duplicates(["id", "date"], keep="last")
    grid = pd.concat([pd.DataFrame({"id": i, "date": pd.date_range(a, b, freq="MS")}) for i, (a, b) in win.items()])
    df = grid.merge(tr, on=["id", "date"], how="left").merge(titles[["id", "country"]], on="id")
    df = df.sort_values(["id", "date"]).reset_index(drop=True)
    g = df.groupby("id")
    df["growth3"] = df["fans"] / g["fans"].shift(3) - 1
    df["reading_share"] = df["reading"] / df["fans"]

    # the mainstream: English Wikipedia page created before that month, views the month before
    pages = pd.read_csv(WIKI) if WIKI.exists() else pd.DataFrame(columns=["id", "created"])
    created = pd.to_datetime(pages.set_index("id")["created"], utc=True, errors="coerce").dt.tz_localize(None)
    df["created"] = df["id"].map(created)
    df["has_page"] = df["created"].notna() & (df["created"] < df["date"])
    if VIEWS.exists():
        v = pd.read_csv(VIEWS)
        v["date"] = pd.to_datetime(v["date"]).dt.to_period("M").dt.start_time + pd.DateOffset(months=1)
        df = df.merge(v.rename(columns={"value": "views_prev"}).drop_duplicates(["id", "date"]),
                      on=["id", "date"], how="left")
    else:
        df["views_prev"] = np.nan
    df["unaware"] = ~df["has_page"] | (df["views_prev"].fillna(0) < UNAWARE_VIEWS)

    # compared with the other stories of the same format that month (at least 1,000 fans)
    ok = (df["fans"] >= FAN_FLOOR) & df["growth3"].notna()
    df["pct"] = np.nan
    df.loc[ok, "pct"] = df[ok].groupby(["country", "date"])["growth3"].rank(pct=True)
    df["hot"] = ok & (df["pct"] > 1 - TOP_SHARE)
    med = df[ok].groupby(["country", "date"]).agg(fans_med=("fans", "median"), read_med=("reading_share", "median"))
    df = df.merge(med, left_on=["country", "date"], right_index=True, how="left")
    df = df.sort_values(["id", "date"]).reset_index(drop=True)
    g = df.groupby("id")
    hot_abs = (df["growth3"] >= ABS_GROWTH) & (df["fans"] >= FAN_FLOOR)
    df["hot_abs2"] = hot_abs & hot_abs.groupby(df["id"]).shift(1, fill_value=False)
    df["hot_count"] = g["hot"].transform(lambda s: s.astype(int).rolling(SUSTAIN[1], min_periods=1).sum())
    return df


def apply_rules(df: pd.DataFrame) -> pd.DataFrame:
    good = df["score"] >= GOOD_SCORE
    live = df["hot"] & df["unaware"]
    sustained = (df["hot_count"] >= SUSTAIN[0]) & df["unaware"]
    return pd.DataFrame({
        "live": live,
        "bench": df["hot_abs2"] & df["unaware"],
        "quality": live & good,
        "engaged": live & (df["reading_share"] >= df["read_med"]),
        "sustained": sustained,
        "big": live & (df["fans"] >= df["fans_med"]),
        "quality_sustained": sustained & good,
        "no_filter": df["hot"],
    })


# ---- evaluation ---------------------------------------------------------------------------------
def evaluate(titles: pd.DataFrame, deal: pd.Series, wd: pd.DataFrame, win: dict) -> tuple[pd.DataFrame, dict]:
    df = monthly(titles, win)
    rules = apply_rules(df)
    screens = wd.set_index("id")["screens"].to_dict()
    rows, excluded = [], {"live_action_only": 0, "announced_before_watch": 0, "too_little_data": 0}
    for t in titles.itertuples():
        if t.id not in win:
            continue
        d = deal.get(t.id)
        adapted = is_date(d)
        if not adapted and screens.get(t.id, 0) > 0:
            excluded["live_action_only"] += 1
            continue
        m = df["id"] == t.id
        if m.sum() == 0 or df.loc[m, "fans"].notna().sum() < 6:
            excluded["too_little_data"] += 1
            continue
        last_ok = d - pd.DateOffset(months=MARGIN_MONTHS) if adapted else win[t.id][1]
        watch = m & (df["date"] <= last_ok)
        if adapted and df.loc[watch, "growth3"].notna().sum() == 0:
            excluded["announced_before_watch"] += 1
            continue
        row = {"id": t.id, "title": t.title, "format": t.format, "role": "adapted" if adapted else "control",
               "start": t.start, "deal": d.date() if adapted else None, "fans_now": t.fans_now}
        for rule in RULES:
            fired = df.loc[watch & rules[rule], "date"]
            first = fired.min() if len(fired) else None
            row[rule] = first.date() if first is not None else None
            if adapted:
                row[f"{rule}_lead"] = round((d - first).days / 30.44, 1) if first is not None else None
        rows.append(row)
    res = pd.DataFrame(rows)
    return res, summarise(res, excluded)


def summarise(res: pd.DataFrame, excluded: dict, n_boot: int = 2000) -> dict:
    rng = np.random.default_rng(7)
    out = {"rules": RULES, "parameters": {"unaware_views": UNAWARE_VIEWS, "fan_floor": FAN_FLOOR,
                                          "top_share": TOP_SHARE, "good_score": GOOD_SCORE,
                                          "sustain": list(SUSTAIN), "horizon_months": HORIZON_MONTHS,
                                          "margin_months": MARGIN_MONTHS},
           "universe": UNIVERSE, "excluded": excluded, "by_format": {}, "by_rule": {}}
    groups = {"all": res, **{f: res[res["format"] == f] for f in FORMAT.values()}}
    for name, r in groups.items():
        ad = r["role"] == "adapted"
        out["by_format"][name] = {"stories": len(r), "adapted": int(ad.sum()),
                                  "base_rate": round(float(ad.mean()), 3) if len(r) else None}
    y = (res["role"] == "adapted").to_numpy()
    boot = rng.integers(0, len(res), size=(n_boot, len(res)))
    live_prec = None
    for rule in RULES:
        fired = res[rule].notna().to_numpy()
        stats = {}
        for name, r in groups.items():
            f, a = r[rule].notna(), r["role"] == "adapted"
            stats[name] = {"alerts": int(f.sum()), "seen": int((f & a).sum()), "adapted": int(a.sum()),
                           "false_alarms": int((f & ~a).sum()), "controls": int((~a).sum()),
                           "precision": round(float((f & a).sum() / f.sum()), 3) if f.sum() else None,
                           "recall": round(float((f & a).sum() / a.sum()), 3) if a.sum() else None}
        # precision, 95 % interval from resampling the stories
        num = (fired[boot] & y[boot]).sum(1)
        den = fired[boot].sum(1)
        prec = np.where(den > 0, num / np.maximum(den, 1), np.nan)
        stats["all"]["precision_ci"] = [round(float(np.nanpercentile(prec, 2.5)), 3),
                                        round(float(np.nanpercentile(prec, 97.5)), 3)]
        if rule == "live":
            live_prec = prec
        else:
            diff = prec - live_prec
            stats["all"]["gain_vs_live_ci"] = [round(float(np.nanpercentile(diff, 2.5)), 3),
                                               round(float(np.nanpercentile(diff, 97.5)), 3)]
        leads = res.loc[res["role"] == "adapted", f"{rule}_lead"].dropna()
        stats["all"]["median_lead_months"] = round(float(leads.median()), 1) if len(leads) else None
        out["by_rule"][rule] = stats
    return out


if __name__ == "__main__":
    titles = select_titles()
    wd = fetch_wikidata(titles)
    if "--offline" not in sys.argv:
        wiki = threading.Thread(target=fetch_wikipedia, args=(wd,), daemon=True)
        wiki.start()
        anime = fetch_anime_dates(titles)
        win = windows(titles, deal_dates(titles, anime))
        fetch_trends(win)
        wiki.join()
    anime = pd.read_csv(ANIME)
    deal = deal_dates(titles, anime)
    win = windows(titles, deal)
    res, summary = evaluate(titles, deal, wd, win)
    res.to_csv(PROCESSED / "bench_large_results.csv", index=False)
    (PROCESSED / "bench_large_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("by_format", "excluded")}, indent=1))
    for rule, s in summary["by_rule"].items():
        a = s["all"]
        print(f"{rule:18} alerts {a['alerts']:4}  adapted seen {a['seen']:3}/{a['adapted']:<3}  false alarms "
              f"{a['false_alarms']:3}/{a['controls']:<3}  precision {a['precision']} {a['precision_ci']}  "
              f"vs live {a.get('gain_vs_live_ci', '')}  lead {a['median_lead_months']}")
