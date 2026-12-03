"""Live watchlist (v0): link each story to Wikipedia, score it, give it a status.

The three questions of the radar, as computed in v0 (sources without API keys):
  1. Is the buzz accelerating?  community signal, ranked within its format (books / webtoons)
       - webtoons: growth of AniList fans over 90 days (70 %) + AniList activity now (30 %)
       - books:    Open Library reading-log activity, last 24 h versus the previous week (70 %)
                   + volume of that activity (30 %)
  2. Is it spreading?           Wikipedia: page created in the last 12 months, or views growing
                                (+25 % versus the previous 6 months)
  3. Is the mainstream unaware? Wikipedia: no English page = unaware; otherwise, the fewer
                                monthly views the better (log scale; "unaware" below ~6,000 a month)

Status rules (fixed, same for every story):
  Already adapted  an adaptation is listed (AniList anime relation, Wikipedia "adapted into"
                   category, or a South Korean TV series / film page under the webtoon's title)
  Act now          acceleration in the top 10 % of its format AND mainstream still unaware
  Prepare          acceleration in the top 40 % of its format
  Watch            everything else that is tracked
Score (0-100, used to rank): 60 % acceleration + 25 % unawareness + 15 % spreading.
"""
from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd

from radar.config import RAW
from radar.sources import wikipedia

WEBTOON_WORDS = ("manhwa", "webtoon", "web novel", "comic", "manga", "webcomic", "manhua", "light novel")
# the country words that mark a screen adaptation's page ("2024 South Korean television series")
SCREEN_COUNTRY = {"Webtoon": ("south korean",), "Manga": ("japanese",), "Manhua": ("chinese",),
                  "Novel": ("japanese", "south korean", "chinese")}
# what each format is called on its own Wikipedia page, and in the reasons shown to the team
PAGE_HINT = {"Book": "novel", "Manga": "manga", "Manhua": "manhua", "Novel": '"light novel" OR "web novel"',
             "Anime": "anime"}
KIND = {"Book": "books", "Webtoon": "webtoons", "Manga": "mangas", "Manhua": "manhua", "Novel": "light novels",
        "Anime": "anime", "Series": "series", "Film": "films"}
# works already on screen, watched for their remake rights: anime (AniList), foreign series and films
# in live action (src/radar/sources/screen.py). "Already adapted" = a live-action remake is listed.
SCREEN_FORMATS = ("Anime", "Series", "Film")
WIKIDATA_PAGES = ("Series", "Film")   # their English page comes from Wikidata: no title search
SCREEN_WORDS = ("television series", "tv series", "miniseries", "drama", "film")
STATUS_ORDER = ["Act now", "Prepare", "Watch", "Already adapted"]
ACT_NOW, PREPARE = 0.9, 0.6     # acceleration percentiles: top 10 % / top 40 % of the format
# Option, off by default: "Act now" for stories followed on AniList only when they are in the top
# 10 % of their format for fan growth in at least SUSTAIN_MONTHS of the last 4 months. Tested on the
# large test bench (scripts/run_bench_large.py): no clear gain once each format is compared with its
# own base rate, so the one-month rule stays (0 = off). hot_months is still computed and shown.
SUSTAIN_MONTHS = 0
FAN_FLOOR = 1_000
GROWTH_MONTHS = [("growth_90d", "fans_now"), ("growth_m1", "fans_m1"), ("growth_m2", "fans_m2"),
                 ("growth_m3", "fans_m3")]
# "a big community": the median AniList fans of the large test bench's stories over its last 12
# months (data/processed/bench_large_summary.json, big_threshold_last_12_months)
PRIORITY_FANS = {"Manga": 11_600, "Webtoon": 12_100, "Manhua": 4_300}
YEAR = re.compile(r"\b(?:19|20)\d{2}\b")


def is_screen_adaptation(desc: str, title: str, fmt: str) -> bool:
    """A TV series / film page found under the story's own title = it has been adapted.
    Accepted for Korean pages (webtoons) or distinctive titles (3 words or more)."""
    desc = desc or ""
    if not any(w in desc for w in SCREEN_WORDS):
        return False
    if any(w in desc for w in ("novel", "manhwa", "webtoon", "comic", "manga")):
        return False   # the page is about the story itself, not its adaptation
    distinctive = len(re.findall(r"\w+", title or "")) >= 3
    return any(c in desc for c in SCREEN_COUNTRY.get(fmt, ())) or distinctive


