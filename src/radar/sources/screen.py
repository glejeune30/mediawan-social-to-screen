"""Foreign series and films rising at home: the radar's candidates for remake rights.

No API key, three public sources:
  - Wikidata: films and series in live action from a remake market (Korea, Japan, Spain and Latin
    America, Italy, Germany, Turkey, the Nordic countries, the Low Countries, Poland, Israel,
    Brazil, Taiwan and Hong Kong), first released in the last 24 months, with their article on the
    Wikipedia of the country's language and their English article.
  - Wikimedia's monthly top 1,000 articles of each of these Wikipedias (last 2 months): a work in
    it is talked about at home. The best placed of each country are kept (PER_MARKET).
  - Their audience at home: monthly views of the original-language article, added up month after
    month like a number of fans (fans_now = views over the last 24 months).
Then, for the works kept: poster, production companies, broadcaster, director, genres, the work
they are based on, and the remakes or adaptations already listed (= already adapted).

US, British and French productions are left out: Mediawan already sees them, and their remake
rights are another market. Animation is left out here: anime come from AniList.
"""
from __future__ import annotations

import time
import urllib.parse

import numpy as np
import pandas as pd
import requests

from radar.config import USER_AGENT
from radar.sources import wikipedia

# Wikipedia language -> the countries of origin it stands for (Wikidata item -> code)
MARKETS = {
    "ko": {"Q884": "KR"},
    "ja": {"Q17": "JP"},
    "es": {"Q29": "ES", "Q96": "MX", "Q414": "AR", "Q739": "CO", "Q298": "CL"},
    "it": {"Q38": "IT"},
    "de": {"Q183": "DE", "Q40": "AT"},
    "tr": {"Q43": "TR"},
    "da": {"Q35": "DK"},
    "sv": {"Q34": "SE"},
    "no": {"Q20": "NO"},
    "nl": {"Q55": "NL", "Q31": "BE"},
    "pl": {"Q36": "PL"},
    "he": {"Q801": "IL"},
    "pt": {"Q155": "BR", "Q45": "PT"},
    "zh": {"Q865": "TW", "Q8646": "HK"},
}
SERIES_TYPES = ("Q5398426", "Q526877", "Q1259759")       # television series, web series, miniseries
FILM_TYPES = ("Q11424", "Q506240")                        # film, television film
ANIMATED = ("Q63952888", "Q20650540", "Q581714", "Q202866", "Q117467246", "Q117467240", "Q113687694",
            "Q220898", "Q113671041", "Q1047299", "Q29982285", "Q29168811")   # ... animated feature film
ANIMATION_GENRES = ("Q1107", "Q11425", "Q581714")        # anime, animation, animated series
NOT_FROM = ("Q30", "Q145", "Q142")                        # United States, United Kingdom, France
PER_MARKET = {"Series": 5, "Film": 3}                     # kept per country language, best placed first
RECENT_MONTHS = 24
SPARQL = "https://query.wikidata.org/sparql"


def _sparql(query: str) -> list[dict]:
    for attempt in range(4):
        try:
            r = requests.get(SPARQL, params={"query": query, "format": "json"},
                             headers={"User-Agent": USER_AGENT}, timeout=(10, 120))
        except requests.ConnectionError:
            time.sleep(15 * (attempt + 1))
            continue
        if r.ok:
            time.sleep(1)
            return r.json()["results"]["bindings"]
        time.sleep(20 * (attempt + 1))
    raise RuntimeError("Wikidata does not answer: try the collection again later")


def _q(binding: dict, key: str) -> str | None:
    v = binding.get(key, {}).get("value")
    return v.rsplit("/", 1)[-1] if v else None


def _v(binding: dict, key: str) -> str | None:
    return binding.get(key, {}).get("value") or None


