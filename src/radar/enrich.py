"""Enrichment: what the buzz does not tell. Rights, series potential, international reach.

All sources are public and need no key:
  - Wikidata         works "based on" the story (property P144): film, TV series, anime... ->
                     an adaptation exists or is announced; also the series a book belongs to
  - MangaUpdates     (webtoons) English licence and publishers, completed or not, chapters
  - Open Library     (books) number of languages the book has been translated into
  - Trade press RSS  Deadline, Variety, The Hollywood Reporter, Anime News Network: today's
                     headlines, archived at each collection (the feeds only keep the latest
                     items, so the archive grows run after run) and matched with our titles

Output: one line per story (data/raw/enrich.csv) and the headline archive
(data/raw/press_headlines.csv).
"""
from __future__ import annotations

import json
import re
import time
from email.utils import parsedate_to_datetime
from html import unescape

import pandas as pd
import requests

from radar.config import RAW, USER_AGENT

HEADERS = {"User-Agent": USER_AGENT}
ENRICH = RAW / "enrich.csv"
PRESS = RAW / "press_headlines.csv"
SYNOPSES = RAW / "synopses.csv"     # publishers' and fans' text: local only (see .gitignore)

# Wikidata types of works that count as a screen adaptation (an announced project counts too)
SCREEN = ("film", "television series", "television program", "web series", "anime",
          "miniseries", "drama", "animated series")
NOT_SCREEN = ("video game", "comic", "manga", "manhwa", "webtoon", "novel", "audio", "stage",
              "musical", "book", "light novel", "soundtrack", "album", "song")

FEEDS = {
    "Deadline": "https://deadline.com/feed/",
    "Variety": "https://variety.com/feed/",
    "The Hollywood Reporter": "https://www.hollywoodreporter.com/feed/",
    "Anime News Network": "https://www.animenewsnetwork.com/news/rss.xml",
}
DEAL_WORDS = re.compile(r"\b(option|optioned|options|rights|adapt|adaptation|adapting|series|film|"
                        r"movie|anime|develop|developing|greenlit|greenlight|order|orders|ordered|"
                        r"drama|feature|remake|remakes|remaking)\b", re.I)
# a live-action adaptation (for an anime, the only kind that counts as "already adapted")
ANIMATED_WORDS = ("anime", "animated", "animation", "original video", "original net")
COMICS_AND_NOVELS = ("Webtoon", "Manga", "Manhua", "Novel")   # the formats MangaUpdates knows


def _get(url: str, **kw) -> requests.Response:
    for attempt in range(4):
        try:
            r = requests.get(url, headers=HEADERS, timeout=(10, 60), **kw)
        except requests.ConnectionError:   # a short network cut: wait and try again
            if attempt == 3:
                raise
            time.sleep(15 * (attempt + 1))
            continue
        if r.status_code not in (429, 503):
            return r
        time.sleep(10 * (attempt + 1))
    return r


# ---- Wikidata ---------------------------------------------------------------------------------
SPARQL = "https://query.wikidata.org/sparql"