def clean_books(df: pd.DataFrame) -> pd.DataFrame:
    """Drop book lines that are not a reader signal for a new story:
    - no reading-log activity at all in the last 8 days,
    - titles not in the Latin alphabet (our scope is English-speaking readers),
    - books written by Open Library's own team (boosted by internal activity, e.g. its programme lead)."""
    book = df["format"] == "Book"
    active = (df["last_24h"].fillna(0) + 7 * df["previous_days_avg"].fillna(0)) > 0
    latin = df["title"].fillna("").map(
        lambda t: sum(c.isascii() for c in t) >= 0.8 * max(len(t), 1))
    staff = df["author"].fillna("").str.contains("Karpeles", case=False)
    return df[~book | (active & latin & ~staff)]


def _clean(t: str) -> str:
    t = re.sub(r"\s*\(.*?\)\s*$", "", t or "").strip().lower().replace("’", "'")
    return re.sub(r"^the\s+", "", t)


def _same_title(page_title: str, story_title: str) -> bool:
    a, b = _clean(page_title), _clean(story_title)
    return len(min(a, b, key=len)) >= 3 and (a.startswith(b) or b.startswith(a))


def _valid(page: dict | None, row) -> bool:
    """Is this Wikipedia page about the story (or about its screen adaptation)?"""
    if not page or page["disambiguation"]:
        return False
    desc = page["description"] or ""
    author = row.author if isinstance(row.author, str) else ""
    surname = author.split(",")[0].split()[-1].lower() if author.strip() else ""
    by_author = bool(surname) and surname in desc
    # same title, or (books) a page of the same author's series, e.g. a redirect to book 1
    same = _same_title(page["title"], row.title)
    if not (same or (row.format == "Book" and by_author)):
        return False
    if is_screen_adaptation(desc, row.title, row.format):
        return True
    if row.format == "Book":
        year = getattr(row, "year", None)
        m = YEAR.search(desc)
        if same and m and pd.notna(year) and abs(int(m.group(0)) - int(year)) > 1:
            return False           # another book with the same title
        if " by " in desc and not by_author:
            return False           # same title, other author
        return "novel" in desc or by_author
    return (any(w in desc for w in WEBTOON_WORDS) or (row.format == "Novel" and "novel" in desc)
            or (row.format == "Anime" and "anime" in desc))


def revalidate(stories: pd.DataFrame) -> pd.DataFrame:
    """Re-check stored matches with the current rules; clear the ones that fail."""
    stories = stories.copy()
    for i, r in stories.iterrows():
        if isinstance(r.wiki_article, str) and r.format not in WIKIDATA_PAGES:
            page = {"title": r.wiki_article, "description": r.get("wiki_description") or "",
                    "disambiguation": False}
            if not _valid(page, r):
                for c in ["wiki_article", "wiki_description", "wiki_views_month",
                          "wiki_momentum", "wiki_page_age_months"]:
                    stories.at[i, c] = np.nan
                stories.at[i, "wiki_adapted"] = False
    return stories


def _variants(row) -> list[str]:
    if row.format == "Book":
        return [f"{row.title} (novel)", row.title, f"{row.title} (book)"]
    if row.format == "Manga":
        out = [f"{row.title} (manga)", row.title]
    elif row.format == "Manhua":
        out = [f"{row.title} (manhua)", f"{row.title} (comic)", row.title]
    elif row.format == "Novel":
        out = [f"{row.title} (novel)", f"{row.title} (web novel)", f"{row.title} (light novel)", row.title]
    elif row.format == "Anime":
        out = [f"{row.title} (anime)", f"{row.title} (TV series)", f"{row.title} (film)", row.title]
    else:
        out = [f"{row.title} (manhwa)", f"{row.title} (webtoon)", f"{row.title} (web novel)", row.title]
    alt = getattr(row, "alt_title", None)
    if isinstance(alt, str) and alt != row.title:
        out.append(alt)   # romanised title, sometimes used as the page name
    return out