def recent_works(lang: str, since: pd.Timestamp) -> pd.DataFrame:
    """Films and series in live action of the language's countries, first released since `since`."""
    countries = " ".join(f"wd:{q}" for q in MARKETS[lang])
    types = " ".join(f"wd:{t}" for t in SERIES_TYPES + FILM_TYPES)
    query = f"""SELECT ?item ?native (SAMPLE(?en) AS ?enT) (SAMPLE(?label) AS ?enL) (MIN(?d) AS ?date)
      (GROUP_CONCAT(DISTINCT STRAFTER(STR(?type), "entity/"); separator=" ") AS ?types)
      (GROUP_CONCAT(DISTINCT STRAFTER(STR(?c), "entity/"); separator=" ") AS ?countries) WHERE {{
      VALUES ?home {{ {countries} }}
      VALUES ?type {{ {types} }}
      ?item wdt:P31 ?type ; wdt:P495 ?home ; wdt:P495 ?c .
      {{ ?item wdt:P580 ?d }} UNION {{ ?item wdt:P577 ?d }}
      FILTER(?d >= "{since.date().isoformat()}T00:00:00Z"^^xsd:dateTime)
      FILTER NOT EXISTS {{ ?item wdt:P577|wdt:P580 ?old . FILTER(?old < "{since.date().isoformat()}T00:00:00Z"^^xsd:dateTime) }}
      ?a schema:about ?item ; schema:isPartOf <https://{lang}.wikipedia.org/> ; schema:name ?native .
      OPTIONAL {{ ?e schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> ; schema:name ?en . }}
      OPTIONAL {{ ?item rdfs:label ?label FILTER(LANG(?label) = "en") }}
      FILTER NOT EXISTS {{ ?item wdt:P31 ?an . VALUES ?an {{ {" ".join(f"wd:{t}" for t in ANIMATED)} }} }}
      FILTER NOT EXISTS {{ ?item wdt:P136 ?g . VALUES ?g {{ {" ".join(f"wd:{t}" for t in ANIMATION_GENRES)} }} }}
    }} GROUP BY ?item ?native"""
    rows = []
    for b in _sparql(query):
        countries = set((_v(b, "countries") or "").split())
        if countries & set(NOT_FROM):
            continue
        types = set((_v(b, "types") or "").split())
        home = next((MARKETS[lang][c] for c in MARKETS[lang] if c in countries), None)
        rows.append({"item": _q(b, "item"), "native": _v(b, "native"), "english": _v(b, "enT"),
                     "label": _v(b, "enL"), "date": (_v(b, "date") or "")[:10] or None, "lang": lang,
                     "country": home, "format": "Series" if types & set(SERIES_TYPES) else "Film"})
    return pd.DataFrame(rows, columns=["item", "native", "english", "label", "date", "lang", "country", "format"])


TOP_PAUSE = 8          # seconds between two top-1,000 lists: Wikimedia refuses them in bursts


def top_at_home(lang: str, months: list[pd.Timestamp]) -> pd.DataFrame:
    """Best rank and views of each article in the language's monthly top 1,000 (last months)."""
    frames = []
    for m in months:
        t = None
        for wait in (0, 90):          # refused: try once more after a pause
            time.sleep(wait or TOP_PAUSE)
            try:
                t = wikipedia.top_articles(f"{lang}.wikipedia", m.year, m.month)
                break
            except Exception as e:  # noqa: BLE001
                err = e
        if t is None:
            print(f"   top articles {lang} {m:%Y-%m} unavailable ({err})", flush=True)
            continue
        frames.append(t.assign(month=m))
    if not frames:
        return pd.DataFrame(columns=["native", "best_rank", "views_last", "rank_last"])
    t = pd.concat(frames, ignore_index=True)
    last = t[t["month"] == max(months)].set_index("article")
    out = t.groupby("article").agg(best_rank=("rank", "min")).reset_index().rename(columns={"article": "native"})
    out["views_last"] = out["native"].map(last["views"])
    out["rank_last"] = out["native"].map(last["rank"])
    return out


def candidates(today: pd.Timestamp | None = None) -> pd.DataFrame:
    """The works kept this week: in the top 1,000 at home, the best placed of each country."""
    today = (today or pd.Timestamp.today()).normalize()
    last = (today.to_period("M") - 1).start_time
    months = [last - pd.DateOffset(months=k) for k in (1, 0)]       # the last two complete months
    since = today - pd.DateOffset(months=RECENT_MONTHS)
    kept = []
    for lang in MARKETS:
        try:
            works = recent_works(lang, since)
        except Exception as e:  # noqa: BLE001  (one country missing this week, not the whole list)
            print(f"   {lang}: Wikidata unavailable ({e})", flush=True)
            continue
        top = top_at_home(lang, months)
        hits = works.merge(top, on="native")
        for fmt, n in PER_MARKET.items():
            kept.append(hits[hits["format"] == fmt].sort_values("best_rank").head(n))
        print(f"   {lang}: {len(works)} recent films and series, {len(hits)} in the top 1,000", flush=True)
    out = pd.concat(kept, ignore_index=True).drop_duplicates("item")
    return out.reset_index(drop=True)