def wikidata(articles: dict[str, str]) -> pd.DataFrame:
    """articles: story_id -> English Wikipedia article. Returns adaptations and series.
    The stories Wikidata did not answer for are listed in the result's attrs["failed"]."""
    rows = {}
    failed: set[str] = set()
    # 1. the Wikidata item of each article, 50 titles per query (Wikidata's query service: its API
    # refuses bursts). An anime and its manga can share one article: an article -> its stories.
    stories_of: dict[str, list[str]] = {}
    for sid, a in articles.items():
        stories_of.setdefault(a.replace("_", " "), []).append(sid)
    titles = list(stories_of)
    qid: dict[str, list[str]] = {}
    for i in range(0, len(titles), 50):
        batch = titles[i:i + 50]
        values = " ".join(json.dumps(t, ensure_ascii=False) + "@en" for t in batch)
        r = _get(SPARQL, params={"format": "json", "query": f"""SELECT ?item ?name WHERE {{ VALUES ?name {{ {values} }}
              ?a schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> ; schema:name ?name . }}"""})
        if not r.ok:          # Wikidata refusing for now: these stories keep their last answer
            print(f"   wikidata: {len(batch)} pages skipped ({r.status_code})", flush=True)
            failed |= {s for t in batch for s in stories_of[t]}
            continue
        for b in r.json()["results"]["bindings"]:
            item = b["item"]["value"].split("/")[-1]
            qid.setdefault(item, []).extend(stories_of.get(b["name"]["value"], []))
        time.sleep(1)
    # 2. works based on them, and the series they belong to
    qs = list(qid)
    for i in range(0, len(qs), 40):
        values = " ".join(f"wd:{q}" for q in qs[i:i + 40])
        q = f"""SELECT ?work ?adapt ?adaptLabel ?typeLabel ?series ?seriesLabel ?pubLabel
                       (COUNT(DISTINCT ?part) AS ?parts) WHERE {{
          VALUES ?work {{ {values} }}
          OPTIONAL {{ ?adapt wdt:P144 ?work . ?adapt wdt:P31 ?type . }}
          OPTIONAL {{ ?work wdt:P179 ?series . OPTIONAL {{ ?part wdt:P179 ?series . }} }}
          OPTIONAL {{ ?work wdt:P123 ?pub . }}
          SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
        }} GROUP BY ?work ?adapt ?adaptLabel ?typeLabel ?series ?seriesLabel ?pubLabel"""
        r = _get(SPARQL, params={"query": q, "format": "json"})
        if not r.ok:
            print(f"   wikidata: adaptations of {len(qs[i:i + 40])} works skipped ({r.status_code})", flush=True)
            failed |= {s for w in qs[i:i + 40] for s in qid[w]}
            continue
        for b in r.json()["results"]["bindings"]:
            item = b["work"]["value"].split("/")[-1]
            for sid in qid.get(item, []):
                row = rows.setdefault(sid, {"story_id": sid, "wd_item": item, "publishers": set(),
                                            "adaptations": {}, "wd_series": None, "wd_series_parts": None})
                pub = b.get("pubLabel", {}).get("value")
                if pub and not re.fullmatch(r"Q\d+", pub):
                    row["publishers"].add(pub)
                t = b.get("typeLabel", {}).get("value", "").lower()
                if "adapt" in b and t and any(w in t for w in SCREEN) and not any(w in t for w in NOT_SCREEN):
                    label = b.get("adaptLabel", {}).get("value") or "?"
                    # one entry per work (an anime and a live-action film can share a title), all its types
                    row["adaptations"].setdefault(b["adapt"]["value"], (label, set()))[1].add(t)
                if "series" in b:
                    label = b.get("seriesLabel", {}).get("value")
                    row["wd_series"] = None if re.fullmatch(r"Q\d+", label or "") else label   # unnamed
                    row["wd_series_parts"] = int(b.get("parts", {}).get("value", 0)) or None
        time.sleep(2)
    out = []
    for r in rows.values():
        ad = [(label, sorted(types, key=len)) for label, types in r.pop("adaptations").values()]
        live = [(label, types) for label, types in ad
                if not any(w in t for t in types for w in ANIMATED_WORDS)]
        r["wd_adapted"] = bool(ad)
        r["wd_adaptations"] = " | ".join(f"{k} ({v[0]})" for k, v in ad[:4]) or None
        r["wd_live_action"] = bool(live)
        r["wd_live_adaptations"] = " | ".join(f"{k} ({v[0]})" for k, v in live[:4]) or None
        r["wd_publishers"] = ", ".join(sorted(r.pop("publishers"))) or None
        out.append(r)
    df = pd.DataFrame(out, columns=WD_COLS)
    df.attrs["failed"] = failed
    return df


WD_COLS = ["story_id", "wd_item", "wd_series", "wd_series_parts", "wd_adapted", "wd_adaptations",
           "wd_live_action", "wd_live_adaptations", "wd_publishers"]
MU_COLS = ["story_id", "mu_url", "mu_licensed_en", "mu_en_publishers", "mu_original_publishers",
           "mu_foreign_publishers", "mu_completed", "mu_chapters", "mu_anime"]
OL_COLS = ["story_id", "ol_editions", "ol_languages", "ol_publishers"]


def keep_last(new: pd.DataFrame, old: pd.DataFrame | None, cols: list[str]) -> pd.DataFrame:
    """A source that did not answer for a story this time (network cut, refusal): its last known
    answer for that story, rather than nothing. The failed stories are in new.attrs["failed"]."""
    failed = new.attrs.get("failed", set())
    if old is None or not failed:
        return new
    known = [c for c in cols if c in old.columns and c != "story_id"]
    last = old[old["story_id"].isin(failed)][["story_id"] + known].dropna(how="all", subset=known)
    print(f"   {len(failed)} stories without an answer, {len(last)} keep their last one", flush=True)
    return pd.concat([new[~new["story_id"].isin(set(last["story_id"]))], last], ignore_index=True)[cols]