MATCHES = RAW / "wikipedia_matches.csv"   # the last answer for each story, to search it only once a week
MATCH_DAYS = 7


def _load_matches() -> pd.DataFrame:
    cols = ["story_id", "wiki_article", "wiki_description", "wiki_adapted", "checked"]
    if MATCHES.exists():
        m = pd.read_csv(MATCHES)
    elif (RAW / "watchlist_raw.csv").exists():   # first run: start from the last collection
        m = pd.read_csv(RAW / "watchlist_raw.csv")
        meta = RAW / "watchlist_raw_meta.json"
        m["checked"] = (json.loads(meta.read_text(encoding="utf-8"))["snapshot"] if meta.exists()
                        else pd.Timestamp.today().date().isoformat())
    else:
        return pd.DataFrame(columns=cols)
    for c in cols:
        if c not in m:
            m[c] = None
    m["checked"] = pd.to_datetime(m["checked"])
    return m[cols].drop_duplicates("story_id", keep="last")


def wiki_checked(stories: pd.DataFrame) -> pd.Series:
    """Was the story looked up on Wikipedia, found or not? Wikipedia sometimes refuses our searches:
    a story it never answered for is not "unknown to the mainstream", only not checked yet. Series
    and films get their page from Wikidata."""
    seen = set(_load_matches()["story_id"])
    page = stories["wiki_article"].notna() if "wiki_article" in stories else False
    return stories["story_id"].isin(seen) | stories["format"].isin(WIKIDATA_PAGES) | page


def resolve_wikipedia(stories: pd.DataFrame, use_cache: bool = False) -> pd.DataFrame:
    """Adds wiki_article and wiki_adapted columns (None / False when no page is found).
    use_cache (live collection): a story searched in the last 7 days is not searched again, and if
    Wikipedia refuses our requests, the last known answer is kept."""
    stories = stories.copy()
    variants = {r.story_id: _variants(r) for r in stories.itertuples()}
    today = pd.Timestamp.today().normalize()
    cache = _load_matches() if use_cache else pd.DataFrame(columns=["story_id", "checked"])
    recent = cache[cache["checked"] >= today - pd.Timedelta(days=MATCH_DAYS)].set_index("story_id")
    # 1. exact title variants, 50 per request
    try:
        info = wikipedia.page_info(sorted({t for v in variants.values() for t in v}))
    except Exception as e:  # noqa: BLE001
        print(f"   Wikipedia refused the title lookup ({e}): keeping the last answers", flush=True)
        info = {}
    found, checked = {}, set()
    for r in stories.itertuples():
        for t in variants[r.story_id]:
            if _valid(info.get(t), r):
                found[r.story_id] = info[t]
                checked.add(r.story_id)
                break
    # 2. stories searched in the last days: their last answer; the others: one full-text search each
    missing = []
    for r in stories.itertuples():
        if r.story_id in found:
            continue
        if r.story_id in recent.index:
            c = recent.loc[r.story_id]
            if isinstance(c["wiki_article"], str) and c["wiki_article"]:
                page = {"title": c["wiki_article"], "description": str(c["wiki_description"] or "")
                        if pd.notna(c["wiki_description"]) else "", "disambiguation": False, "categories": []}
                if _valid(page, r):
                    found[r.story_id] = page
            continue
        missing.append(r)
    print(f"   exact titles: {len(found)} found, searching {len(missing)} more", flush=True)
    skipped = 0
    older = cache.set_index("story_id") if use_cache and len(cache) else None
    for r in missing:
        if wikipedia.refused():   # keep the last answer, however old, rather than none
            skipped += 1
            if older is not None and r.story_id in older.index and isinstance(older.loc[r.story_id, "wiki_article"], str):
                c = older.loc[r.story_id]
                page = {"title": c["wiki_article"], "disambiguation": False, "categories": [],
                        "description": str(c["wiki_description"]) if pd.notna(c["wiki_description"]) else ""}
                if _valid(page, r):
                    found[r.story_id] = page
            continue
        hint = PAGE_HINT.get(r.format, "manhwa OR webtoon")
        try:
            results = wikipedia.search_pages(f'"{r.title}" {hint}')
        except Exception as e:  # noqa: BLE001
            print(f"   search failed for {r.title}: {e}")
            continue
        checked.add(r.story_id)
        for p in results:
            if _valid(p, r):
                found[r.story_id] = p
                break
    if skipped:
        print(f"   Wikipedia refuses searches for now: {skipped} stories wait for the next collection", flush=True)
    # 3. categories of the matched pages only: is an adaptation listed? (last answer if refused)
    try:
        cats = wikipedia.page_info(sorted({p["title"] for p in found.values()}), with_categories=True)
    except Exception as e:  # noqa: BLE001
        print(f"   Wikipedia refused the categories ({e}): keeping the last answers", flush=True)
        cats = None
    stories["wiki_article"] = stories["story_id"].map(lambda s: found[s]["title"] if s in found else None)
    stories["wiki_description"] = stories["story_id"].map(
        lambda s: found[s]["description"] if s in found else None)
    last_adapted = cache.set_index("story_id")["wiki_adapted"].to_dict() if use_cache and len(cache) else {}
    stories["wiki_adapted"] = [
        (any("adapted into" in c.lower() for c in cats.get(a, {}).get("categories", [])) if cats is not None
         else bool(last_adapted.get(s)) if pd.notna(last_adapted.get(s)) else False)
        if isinstance(a, str) else False
        for s, a in zip(stories["story_id"], stories["wiki_article"])]
    if use_cache:
        now = stories[stories["story_id"].isin(checked)][["story_id", "wiki_article", "wiki_description",
                                                           "wiki_adapted"]].assign(checked=today)
        keep = cache[~cache["story_id"].isin(set(now["story_id"]))]
        pd.concat([keep, now], ignore_index=True).to_csv(MATCHES, index=False)
    return stories