def details(items: list[str]) -> pd.DataFrame:
    """Poster, production companies, broadcaster, director, genres, source work and remakes."""
    values = " ".join(f"wd:{q}" for q in items)
    props = {
        "image": "OPTIONAL { ?item wdt:P3383|wdt:P18 ?x . }",
        "company": "OPTIONAL { ?item wdt:P272 ?o . ?o rdfs:label ?x FILTER(LANG(?x) = \"en\") }",
        "network": "OPTIONAL { ?item wdt:P449 ?o . ?o rdfs:label ?x FILTER(LANG(?x) = \"en\") }",
        "director": "OPTIONAL { ?item wdt:P57 ?o . ?o rdfs:label ?x FILTER(LANG(?x) = \"en\") }",
        "writer": "OPTIONAL { ?item wdt:P58 ?o . ?o rdfs:label ?x FILTER(LANG(?x) = \"en\") }",
        "genre": "OPTIONAL { ?item wdt:P136 ?o . ?o rdfs:label ?x FILTER(LANG(?x) = \"en\") }",
        "based_on": "OPTIONAL { ?item wdt:P144 ?o . ?o rdfs:label ?x FILTER(LANG(?x) = \"en\") }",
        # a film or series made from it: a remake, a foreign version or an adaptation (P144 or P4969)
        "remake": """OPTIONAL { { ?o wdt:P144 ?item } UNION { ?item wdt:P4969 ?o }
                     ?o wdt:P31 ?t . VALUES ?t { """ + " ".join(f"wd:{t}" for t in SERIES_TYPES + FILM_TYPES)
                  + """ } ?o rdfs:label ?l FILTER(LANG(?l) = "en")
                     OPTIONAL { ?o wdt:P577|wdt:P580 ?y . }
                     BIND(IF(BOUND(?y), CONCAT(?l, " (", STR(YEAR(?y)), ")"), ?l) AS ?x) }""",
    }
    out = pd.DataFrame({"item": items})
    for name, clause in props.items():
        query = f"""SELECT ?item (GROUP_CONCAT(DISTINCT ?x; separator="|") AS ?v) WHERE {{
          VALUES ?item {{ {values} }} {clause} }} GROUP BY ?item"""
        got = {_q(b, "item"): _v(b, "v") for b in _sparql(query)}
        out[name] = out["item"].map(got)
    return out


def _commons(file_url) -> str | None:
    """A Commons image as a 300-pixel thumbnail URL."""
    if not isinstance(file_url, str) or not file_url:
        return None
    name = urllib.parse.unquote(file_url.split("|")[0].rsplit("/", 1)[-1])
    return f"https://commons.wikimedia.org/wiki/Special:FilePath/{urllib.parse.quote(name)}?width=300"


