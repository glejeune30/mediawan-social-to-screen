"""AniList GraphQL API (public, no key needed, about 30 requests per minute).

Role in the radar: live *community* signal for webtoons (manhwa), manga, manhua and web novels.
- `popularity` = number of AniList users who put the series on their list (a fan community).
- AniList keeps a daily snapshot of it, so we can compare today with 30, 60, 90, 180 days ago.
- `relations` tell us whether an anime adaptation is already listed (= rights probably gone).

We only read public, aggregate data about series. No user data is collected.
"""
from __future__ import annotations

import html
import re
import time

import pandas as pd
import requests

from radar.config import USER_AGENT

ENDPOINT = "https://graphql.anilist.co"
PAUSE = 2.2  # seconds between calls, to stay under the public rate limit

LIST_QUERY = """
query ($page: Int, $perPage: Int, $type: MediaType, $country: CountryCode, $formats: [MediaFormat]) {
  Page(page: $page, perPage: $perPage) {
    media(type: $type, countryOfOrigin: $country, format_in: $formats, isAdult: false, sort: TRENDING_DESC) {
      id
      format
      countryOfOrigin
      title { romaji english native }
      siteUrl
      status
      startDate { year month }
      chapters
      source(version: 3)
      description(asHtml: false)
      genres
      popularity
      favourites
      trending
      averageScore
      stats { statusDistribution { status amount } }
      coverImage { large }
      studios(isMain: true) { nodes { name } }
      staff(perPage: 3, sort: RELEVANCE) { edges { role node { name { full } } } }
      relations { edges { relationType node { type format status startDate { year } } } }
    }
  }
}
"""
# what an anime is adapted from (AniList's "source"), in the words of the interface
ANIME_SOURCE = {"ORIGINAL": "Original", "MANGA": "Manga", "LIGHT_NOVEL": "Light novel", "WEB_NOVEL": "Web novel",
                "NOVEL": "Novel", "VIDEO_GAME": "Video game", "WEBTOON": "Webtoon", "VISUAL_NOVEL": "Visual novel",
                "GAME": "Game", "DOUJINSHI": "Doujinshi", "ANIME": "Anime", "MULTIMEDIA_PROJECT": "Multimedia project",
                "PICTURE_BOOK": "Picture book", "COMIC": "Comic", "LIVE_ACTION": "Live action", "OTHER": "Other"}

TRENDS_QUERY = """
query ($ids: [Int], $gt: Int, $lt: Int, $page: Int) {
  Page(page: $page, perPage: 50) {
    pageInfo { hasNextPage }
    mediaTrends(mediaId_in: $ids, date_greater: $gt, date_lesser: $lt, sort: DATE) {
      mediaId
      date
      popularity
    }
  }
}
"""


def _post(query: str, variables: dict, retries: int = 4) -> dict:
    for attempt in range(retries):
        try:
            r = requests.post(ENDPOINT, json={"query": query, "variables": variables},
                              headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                              timeout=40)
        except requests.ConnectionError:   # a short network cut: wait and try again
            if attempt == retries - 1:
                raise
            time.sleep(15 * (attempt + 1))
            continue
        if r.status_code == 429:
            time.sleep(int(r.headers.get("Retry-After", 30)) + 1)
            continue
        r.raise_for_status()
        time.sleep(PAUSE)
        data = r.json()
        if "errors" in data:
            raise RuntimeError(data["errors"])
        return data["data"]
    raise RuntimeError("AniList rate limit: try again in a minute")


def _authors(media: dict) -> str:
    names = []
    for e in media.get("staff", {}).get("edges", []):
        role = (e.get("role") or "").lower()
        if "story" in role or "original" in role or "art" in role:
            n = e["node"]["name"]["full"]
            if n and n not in names:
                names.append(n)
    return ", ".join(names[:2])


def _adaptation(media: dict) -> str | None:
    """Text describing an anime adaptation listed on AniList, or None."""
    found = []
    for e in media.get("relations", {}).get("edges", []):
        node = e["node"]
        if node.get("type") == "ANIME":
            year = (node.get("startDate") or {}).get("year")
            if node.get("status") == "NOT_YET_RELEASED":
                found.append(f"Anime announced{f' ({year})' if year else ''}")
            else:
                found.append(f"Anime{f' ({year})' if year else ''}")
    return found[0] if found else None