def wikipedia_views(articles: list[str], start: str, end: str) -> pd.DataFrame:
    frames = []
    for a in articles:
        try:
            v = wikipedia.monthly_pageviews(a.replace(" ", "_"), start=start, end=end)
        except Exception as e:  # keep going if one article fails
            print(f"   pageviews failed for {a}: {e}")
            continue
        frames.append(v.assign(wiki_article=a))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["date", "value", "wiki_article"])


def wikipedia_metrics(views: pd.DataFrame, last_month: pd.Timestamp) -> pd.DataFrame:
    rows = []
    for a, g in views.groupby("wiki_article"):
        g = g.sort_values("date").set_index("date")["value"]
        full = g.reindex(pd.date_range(end=last_month, periods=9, freq="MS"), fill_value=0)
        recent, past = full.iloc[-3:].mean(), full.iloc[:6].mean()
        rows.append({
            "wiki_article": a,
            "wiki_views_month": int(g.get(last_month, 0)),
            "wiki_momentum": (recent / past) if past > 0 else np.inf,
            "wiki_page_age_months": (last_month.to_period("M") - g.index.min().to_period("M")).n,
        })
    # same columns when no view could be read (Wikipedia refusing, network cut)
    return pd.DataFrame(rows, columns=["wiki_article", "wiki_views_month", "wiki_momentum", "wiki_page_age_months"])


def _k(n: float) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.0f}k"
    return f"{n:.0f}"