def audience(works: pd.DataFrame, last_month: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Monthly views at home (original-language article, 24 months), added up like fans.
    Returns the signals per work and the monthly series (cumulated views) for the charts."""
    start = (last_month - pd.DateOffset(months=RECENT_MONTHS - 1)).strftime("%Y-%m-%d")
    end = (last_month + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d")
    months = pd.date_range(start, last_month, freq="MS")
    rows, series = [], []
    for w in works.itertuples():
        try:
            v = wikipedia.monthly_pageviews(w.native.replace(" ", "_"), start=start, end=end,
                                            project=f"{w.lang}.wikipedia")
        except Exception as e:  # noqa: BLE001
            print(f"   views at home failed for {w.native}: {e}", flush=True)
            continue
        monthly = (v.assign(date=pd.to_datetime(v["date"]).dt.to_period("M").dt.start_time)
                   .groupby("date")["value"].sum().reindex(months, fill_value=0)) if len(v) else \
            pd.Series(0, index=months)
        cum = monthly.cumsum()
        fans = {k: float(cum.iloc[-1 - k]) for k in range(7)}       # 0 = last month, k = k months before

        def growth(a: int, b: int) -> float:
            return fans[a] / fans[b] - 1 if fans[b] > 0 else np.nan
        rows.append({"item": w.item, "fans_now": fans[0], "views_month": float(monthly.iloc[-1]),
                     "growth_90d": growth(0, 3), "fans_m1": fans[1], "fans_m2": fans[2], "fans_m3": fans[3],
                     "growth_m1": growth(1, 4), "growth_m2": growth(2, 5), "growth_m3": growth(3, 6)})
        series += [{"item": w.item, "x": d.date().isoformat(), "value": float(c)} for d, c in cum.items() if c > 0]
    return pd.DataFrame(rows), pd.DataFrame(series, columns=["item", "x", "value"])


def summaries(articles: dict[str, str]) -> dict[str, str]:
    """English Wikipedia's short summary of each work (item -> text), when it has an English page."""
    out = {}
    for item, title in articles.items():
        try:
            r = wikipedia._get("https://en.wikipedia.org/api/rest_v1/page/summary/"
                               + urllib.parse.quote(title.replace(" ", "_"), safe=""))
            if r.ok:
                text = (r.json().get("extract") or "").strip()
                if text:
                    out[item] = text if len(text) <= 600 else text[:600].rsplit(" ", 1)[0] + "…"
        except Exception:  # noqa: BLE001
            continue
    return out


def trending_screen(today: pd.Timestamp | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """This week's foreign series and films, in the watchlist's columns, and their audience curves."""
    today = (today or pd.Timestamp.today()).normalize()
    last_month = (today.to_period("M") - 1).start_time
    works = candidates(today)
    if works.empty:
        return pd.DataFrame(), pd.DataFrame()
    info = details(works["item"].tolist())
    aud, curves = audience(works, last_month)
    works = works.merge(info, on="item", how="left").merge(aud, on="item", how="inner")
    syn = summaries({r.item: r.english for r in works.itertuples() if isinstance(r.english, str)})

    def first(text, n=2):
        return ", ".join([t for t in str(text).split("|") if t][:n]) if isinstance(text, str) else None
    df = pd.DataFrame({
        "source_id": works["item"],
        "story_id": "wd-" + works["item"],
        "format": works["format"],
        # its English Wikipedia title (without "(2026 film)"), else its English label, else the original
        "title": works["english"].str.replace(r"\s*\([^)]*\)$", "", regex=True)
                 .fillna(works["label"]).fillna(works["native"]),
        "alt_title": works["native"],
        "native_title": works["native"],
        "author": works["director"].map(first).fillna(works["writer"].map(first)),
        "year": pd.to_datetime(works["date"], errors="coerce").dt.year,
        "start_month": pd.to_datetime(works["date"], errors="coerce").dt.month,
        "genres": works["genre"].map(lambda g: first(g, 3)),
        "cover_url": works["image"].map(_commons),
        "source_url": [f"https://{lg}.wikipedia.org/wiki/{urllib.parse.quote(n.replace(' ', '_'))}"
                       for lg, n in zip(works["lang"], works["native"])],
        "country": works["country"],
        "native_lang": works["lang"],
        "studio": works["company"].map(first).fillna(works["network"].map(first)),
        "network": works["network"].map(first),
        "based_on": works["based_on"].map(first),
        "adaptation": works["remake"].map(lambda t: "Remake or adaptation: " + first(t) if isinstance(t, str) else None),
        "wiki_article": works["english"],
        "wiki_adapted": False,
        "fans_now": works["fans_now"],
        "trending": works["views_month"],
        "growth_90d": works["growth_90d"],
        **{f"fans_m{m}": works[f"fans_m{m}"] for m in (1, 2, 3)},
        **{f"growth_m{m}": works[f"growth_m{m}"] for m in (1, 2, 3)},
        # volume: the place in the top 1,000 at home last month (comparable across languages)
        "top_rank": works["rank_last"],
        "synopsis": works["item"].map(syn),
    })
    df["accel_signal"] = df["growth_90d"]
    df["activity_now"] = (1001 - df["top_rank"].fillna(1001)) / 1000
    curves["story_id"] = "wd-" + curves["item"]
    return df.reset_index(drop=True), curves