# ---- MangaUpdates (webtoons) ------------------------------------------------------------------
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def mangaupdates(webtoons: pd.DataFrame) -> pd.DataFrame:
    rows, failed = [], set()
    for r in webtoons.itertuples():
        try:
            res = requests.post("https://api.mangaupdates.com/v1/series/search", headers=HEADERS,
                                json={"search": r.title, "perpage": 5}, timeout=40).json().get("results", [])
        except Exception as e:  # noqa: BLE001
            print(f"   mangaupdates: {r.title}: {type(e).__name__}")
            failed.add(r.story_id)
            continue
        best = None
        # a web novel and its webtoon often share a title: match the right kind of work
        kinds = ("Novel",) if getattr(r, "format", "") == "Novel" else ("Manhwa", "Manhua", "Manga", "OEL")
        for x in res:
            rec = x["record"]
            names = [rec.get("title", ""), x.get("hit_title", "")]   # hit_title: the name that matched
            if rec.get("type") in kinds and any(
                    isinstance(n, str) and _norm(n) == _norm(r.title) for n in names):
                best = rec
                break
        time.sleep(1.0)
        if best is None:
            continue
        try:
            d = requests.get(f"https://api.mangaupdates.com/v1/series/{best['series_id']}",
                             headers=HEADERS, timeout=40).json()
        except Exception as e:  # noqa: BLE001
            print(f"   mangaupdates: {r.title}: {type(e).__name__}")
            failed.add(r.story_id)
            continue
        pubs = d.get("publishers") or []
        english = sorted({p["publisher_name"] for p in pubs if p.get("type") == "English"})
        original = sorted({p["publisher_name"] for p in pubs if p.get("type") == "Original"})
        foreign = {p["publisher_name"] for p in pubs if p.get("type") not in ("Original", None)}
        rows.append({
            "story_id": r.story_id, "mu_url": d.get("url"),
            "mu_licensed_en": bool(d.get("licensed")), "mu_en_publishers": ", ".join(english) or None,
            "mu_original_publishers": ", ".join(original) or None,
            "mu_foreign_publishers": len(foreign),
            "mu_completed": bool(d.get("completed")),
            "mu_chapters": pd.to_numeric(d.get("latest_chapter"), errors="coerce"),
            "mu_anime": bool(d.get("anime") and (d["anime"].get("start") or d["anime"].get("end"))),
        })
        time.sleep(1.0)
    df = pd.DataFrame(rows, columns=MU_COLS)
    df.attrs["failed"] = failed
    return df


# ---- Open Library (books) ---------------------------------------------------------------------
def translations(books: pd.DataFrame) -> pd.DataFrame:
    rows, failed = [], set()
    for r in books.itertuples():
        work = str(r.story_id).replace("ol-", "")
        try:   # one quick try per book: a slow answer is skipped, not waited for
            js = requests.get(f"https://openlibrary.org/works/{work}/editions.json", params={"limit": 200},
                              headers=HEADERS, timeout=(10, 25)).json()
        except Exception:  # noqa: BLE001
            print(f"   open library: no answer for {r.title}", flush=True)
            failed.add(r.story_id)
            continue
        entries = js.get("entries", [])
        langs = {lang["key"] for e in entries for lang in e.get("languages", []) or []}
        # the publishers of the editions, most frequent first (who to ask for the rights)
        pubs = pd.Series([p.strip() for e in entries for p in (e.get("publishers") or []) if p.strip()])
        top = pubs.value_counts().head(3).index.tolist() if len(pubs) else []
        rows.append({"story_id": r.story_id, "ol_editions": js.get("size", len(entries)),
                     "ol_languages": len(langs), "ol_publishers": ", ".join(top) or None})
        time.sleep(0.6)
    df = pd.DataFrame(rows, columns=OL_COLS)
    df.attrs["failed"] = failed
    return df


def book_synopses(books: pd.DataFrame) -> pd.DataFrame:
    """Description of each book on Open Library (kept locally: publishers' text)."""
    rows = []
    for r in books.itertuples():
        work = str(r.story_id).replace("ol-", "")
        try:
            js = requests.get(f"https://openlibrary.org/works/{work}.json", headers=HEADERS, timeout=(10, 25)).json()
        except Exception:  # noqa: BLE001
            continue
        d = js.get("description")
        d = d.get("value") if isinstance(d, dict) else d
        if isinstance(d, str) and d.strip():
            t = re.sub(r"\s+", " ", re.sub(r"\[.*?\]\(.*?\)|-{3,}.*", "", d, flags=re.S)).strip()
            rows.append({"story_id": r.story_id, "synopsis": t if len(t) <= 600 else t[:600].rsplit(" ", 1)[0] + "…"})
        time.sleep(0.4)
    return pd.DataFrame(rows, columns=["story_id", "synopsis"])