def _clean_text(text: str | None, limit: int = 600) -> str | None:
    """Plain text from an AniList description: no tags, no source notes, at most `limit` characters."""
    if not text:
        return None
    t = html.unescape(re.sub(r"<[^>]+>", " ", text))          # tags out first, then &mdash; -> —
    t = re.sub(r"\(Source:[^)]*\)", "", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= limit else t[:limit].rsplit(" ", 1)[0] + "…"


def trending_webtoons(n: int = 60, country: str | None = "KR", formats=("MANGA",),
                      media_type: str = "MANGA") -> pd.DataFrame:
    """The n series with the most activity right now on AniList (non-adult).
    country: "KR" for webtoons (manhwa), "JP" for manga, "CN" for manhua, None for all.
    formats: ("MANGA",) for comics, ("NOVEL",) for light novels and web novels; with
    media_type="ANIME", ("TV", "ONA", "MOVIE") for anime series and films."""
    anime = media_type == "ANIME"
    rows, page = [], 1
    while len(rows) < n:
        # always 50 per page: AniList pages are numbered for a fixed page size
        variables = {"page": page, "perPage": 50, "type": media_type, "formats": list(formats)}
        if country:   # AniList reads an explicit null as "no country": leave the filter out instead
            variables["country"] = country
        data = _post(LIST_QUERY, variables)
        media = data["Page"]["media"]
        if not media:
            break
        for m in media:
            reading = {s["status"]: s["amount"] for s in ((m.get("stats") or {}).get("statusDistribution") or [])}
            studios = [s["name"] for s in ((m.get("studios") or {}).get("nodes") or []) if s.get("name")]
            rows.append({
                "source_id": m["id"],
                "title": m["title"]["english"] or m["title"]["romaji"],
                "alt_title": m["title"]["romaji"],
                "native_title": m["title"].get("native"),
                "author": _authors(m),
                "year": (m.get("startDate") or {}).get("year"),
                "genres": ", ".join(m.get("genres") or []),
                "cover_url": (m.get("coverImage") or {}).get("large"),
                "source_url": m["siteUrl"],
                "publication_status": (m.get("status") or "").replace("_", " ").capitalize(),
                "fans_now": m["popularity"],
                "favourites": m["favourites"],
                "trending": m["trending"],
                "avg_score": m.get("averageScore"),             # 0-100, readers' average rating
                "reading_now": reading.get("CURRENT"),           # fans reading (or watching) it now
                "country": m.get("countryOfOrigin"),
                # an anime's own relations are its sequels: its live-action remakes come from Wikidata
                "adaptation": None if anime else _adaptation(m),
                "start_month": (m.get("startDate") or {}).get("month"),
                "synopsis": _clean_text(m.get("description")),
                "studio": ", ".join(studios[:2]) or None,
                "based_on": ANIME_SOURCE.get(m.get("source") or "", None) if anime else None,
                "media_format": m.get("format"),
                # a later season of an anime already listed (it has a prequel): one entry per series
                "sequel": anime and any(e.get("relationType") == "PREQUEL" and e["node"].get("type") == "ANIME"
                                        for e in (m.get("relations") or {}).get("edges", [])),
            })
        page += 1
    # the ranking can move between two pages: keep one line per series
    return pd.DataFrame(rows).drop_duplicates("source_id").head(n).reset_index(drop=True)


def popularity_history(ids: list[int], days_ago=(30, 60, 90, 180)) -> pd.DataFrame:
    """Number of fans (AniList popularity) for each series, `d` days ago."""
    now = int(time.time())
    rows = []
    for d in days_ago:
        centre = now - d * 86400
        for i in range(0, len(ids), 25):
            batch, page = ids[i:i + 25], 1
            while True:
                data = _post(TRENDS_QUERY, {"ids": batch, "gt": centre - 86400,
                                            "lt": centre + 86400, "page": page})
                for t in data["Page"]["mediaTrends"]:
                    rows.append({"source_id": t["mediaId"], "days_ago": d,
                                 "date": pd.to_datetime(t["date"], unit="s").normalize(),
                                 "fans": t["popularity"]})
                if not data["Page"]["pageInfo"]["hasNextPage"]:
                    break
                page += 1
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    # one value per series and horizon (closest record)
    return df.sort_values("date").groupby(["source_id", "days_ago"], as_index=False).last()