def score(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    pct = lambda col: df.groupby("format")[col].rank(pct=True)  # noqa: E731
    # 1. acceleration (accel_signal: webtoons = 90-day fan growth, books = 24 h z-score)
    growth_pct = pct("accel_signal")
    activity_pct = pct("activity_now")
    df["accel"] = np.where(growth_pct.notna(), 0.7 * growth_pct + 0.3 * activity_pct, activity_pct)
    df["accel"] = df.groupby("format")["accel"].rank(pct=True)
    # 2. spreading / 3. unawareness
    # awareness on an absolute log scale: 100 views/month = 0, 10k = 0.5, 1M = 1.
    # No page = fully unaware; any page = some awareness (factor 0.9).
    # => "unaware" (>= 0.5) means: no English page, or fewer than ~6,000 views a month.
    has_page = df["wiki_views_month"].notna()
    awareness = ((np.log10(df["wiki_views_month"].clip(lower=1)) - 2) / 4).clip(0, 1)
    df["unaware"] = np.where(has_page, 0.9 * (1 - awareness), 1.0)
    df["spreading"] = np.where(
        has_page & ((df["wiki_momentum"] >= 1.25) | (df["wiki_page_age_months"] <= 12)), 1.0, 0.0)
    # halves rounded up, like the interface's Math.round (pandas would round 80.5 to 80)
    df["score"] = np.floor(100 * (0.6 * df["accel"] + 0.25 * df["unaware"] + 0.15 * df["spreading"]) + 0.5)
    # 4. does the acceleration last? AniList stories: fan growth over 3 months, measured now and 1,
    # 2 and 3 months ago, ranked within the format (stories with at least 1,000 fans at the time)
    sustained_known = all(g in df for g, _ in GROWTH_MONTHS[1:])
    df["hot_months"] = np.nan
    if sustained_known:
        hot = pd.Series(0, index=df.index)
        for i, (g, f) in enumerate(GROWTH_MONTHS):
            ok = (df["format"] != "Book") & (df[f] >= FAN_FLOOR) & df[g].notna()
            df[f"gpct_{i}"] = df[g].where(ok).groupby(df["format"]).rank(pct=True)
            hot += (df[f"gpct_{i}"] > ACT_NOW).astype(int)
        df["hot_months"] = np.where(df["format"] != "Book", hot, np.nan)
    # status
    desc = df.get("wiki_description", pd.Series(index=df.index, dtype=object)).fillna("")
    titles = df["title"] if "title" in df else pd.Series("", index=df.index)
    screen = df["format"].isin(SCREEN_FORMATS)
    # a TV series or film page under the title, or an "adapted into" category: for a story only (an
    # anime's own page is a TV series, and its categories list its anime films)
    live_action = pd.Series([is_screen_adaptation(d, t, f) for d, t, f
                             in zip(desc, titles, df["format"])], index=df.index) & ~screen
    wiki_adapted = df["wiki_adapted"].fillna(False).astype(bool) & ~screen
    # Wikidata: a film / series / anime "based on" the story exists or is announced (enrich.py); for
    # an anime, only a film or series in live action counts (its source's other anime do not)
    wd_any = (df["wd_adapted"].astype("boolean").fillna(False).astype(bool)
              if "wd_adapted" in df else pd.Series(False, index=df.index))
    wd_live = (df["wd_live_action"].astype("boolean").fillna(False).astype(bool)
               if "wd_live_action" in df else pd.Series(False, index=df.index))
    wd_adapted = np.where(df["format"] == "Anime", wd_live, wd_any)
    adapted = df["adaptation"].notna() | wiki_adapted | live_action | wd_adapted
    # not looked up on Wikipedia yet (it refused our searches): the mainstream is unknown, not
    # unaware, so no "Act now" until the next collection checks it (wiki_checked, set by the caller)
    checked = (df["wiki_checked"].astype(bool) if "wiki_checked" in df else pd.Series(True, index=df.index))
    unaware = (df["unaware"] >= 0.5) & checked
    act = (df["accel"] >= ACT_NOW) & unaware                      # books, and older collections
    if sustained_known and SUSTAIN_MONTHS > 0:
        act = np.where(df["format"] != "Book", (df["hot_months"] >= SUSTAIN_MONTHS) & unaware, act)
    df["status"] = np.select(
        [adapted, act, df["accel"] >= PREPARE],
        ["Already adapted", "Act now", "Prepare"], default="Watch")
    # priority: an "Act now" story whose community is already in the bigger half of its format, as
    # measured on the large test bench (PRIORITY_FANS). There, the only variant better than chance
    # within each format (x1.4, 95 % interval 1.08-1.75), but it sees far fewer adaptations: a flag
    # on top of "Act now", not a new rule. Light novels and books were not tested: no flag.
    df["priority"] = (df["status"] == "Act now") & (df["fans_now"] >= df["format"].map(PRIORITY_FANS))
    wd_text = (df["wd_adaptations"].fillna("Adaptation listed on Wikidata")
               if "wd_adaptations" in df else pd.Series("Adaptation listed on Wikidata", index=df.index))
    if "wd_live_adaptations" in df:     # an anime: only its live-action adaptations
        wd_text = np.where(df["format"] == "Anime", df["wd_live_adaptations"].fillna(wd_text), wd_text)
        wd_text = pd.Series(wd_text, index=df.index)
    df["adaptation"] = np.where(
        df["adaptation"].notna(), df["adaptation"],
        np.where(live_action, "TV series or film (Wikipedia)",
                 np.where(wiki_adapted, "Adaptation listed on Wikipedia",
                          np.where(wd_adapted, "Wikidata: " + wd_text, None))))

    # plain-language signals
    def fan_signal(r):
        if r.format in WIKIDATA_PAGES:
            g = " · new, under 3 months" if pd.isna(r.growth_90d) else f", {r.growth_90d:+.1%} in 3 months"
            return f"{_k(r.fans_now)} views at home in 24 months{g}"
        if r.format != "Book":
            g = " · new, under 90 days" if pd.isna(r.growth_90d) else f", {r.growth_90d:+.1%} in 90 days"
            return f"{_k(r.fans_now)} fans{g}"
        return f"{r.last_24h:.0f} reader logs in 24 h (vs {r.previous_days_avg:.0f}/day)"

    def mainstream(r):
        if pd.isna(r.wiki_views_month):
            return "No Wikipedia page yet"
        arrow = " ↗" if r.spreading else ""
        return f"{_k(r.wiki_views_month)} views/month{arrow}"

    def why(r):
        top = max(1, round((1 - r.accel) * 100))
        kind = KIND.get(r.format, "webtoons")
        if r.format in WIKIDATA_PAGES:
            lang = getattr(r, "native_lang", "")
            if pd.isna(r.growth_90d):
                first = (f"New at home (Wikipedia in '{lang}' under 3 months old), {_k(r.fans_now)} views "
                         f"(top {top}% of tracked {kind})")
            else:
                first = (f"Audience at home (Wikipedia in '{lang}') {r.growth_90d:+.1%} in 3 months, "
                         f"{_k(r.fans_now)} views in 24 months (top {top}% of tracked {kind})")
        elif r.format != "Book":
            if pd.isna(r.growth_90d):
                first = (f"New on AniList (less than 90 days of history), already {_k(r.fans_now)} "
                         f"fans (top {top}% of tracked {kind})")
            else:
                first = (f"AniList fan base {r.growth_90d:+.1%} in 90 days, {_k(r.fans_now)} fans "
                         f"today (top {top}% of tracked {kind})")
            n = getattr(r, "hot_months", np.nan)
            if pd.notna(n) and n >= 1:
                first += (f"; in the top 10% for fan growth {int(n)} of the last 4 months"
                          + (" (the acceleration lasts)" if n >= 3 else ""))
        else:
            first = (f"Open Library readers: {r.last_24h:.0f} logs in the last 24 h against "
                     f"{r.previous_days_avg:.0f} per day the week before (top {top}% of tracked books)")
        if not getattr(r, "wiki_checked", True):
            second = "Not checked on Wikipedia yet (it refused our searches): no 'Act now' before the next collection"
        elif pd.isna(r.wiki_views_month):
            second = "No English Wikipedia page yet: the mainstream has not caught on"
        else:
            trend = (f", up {r.wiki_momentum - 1:.0%} versus the 6 months before"
                     if np.isfinite(r.wiki_momentum) and r.wiki_momentum >= 1.25 else "")
            second = f"Wikipedia: {_k(r.wiki_views_month)} views last month{trend}"
        if isinstance(r.adaptation, str) and r.adaptation:
            third = f"Already adapted: {r.adaptation}"
        elif r.format in SCREEN_FORMATS:
            third = "No live-action remake listed on Wikidata (check the remake rights with the producer)"
        elif r.format != "Book":
            third = "No anime adaptation listed on AniList (check live-action rights)"
        else:
            third = "No adaptation listed on Wikipedia: check rights with the publisher"
        return " | ".join([first, second, third])

    df["fan_signal"] = df.apply(fan_signal, axis=1)
    df["mainstream"] = df.apply(mainstream, axis=1)
    df["why"] = df.apply(why, axis=1)
    df["status_rank"] = df["status"].map({s: i for i, s in enumerate(STATUS_ORDER)})
    return df.sort_values(["status_rank", "score"], ascending=[True, False])