# ---- trade press ------------------------------------------------------------------------------
def collect_press() -> pd.DataFrame:
    """Today's headlines from the trade press, added to the archive (one line per article)."""
    rows = []
    for outlet, url in FEEDS.items():
        try:
            xml = _get(url).text
        except Exception as e:  # noqa: BLE001
            print(f"   press: {outlet} unavailable ({e})")
            continue
        for item in re.findall(r"<item\b.*?</item>", xml, re.S):
            def tag(name):
                m = re.search(rf"<{name}\b[^>]*>(.*?)</{name}>", item, re.S)
                if not m:
                    return ""
                txt = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", m.group(1), flags=re.S)
                return unescape(re.sub(r"<[^>]+>", " ", txt)).strip()
            try:
                date = parsedate_to_datetime(tag("pubDate")).date().isoformat()
            except Exception:  # noqa: BLE001
                date = None
            rows.append({"date": date, "outlet": outlet, "title": tag("title"),
                         "summary": re.sub(r"\s+", " ", tag("description"))[:400], "link": tag("link")})
    new = pd.DataFrame(rows, columns=["date", "outlet", "title", "summary", "link"])
    old = pd.read_csv(PRESS) if PRESS.exists() else new.iloc[0:0]
    allp = pd.concat([old, new], ignore_index=True).drop_duplicates("link", keep="first")
    allp.to_csv(PRESS, index=False)
    print(f"   press: {len(new)} headlines today, {len(allp)} in the archive", flush=True)
    return allp


def press_matches(stories: pd.DataFrame, press: pd.DataFrame) -> pd.DataFrame:
    """Headlines that name a story AND talk about rights / adaptation. Short or common titles
    (one word under 8 letters) are skipped: too many false matches."""
    rows = []
    text = (press["title"].fillna("") + " " + press["summary"].fillna("")).tolist()
    for r in stories.itertuples():
        t = str(r.title).strip()
        if len(t.split()) < 2 and len(t) < 8:
            continue
        pat = re.compile(rf"(?<!\w){re.escape(t)}(?!\w)", re.I)   # whole title, quotes allowed
        hits = [i for i, s in enumerate(text) if pat.search(s) and DEAL_WORDS.search(s)]
        if hits:
            h = press.iloc[hits].sort_values("date", ascending=False)
            rows.append({"story_id": r.story_id, "press_hits": len(h),
                         "press_items": json.dumps(h[["date", "outlet", "title", "link"]].head(3)
                                                   .to_dict("records"), ensure_ascii=False)})
    return pd.DataFrame(rows, columns=["story_id", "press_hits", "press_items"])


# ---- all together -----------------------------------------------------------------------------
def enrich(stories: pd.DataFrame) -> pd.DataFrame:
    stories = stories.drop_duplicates("story_id")
    # the last enrichment: a source that does not answer this time keeps its last answers
    old = pd.read_csv(ENRICH) if ENRICH.exists() else None
    arts = {r.story_id: r.wiki_article for r in stories.itertuples() if isinstance(r.wiki_article, str)}
    print(f"   wikidata: {len(arts)} stories with a Wikipedia page", flush=True)
    wd = keep_last(wikidata(arts), old, WD_COLS)
    web = stories[stories["format"].isin(COMICS_AND_NOVELS)]
    print(f"   mangaupdates: {len(web)} webtoons, manga, manhua and light novels", flush=True)
    mu = keep_last(mangaupdates(web), old, MU_COLS)
    books = stories[stories["format"] == "Book"]
    print(f"   open library: translations and publishers of {len(books)} books", flush=True)
    tr = keep_last(translations(books), old, OL_COLS)
    press = press_matches(stories, collect_press())
    out = stories[["story_id"]].copy()
    for part in (wd, mu, tr, press):
        out = out.merge(part, on="story_id", how="left")
    out.to_csv(ENRICH, index=False)
    # synopses of the books, added to those of AniList (local file, not in the repository)
    syn = SYNOPSES
    old = pd.read_csv(syn) if syn.exists() else pd.DataFrame(columns=["story_id", "synopsis"])
    new = book_synopses(books[~books["story_id"].isin(set(old["story_id"]))])
    pd.concat([old, new]).drop_duplicates("story_id", keep="last").to_csv(syn, index=False)
    print(f"   enrichment: {int(out['wd_adapted'].fillna(False).astype(bool).sum())} adaptations found "
          f"on Wikidata, {int(out['mu_licensed_en'].fillna(False).astype(bool).sum())} series "
          f"licensed in English, {int(out['press_hits'].notna().sum())} stories in the press", flush=True)
    return out


def merge_enrichment(stories: pd.DataFrame) -> pd.DataFrame:
    """Adds the enrichment columns (if a collection has produced them)."""
    if not ENRICH.exists():
        return stories
    e = pd.read_csv(ENRICH).drop_duplicates("story_id")
    return stories.drop(columns=[c for c in e.columns if c != "story_id" and c in stories],
                        errors="ignore").merge(e, on="story_id", how="left")
