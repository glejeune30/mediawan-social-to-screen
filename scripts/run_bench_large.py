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
  - Wikipedia (English article linked to the AniList entry on Wikidata): monthly views; the page
    counts as existing from its first month with views (the creation-date API refuses bursts).
    Stories whose AniList entry is not linked on Wikidata count as having no page: the mainstream
    filter is weaker here than in the live radar, which searches Wikipedia by title.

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

Complement: films and series in live action (fixed on 2 Dec 2026, before fetching their data; the
anime-only result above stays the reference). Webtoons are mostly adapted as Korean dramas, which
AniList does not list, so the reference undercounts their adaptations.
  - Adapted also counts a film or a series in live action "based on" the story on Wikidata (P144,
    or listed as the story's derivative work, P4969): one of LIVE_TYPES below and not an animation
    (no type or genre in ANIMATED).
  - The story's Wikidata item is found by its AniList ID (P8731), else its MyAnimeList ID (P4087),
    else its exact title (original, English or romaji) among comics items (COMICS); a title that
    matches several comics items stays unmatched.
  - Date of the deal for a live-action adaptation: the day its Wikidata item was created, or 6
    months before its first release if that is earlier (items are often created at the
    announcement, sometimes later). With an anime too, the earliest date counts. The same 3-month
    margin applies.
  - Same stories, same signals (the reference's fans and Wikipedia views), same rules and measures:
    only who counts as adapted, and when, changes. A story adapted with no usable date stays out.

Run:  python scripts/run_bench_large.py            fetch what is missing (about 45 minutes the first time)
      python scripts/run_bench_large.py --offline  compute from the saved data only
      --skip-wikipedia / --wikipedia-only          fetch AniList and Wikipedia separately (Wikipedia
                                                   slows down whoever calls it too often)
      --live-action                                the complement (fetches its Wikidata data first)
Outputs: data/raw/bench_large_*.csv, data/processed/bench_large_results.csv,
         data/processed/bench_large_summary.json, and for the complement
         data/processed/bench_large_live_action_*.csv / .json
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

# ---- the complement's definitions, fixed on 2 Dec 2026 before fetching the live-action data -----
LIVE_TYPES = {                   # Wikidata types of a film or series in live action
    "Q11424", "Q5398426", "Q526877", "Q15416", "Q506240", "Q1259759",   # film, TV series, web series,
    "Q18011172", "Q24856", "Q3464665", "Q24862"}    # TV programme, TV film, miniseries, film project,
                                                    # film series, TV series season, short film
ANIMATED = {                     # types and genres that make it an animation
    "Q63952888", "Q20650540", "Q113687694", "Q220898", "Q113671041", "Q117467240", "Q117467246",
    "Q104775758", "Q100269041", "Q1047299", "Q202866", "Q102364578", "Q122795007", "Q29982285",
    "Q581714", "Q1107", "Q11425"}
COMICS = {                       # types of a comics item (manga, manhwa, webtoon, manhua...)
    "Q21198342", "Q7978994", "Q74262765", "Q865484", "Q213369", "Q8274", "Q137637896", "Q21202185",
    "Q1004", "Q133863495", "Q137644978", "Q14406742", "Q754669", "Q562214"}
RELEASE_LEAD_MONTHS = 6          # a live-action adaptation is public at least 6 months before release

TITLES = RAW / "bench_large_titles.csv"
ANIME = RAW / "bench_large_anime.csv"
TRENDS = RAW / "bench_large_trends.csv"
WIKIDATA = RAW / "bench_large_wikidata.csv"
WIKI = RAW / "bench_large_wiki.csv"
VIEWS = RAW / "bench_large_views.csv"
IDS = RAW / "bench_large_ids.csv"               # complement: MyAnimeList id and the three titles
ITEMS = RAW / "bench_large_items.csv"           # complement: the story's Wikidata item, and how found
LIVE = RAW / "bench_large_screen_works.csv"     # complement: works based on each story
CREATED = RAW / "bench_large_created.csv"       # complement: creation day of their Wikidata items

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
        # monthly views only: the page "exists" from its first month with views (the API that gives
        # creation dates refuses bursts; the views API does not)
        v = patient(lambda: wikipedia.monthly_pageviews(r.article, start=str(HISTORY_FROM.date()),
                                                        end=str((LAST_MONTH - pd.Timedelta(days=1)).date())))
        first = None
        if v is not None and not v.empty:
            v.assign(id=r.id)[["id", "date", "value"]].to_csv(VIEWS, mode="a", header=not VIEWS.exists(),
                                                              index=False)
            seen = v[v["value"] > 0]
            first = pd.Timestamp(seen["date"].min()) if len(seen) else None
        pages = pd.concat([pages, pd.DataFrame([{"id": r.id, "article": r.article, "created": first}])])
        pages.to_csv(WIKI, index=False)
        if k % 25 == 24:
            print(f"   wikipedia: {k + 1}/{len(todo)}", flush=True)


# ---- complement: films and series in live action (Wikidata) ------------------------------------
IDS_QUERY = """query ($ids: [Int]) { Page(perPage: 50) {
  media(id_in: $ids, type: MANGA) { id idMal countryOfOrigin title { english romaji native } } } }"""
# language tags of the original title on Wikidata (Chinese labels can be tagged three ways)
SEARCH_LANG_TAGS = {"KR": ("ko",), "JP": ("ja",), "CN": ("zh", "zh-hans", "zh-cn"),
                    "TW": ("zh", "zh-hant", "zh-tw")}


def sparql(query: str) -> list[dict]:
    for attempt in range(4):
        r = requests.get("https://query.wikidata.org/sparql", params={"query": query, "format": "json"},
                         headers={"User-Agent": USER_AGENT}, timeout=120)
        if r.ok:
            time.sleep(1)
            return r.json()["results"]["bindings"]
        time.sleep(20 * (attempt + 1))
    r.raise_for_status()
    return []


def wikidata_api(params: dict, tries: int = 20) -> dict:
    """Wikidata's API, patiently: when it says "too many requests", wait longer and longer (up to
    10 minutes) rather than give up; a few dozen calls are enough here."""
    for attempt in range(tries):
        r = requests.get("https://www.wikidata.org/w/api.php", params={**params, "format": "json"},
                         headers={"User-Agent": USER_AGENT}, timeout=60)
        if r.status_code != 429:
            r.raise_for_status()
            time.sleep(3)
            return r.json()
        wait = min(600, max(int(r.headers.get("Retry-After", 0) or 0), 60 * (attempt + 1)))
        print(f"   (Wikidata busy, waiting {wait} s)", flush=True)
        time.sleep(wait)
    r.raise_for_status()
    return {}


def entity(binding: dict, key: str) -> str | None:
    v = binding.get(key, {}).get("value")
    return v.rsplit("/", 1)[-1] if v else None


def fetch_ids(titles: pd.DataFrame) -> pd.DataFrame:
    if IDS.exists():
        return pd.read_csv(IDS)
    rows, ids = [], titles["id"].astype(int).tolist()
    for k in range(0, len(ids), 50):
        for m in anilist._post(IDS_QUERY, {"ids": ids[k:k + 50]})["Page"]["media"]:
            rows.append({"id": m["id"], "mal": m["idMal"], "country": m["countryOfOrigin"], **m["title"]})
    df = pd.DataFrame(rows)
    df.to_csv(IDS, index=False)
    return df


def fetch_items(ids: pd.DataFrame) -> pd.DataFrame:
    """The story's Wikidata item: by AniList ID, else MyAnimeList ID, else exact title (comics only)."""
    if ITEMS.exists():
        return pd.read_csv(ITEMS)
    found: dict[int, tuple[str, str]] = {}
    mal_to_id = {int(m): int(i) for m, i in zip(ids["mal"], ids["id"]) if pd.notna(m)}
    for how, prop, keys in (("anilist", "P8731", ids["id"].astype(int).tolist()),
                            ("myanimelist", "P4087", list(mal_to_id))):
        for k in range(0, len(keys), 150):
            values = " ".join(f'"{v}"' for v in keys[k:k + 150])
            for b in sparql(f"SELECT ?v ?item WHERE {{ VALUES ?v {{ {values} }} ?item wdt:{prop} ?v . }}"):
                v = int(b["v"]["value"])
                found.setdefault(v if how == "anilist" else mal_to_id[v], (entity(b, "item"), how))
    print(f"   wikidata items by id: {len(found)}/{len(ids)}", flush=True)
    # exact title: a comics item whose label or alias is the story's original, English or romaji
    # title (in a few grouped queries: Wikidata slows down one search per title)
    stories_of: dict[tuple[str, str], set[int]] = {}
    for r in ids[~ids["id"].isin(found)].itertuples():
        for text, langs in ((r.native, SEARCH_LANG_TAGS.get(r.country, ("en",))), (r.english, ("en",)),
                            (r.romaji, ("en",))):
            if isinstance(text, str) and text.strip():
                for lang in langs:
                    stories_of.setdefault((text.strip(), lang), set()).add(int(r.id))
    keys = list(stories_of)
    types = " ".join(f"wd:{t}" for t in sorted(COMICS))
    candidates: dict[int, set[str]] = {}
    for k in range(0, len(keys), 100):
        values = " ".join(json.dumps(t, ensure_ascii=False) + f"@{lang}" for t, lang in keys[k:k + 100])
        for b in sparql(f"""SELECT DISTINCT ?item ?name WHERE {{ VALUES ?name {{ {values} }}
              VALUES ?t {{ {types} }} ?item rdfs:label|skos:altLabel ?name ; wdt:P31 ?t . }}"""):
            key = (b["name"]["value"], b["name"].get("xml:lang"))
            for story in stories_of.get(key, ()):
                candidates.setdefault(story, set()).add(entity(b, "item"))
    for story, qs in candidates.items():
        if len(qs) == 1:                        # several comics with that title: left unmatched
            found[story] = (next(iter(qs)), "title")
    df = pd.DataFrame([{"id": i, "item": q, "how": h} for i, (q, h) in found.items()])
    df.to_csv(ITEMS, index=False)
    print(f"   wikidata items: {len(df)}/{len(ids)} ({df['how'].value_counts().to_dict()})", flush=True)
    return df


def fetch_screen_works(items: pd.DataFrame) -> pd.DataFrame:
    """Every work based on the story (P144) or listed as its derivative work (P4969), with its
    types, genres and first release; live_action: a film or series that is not an animation."""
    if LIVE.exists():
        df = pd.read_csv(LIVE)
    else:
        rows, qs = [], items["item"].dropna().unique().tolist()
        for k in range(0, len(qs), 80):
            values = " ".join(f"wd:{q}" for q in qs[k:k + 80])
            for b in sparql(f"""SELECT ?item ?work
              (GROUP_CONCAT(DISTINCT STRAFTER(STR(?t), "entity/"); separator=" ") AS ?types)
              (GROUP_CONCAT(DISTINCT STRAFTER(STR(?g), "entity/"); separator=" ") AS ?genres)
              (MIN(?d) AS ?release) (SAMPLE(?label) AS ?name) WHERE {{
              VALUES ?item {{ {values} }}
              {{ ?work wdt:P144 ?item }} UNION {{ ?item wdt:P4969 ?work }}
              OPTIONAL {{ ?work wdt:P31 ?t }}
              OPTIONAL {{ ?work wdt:P136 ?g }}
              OPTIONAL {{ {{ ?work wdt:P577 ?d }} UNION {{ ?work wdt:P580 ?d }} }}
              OPTIONAL {{ ?work rdfs:label ?label FILTER(LANG(?label) = "en") }}
            }} GROUP BY ?item ?work"""):
                rows.append({"item": entity(b, "item"), "work": entity(b, "work"),
                             "name": b.get("name", {}).get("value"),
                             "types": b.get("types", {}).get("value", ""),
                             "genres": b.get("genres", {}).get("value", ""),
                             "release": (b.get("release", {}).get("value") or "")[:10] or None})
        df = pd.DataFrame(rows, columns=["item", "work", "name", "types", "genres", "release"])
        df.to_csv(LIVE, index=False)
    t = df["types"].fillna("").str.split().map(set)
    g = df["genres"].fillna("").str.split().map(set)
    df["live_action"] = [bool(a & LIVE_TYPES) and not (a | b) & ANIMATED for a, b in zip(t, g)]
    df["animated"] = [bool((a | b) & ANIMATED) for a, b in zip(t, g)]
    return df


def fetch_created(works: list[str]) -> pd.DataFrame:
    """The day each work's Wikidata item was created (its first revision)."""
    have = pd.read_csv(CREATED) if CREATED.exists() else pd.DataFrame(columns=["work", "created"])
    todo = [w for w in dict.fromkeys(works) if w not in set(have["work"])]
    for k, w in enumerate(todo):
        pages = wikidata_api({"action": "query", "prop": "revisions", "titles": w, "rvlimit": 1,
                              "rvdir": "newer", "rvprop": "timestamp"}).get("query", {}).get("pages", {})
        ts = next(iter(pages.values()), {}).get("revisions", [{}])[0].get("timestamp")
        have = pd.concat([have, pd.DataFrame([{"work": w, "created": ts[:10] if ts else None}])])
        have.to_csv(CREATED, index=False)
        print(f"   created: {k + 1}/{len(todo)}", flush=True)
    return have


def live_action_deals(titles: pd.DataFrame, anime: pd.DataFrame, items: pd.DataFrame,
                      works: pd.DataFrame, created: pd.DataFrame) -> tuple[pd.Series, dict[int, str]]:
    """The complement's date of the deal (earliest of the anime's and the live-action works'), and
    the stories left out, with the reason."""
    first_anime = pd.to_datetime(anime.set_index("anime_id")["first_trend"]).to_dict()
    item_of = items.set_index("id")["item"].to_dict()
    made = pd.to_datetime(created.set_index("work")["created"]).to_dict()
    live = works[works["live_action"]].copy()
    release = pd.to_datetime(live["release"], errors="coerce")
    live["public"] = [min([d for d in (made.get(w), r - pd.DateOffset(months=RELEASE_LEAD_MONTHS)
                                       if pd.notna(r) else pd.NaT) if pd.notna(d)], default=pd.NaT)
                      for w, r in zip(live["work"], release)]
    live_dates = live.groupby("item")["public"].agg(list).to_dict()
    animated = set(works.loc[works["animated"], "item"])
    deal, out = {}, {}
    for t in titles.itertuples():
        a = [first_anime.get(i, pd.NaT) for i in json.loads(t.anime_ids)]
        item = item_of.get(t.id)
        la = live_dates.get(item, [])
        if any(pd.isna(d) for d in a + la):
            out[t.id] = "adapted_date_unknown"
        elif a or la:
            deal[t.id] = min(a + la)
        elif item in animated:
            out[t.id] = "animation_not_on_anilist"
        else:
            deal[t.id] = pd.NaT
        deal.setdefault(t.id, pd.NaT)
    return pd.Series(deal, dtype=object), out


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

    # the mainstream: an English Wikipedia page seen before that month (its first month with views),
    # and its views the month before
    df["views_prev"] = np.nan
    df["has_page"] = False
    if VIEWS.exists():
        v = pd.read_csv(VIEWS)
        v["date"] = pd.to_datetime(v["date"]).dt.to_period("M").dt.start_time + pd.DateOffset(months=1)
        v = v.drop_duplicates(["id", "date"])
        first = v[v["value"] > 0].groupby("id")["date"].min()     # month after the first month with views
        df = df.drop(columns="views_prev").merge(v.rename(columns={"value": "views_prev"}), on=["id", "date"],
                                                 how="left")
        df["has_page"] = df["id"].map(first).le(df["date"]).fillna(False).astype(bool)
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
def evaluate(titles: pd.DataFrame, deal: pd.Series, wd: pd.DataFrame, win: dict,
             left_out: dict[int, str] | None = None) -> tuple[pd.DataFrame, dict]:
    """left_out: stories to leave out, with the reason (default: the reference's rule, a film or
    series on Wikidata but no anime on AniList)."""
    df = monthly(titles, win)
    rules = apply_rules(df)
    if left_out is None:
        screens = wd.set_index("id")["screens"].to_dict()
        left_out = {i: "live_action_only" for i in titles["id"]
                    if not is_date(deal.get(i)) and screens.get(i, 0) > 0}
        excluded = {"live_action_only": 0}
    else:
        excluded = {reason: 0 for reason in sorted(set(left_out.values()))}
    excluded |= {"announced_before_watch": 0, "too_little_data": 0}
    rows = []
    for t in titles.itertuples():
        if t.id not in win:
            continue
        d = deal.get(t.id)
        adapted = is_date(d)
        if t.id in left_out:
            excluded[left_out[t.id]] += 1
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
               "start": t.start, "deal": d.date() if adapted else None, "fans_now": t.fans_now,
               "months_watched": int((watch & df["fans"].notna()).sum())}
        for rule in RULES:
            row[f"{rule}_months"] = int((watch & rules[rule]).sum())   # months on alert
            fired = df.loc[watch & rules[rule], "date"]
            first = fired.min() if len(fired) else None
            row[rule] = first.date() if first is not None else None
            if adapted:
                row[f"{rule}_lead"] = round((d - first).days / 30.44, 1) if first is not None else None
        rows.append(row)
    res = pd.DataFrame(rows)
    summary = summarise(res, excluded)
    # "big" in fans, as the live radar can use it: the median of the format over the last 12 months
    recent = df[df["date"] > df["date"].max() - pd.DateOffset(months=12)].dropna(subset=["fans_med"])
    summary["big_threshold_last_12_months"] = {
        FORMAT[c]: int(round(float(v), -2)) for c, v in recent.groupby("country")["fans_med"].median().items()}
    return res, summary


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
    fmt = res["format"].to_numpy()
    boot = rng.integers(0, len(res), size=(n_boot, len(res)))
    live_prec = live_oe = None

    def observed_expected(fired, idx):
        """Adapted stories among those alerted, divided by what chance would give within each format
        (the share of adapted stories differs a lot: about half of the manga, under a tenth of the
        webtoons). Above 1 = the rule picks better than chance inside the formats."""
        f, a, k = fired[idx], y[idx], fmt[idx]
        expected = 0.0
        for g in np.unique(k):
            m = k == g
            expected += f[m].sum() * a[m].mean()
        return (f & a).sum() / expected if expected > 0 else np.nan

    def mantel_haenszel(on, watched, idx):
        """Month by month, within each format: how many times more often the rule fires for a future
        adaptation than for a control (Mantel-Haenszel rate ratio)."""
        num = den = 0.0
        for g in np.unique(fmt[idx]):
            m = fmt[idx] == g
            a, c = y[idx][m], ~y[idx][m]
            t1, t0 = watched[idx][m][a].sum(), watched[idx][m][c].sum()
            if t1 == 0 or t0 == 0:
                continue
            num += on[idx][m][a].sum() * t0 / (t1 + t0)
            den += on[idx][m][c].sum() * t1 / (t1 + t0)
        return num / den if den > 0 else np.nan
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
        # robustness: a rule that fires less often looks more precise per story even if it does not
        # tell the stories apart better. Month by month: how much more often does it fire for a
        # future adaptation than for a control? (1 = no better than chance)
        on = res[f"{rule}_months"].to_numpy(float)
        watched = res["months_watched"].to_numpy(float)

        def lift(idx):
            a, c = y[idx], ~y[idx]
            ra = on[idx][a].sum() / max(watched[idx][a].sum(), 1)
            rc = on[idx][c].sum() / max(watched[idx][c].sum(), 1)
            return ra / rc if rc > 0 else np.nan
        lifts = np.array([lift(b) for b in boot])
        stats["all"]["monthly_lift"] = round(float(lift(np.arange(len(res)))), 2)
        stats["all"]["monthly_lift_ci"] = [round(float(np.nanpercentile(lifts, 2.5)), 2),
                                           round(float(np.nanpercentile(lifts, 97.5)), 2)]
        # the same two measures, within each format (the fair comparison, see observed_expected)
        everyone = np.arange(len(res))
        oe = np.array([observed_expected(fired, b) for b in boot])
        mh = np.array([mantel_haenszel(on, watched, b) for b in boot])
        stats["all"]["vs_chance_within_formats"] = round(float(observed_expected(fired, everyone)), 2)
        stats["all"]["vs_chance_within_formats_ci"] = [round(float(np.nanpercentile(oe, 2.5)), 2),
                                                       round(float(np.nanpercentile(oe, 97.5)), 2)]
        stats["all"]["monthly_lift_within_formats"] = round(float(mantel_haenszel(on, watched, everyone)), 2)
        stats["all"]["monthly_lift_within_formats_ci"] = [round(float(np.nanpercentile(mh, 2.5)), 2),
                                                          round(float(np.nanpercentile(mh, 97.5)), 2)]
        if rule == "live":
            live_oe = oe
        else:
            d = oe - live_oe
            stats["all"]["within_formats_gain_vs_live_ci"] = [round(float(np.nanpercentile(d, 2.5)), 2),
                                                              round(float(np.nanpercentile(d, 97.5)), 2)]
        out["by_rule"][rule] = stats
    return out


def report(summary: dict) -> None:
    print(json.dumps({k: summary[k] for k in ("by_format", "excluded")}, indent=1))
    for rule, s in summary["by_rule"].items():
        a = s["all"]
        print(f"{rule:18} alerts {a['alerts']:4}  adapted seen {a['seen']:3}/{a['adapted']:<3}  false alarms "
              f"{a['false_alarms']:3}/{a['controls']:<3}  precision {a['precision']} {a['precision_ci']}  "
              f"vs live {a.get('gain_vs_live_ci', '')}  lead {a['median_lead_months']}  "
              f"monthly lift {a['monthly_lift']} {a['monthly_lift_ci']}")
        print(f"{'':18} within formats: vs chance {a['vs_chance_within_formats']} "
              f"{a['vs_chance_within_formats_ci']}  gain vs live {a.get('within_formats_gain_vs_live_ci', '')}  "
              f"monthly lift {a['monthly_lift_within_formats']} {a['monthly_lift_within_formats_ci']}  | "
              + "  ".join(f"{f}: {s[f]['seen']}/{s[f]['adapted']} seen, {s[f]['false_alarms']} false"
                          for f in FORMAT.values() if f in s))


def live_action_complement(titles: pd.DataFrame, wd: pd.DataFrame, online: bool) -> None:
    ids = fetch_ids(titles)
    items = fetch_items(ids)
    works = fetch_screen_works(items)
    created = fetch_created(works.loc[works["live_action"], "work"].tolist()) if online else pd.read_csv(CREATED)
    deal, left_out = live_action_deals(titles, pd.read_csv(ANIME), items, works, created)
    win = windows(titles, deal)
    if online:
        fetch_trends(win)                  # adapted stories are watched until their deal
    res, summary = evaluate(titles, deal, wd, win, left_out)
    with_anime = {int(i): bool(json.loads(a)) for i, a in zip(titles["id"], titles["anime_ids"])}
    in_live_action = set(works[works["live_action"]].merge(items, on="item")["id"].astype(int))
    summary["live_action"] = {
        "stories_with_items": int(items["id"].nunique()),
        "items_found_by": {k: int(v) for k, v in items["how"].value_counts().items()},
        "stories_adapted_in_live_action": len(in_live_action),
        "of_which_without_anime": sum(1 for i in in_live_action if not with_anime.get(i, False)),
        "release_lead_months": RELEASE_LEAD_MONTHS}
    res.to_csv(PROCESSED / "bench_large_live_action_results.csv", index=False)
    (PROCESSED / "bench_large_live_action_summary.json").write_text(json.dumps(summary, indent=1),
                                                                     encoding="utf-8")
    print(json.dumps(summary["live_action"], indent=1))
    report(summary)


if __name__ == "__main__":
    titles = select_titles()
    wd = fetch_wikidata(titles)
    online = "--offline" not in sys.argv
    if "--live-action" in sys.argv:
        live_action_complement(titles, wd, online)
        sys.exit()
    if online and "--wikipedia-only" in sys.argv:      # Wikipedia alone (it throttles bursts)
        fetch_wikipedia(wd)
        sys.exit()
    if online:
        wiki = None
        if "--skip-wikipedia" not in sys.argv:
            wiki = threading.Thread(target=fetch_wikipedia, args=(wd,), daemon=True)
            wiki.start()
        anime = fetch_anime_dates(titles)
        win = windows(titles, deal_dates(titles, anime))
        fetch_trends(win)
        if wiki:
            wiki.join()
    anime = pd.read_csv(ANIME)
    deal = deal_dates(titles, anime)
    win = windows(titles, deal)
    res, summary = evaluate(titles, deal, wd, win)
    res.to_csv(PROCESSED / "bench_large_results.csv", index=False)
    (PROCESSED / "bench_large_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    report(summary)
