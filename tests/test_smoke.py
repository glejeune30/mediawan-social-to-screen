"""Smoke tests. Run:  python -m pytest tests  (or: python tests/test_smoke.py)"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.indicators import momentum, source_alerts, first_alert, emergence_score, status  # noqa: E402


def test_momentum_no_lookahead_and_missing_history():
    s = pd.Series([0, 0, 0, 0, 0, 0, 0, 0, 0, 10, 10, 10], dtype=float)
    m = momentum(s)
    assert m.iloc[:8].isna().all()          # not enough history -> NaN, never inf
    assert np.isinf(m.iloc[11])             # from zero to a real level -> new entrant


def test_alert_needs_two_hot_months_and_floor():
    dates = pd.date_range("2020-01-01", periods=14, freq="MS")
    values = [1] * 9 + [5, 6, 8, 9, 10]
    a = source_alerts(pd.DataFrame({"date": dates, "value": values}), "google_trends")
    fa = first_alert(a)
    assert fa is not None and fa >= dates[10]


def test_first_alert_respects_announcement_and_publication():
    dates = pd.date_range("2020-01-01", periods=6, freq="MS")
    a = pd.DataFrame({"date": dates, "alert": [True] * 6})
    # a month only counts once it is over
    assert first_alert(a, before=pd.Timestamp("2020-01-15")) is None
    assert first_alert(a, after="2020-03-10") == pd.Timestamp("2020-03-01")


def test_score_and_status():
    assert status(emergence_score([8.0, 3.0], 1.0, 2, 2)) == "Act now"
    assert status(emergence_score([1.1], None, 0, 3)) == "Watch"


def test_watchlist_status_rules():
    from radar.watchlist import score
    n = 10
    df = pd.DataFrame({
        "story_id": [f"s{i}" for i in range(n)],
        "format": ["Webtoon"] * n,
        "accel_signal": np.linspace(0.0, 0.2, n),          # s9 accelerates most
        "activity_now": np.linspace(1, 10, n),
        "wiki_views_month": [np.nan] * (n - 2) + [500_000, 1_000],
        "wiki_momentum": [np.nan] * (n - 2) + [1.0, 2.0],
        "wiki_page_age_months": [np.nan] * (n - 2) + [40, 5],
        "wiki_adapted": [False] * n,
        "adaptation": [None] * (n - 3) + ["Anime (2026)", None, None],
        "fans_now": [1000] * n, "growth_90d": np.linspace(0.0, 0.2, n),
        "last_24h": [0] * n, "previous_days_avg": [0] * n,
    })
    out = score(df).set_index("story_id")
    assert out.loc["s7", "status"] == "Already adapted"
    assert out.loc["s9", "status"] == "Act now"        # top acceleration, small page (1k views)
    assert out.loc["s8", "status"] == "Prepare"        # accelerating but already well known
    assert out.loc["s0", "status"] == "Watch"
    assert out["score"].between(0, 100).all()


def test_act_now_needs_a_lasting_acceleration():
    """Option (off by default): 'Act now' needs the top 10 % of growth in 3 of the last 4 months; a
    story that only spikes this month stays in 'Prepare'."""
    import radar.watchlist as wlm
    from radar.watchlist import score
    wlm.SUSTAIN_MONTHS = 3
    n = 20
    grow = np.linspace(0.0, 0.19, n)
    df = pd.DataFrame({
        "story_id": [f"s{i}" for i in range(n)], "format": ["Webtoon"] * n,
        "accel_signal": grow, "activity_now": np.linspace(1, 20, n), "growth_90d": grow,
        "fans_now": [5000] * n, "fans_m1": [5000] * n, "fans_m2": [5000] * n, "fans_m3": [5000] * n,
        # s19 tops the growth ranking now only; s18 was on top the 3 previous months
        "growth_m1": grow.copy(), "growth_m2": grow.copy(), "growth_m3": grow.copy(),
        "wiki_views_month": [np.nan] * n, "wiki_momentum": [np.nan] * n,
        "wiki_page_age_months": [np.nan] * n, "wiki_adapted": [False] * n, "adaptation": [None] * n,
        "last_24h": [0] * n, "previous_days_avg": [0] * n})
    for c in ("growth_m1", "growth_m2", "growth_m3"):
        df.loc[19, c] = 0.0                    # s19: a one-month spike
    try:
        out = score(df).set_index("story_id")
    finally:
        wlm.SUSTAIN_MONTHS = 0
    assert out.loc["s19", "hot_months"] == 1 and out.loc["s19", "status"] == "Prepare"
    assert out.loc["s18", "hot_months"] >= 3 and out.loc["s18", "status"] == "Act now"
    assert score(df).set_index("story_id").loc["s19", "status"] == "Act now"   # default: one month is enough


def test_priority_needs_act_now_and_a_big_community():
    """'Priority' = 'Act now' with more fans than half of the format's stories (1,000 fans or more)."""
    from radar.watchlist import score
    n = 10
    df = pd.DataFrame({
        "story_id": [f"s{i}" for i in range(n)], "format": ["Manga"] * n,
        "accel_signal": np.linspace(0.0, 0.2, n), "activity_now": np.linspace(1, 10, n),
        "fans_now": [2000, 3000, 4000, 5000, 6000, 7000, 8000, 9000, 1500, 90000],
        "growth_90d": np.linspace(0.0, 0.2, n), "wiki_views_month": [np.nan] * n,
        "wiki_momentum": [np.nan] * n, "wiki_page_age_months": [np.nan] * n,
        "wiki_adapted": [False] * n, "adaptation": [None] * n, "last_24h": [0] * n, "previous_days_avg": [0] * n})
    out = score(df).set_index("story_id")
    assert out.loc["s9", "status"] == "Act now" and out.loc["s9", "priority"]          # 90,000 fans
    df.loc[9, "fans_now"] = 1200                                                       # now a small community
    out = score(df).set_index("story_id")
    assert out.loc["s9", "status"] == "Act now" and not out.loc["s9", "priority"]
    assert not out.loc[out["status"] != "Act now", "priority"].any()


def test_screen_works_already_adapted_means_a_live_action_remake():
    """Anime, series and films: 'Already adapted' = a remake or adaptation in live action is listed.
    An anime's own TV page, its other anime and its 'adapted into' categories do not count."""
    from radar.watchlist import score
    n = 6
    df = pd.DataFrame({
        "story_id": [f"s{i}" for i in range(n)], "title": ["Some Distinctive Long Title"] * n,
        "format": ["Anime", "Anime", "Anime", "Series", "Series", "Film"],
        "accel_signal": np.linspace(0.0, 0.2, n), "activity_now": np.linspace(0.1, 0.9, n),
        "fans_now": [90000] * n, "growth_90d": np.linspace(0.0, 0.2, n), "wiki_views_month": [np.nan] * n,
        "wiki_momentum": [np.nan] * n, "wiki_page_age_months": [np.nan] * n,
        "wiki_description": ["2024 Japanese anime television series"] * 3 + [None] * 3,
        "wiki_adapted": [True, False, False, False, False, False],
        "wd_adapted": [True, True, False, False, True, False],
        "wd_live_action": [False, True, False, False, False, False],
        "adaptation": [None, None, None, "Remake or adaptation: X (2026)", None, None],
        "last_24h": [0] * n, "previous_days_avg": [0] * n})
    out = score(df).set_index("story_id")
    adapted = out["status"] == "Already adapted"
    assert not adapted["s0"]          # its own TV page, an anime film "adapted into" and another anime
    assert adapted["s1"]              # a live-action film based on it
    assert not adapted["s2"]
    assert adapted["s3"] and adapted["s4"] and not adapted["s5"]     # a remake listed, by screen.py or enrich
    assert not out["priority"].any()   # not tested on the bench: no priority flag


def test_no_act_now_before_wikipedia_answers():
    """A story Wikipedia never answered for (searches refused) has an unknown mainstream, not an
    unaware one: no 'Act now' until a collection checks it; it stays in 'Prepare'."""
    from radar.watchlist import score
    n = 10
    df = pd.DataFrame({
        "story_id": [f"s{i}" for i in range(n)], "format": ["Manga"] * n,
        "accel_signal": np.linspace(0.0, 0.2, n), "activity_now": np.linspace(1, 10, n),
        "fans_now": [5000] * n, "growth_90d": np.linspace(0.0, 0.2, n), "wiki_views_month": [np.nan] * n,
        "wiki_momentum": [np.nan] * n, "wiki_page_age_months": [np.nan] * n, "wiki_adapted": [False] * n,
        "adaptation": [None] * n, "last_24h": [0] * n, "previous_days_avg": [0] * n,
        "wiki_checked": [True] * 9 + [False]})
    out = score(df).set_index("story_id")
    assert out.loc["s9", "status"] == "Prepare"
    df["wiki_checked"] = True
    assert score(df).set_index("story_id").loc["s9", "status"] == "Act now"


def test_screen_audience_adds_views_up_like_fans():
    """Series and films: 'fans' = views of the page at home added up over 24 months; growth over 3
    months; a page with no views 3 months ago is new (no growth)."""
    from radar.sources import screen, wikipedia
    last = pd.Timestamp("2026-11-01")
    months = pd.date_range(last - pd.DateOffset(months=23), last, freq="MS")
    views = {"Old": [100] * 24, "New": [0] * 22 + [500, 1500]}
    real = wikipedia.monthly_pageviews
    wikipedia.monthly_pageviews = lambda a, start, end, project: pd.DataFrame({"date": months, "value": views[a]})
    try:
        works = pd.DataFrame({"item": ["Q1", "Q2"], "native": ["Old", "New"], "lang": ["ko", "ko"]})
        sig, curves = screen.audience(works, last)
    finally:
        wikipedia.monthly_pageviews = real
    old, new = sig.set_index("item").loc["Q1"], sig.set_index("item").loc["Q2"]
    assert old["fans_now"] == 2400 and abs(old["growth_90d"] - (2400 / 2100 - 1)) < 1e-9
    assert new["fans_now"] == 2000 and np.isnan(new["growth_90d"])
    assert old["views_month"] == 100 and len(curves[curves["item"] == "Q2"]) == 2


def test_live_action_complement_dates():
    """The bench complement: the earliest public date of an anime or a live-action work counts; a
    live-action work is public when its Wikidata item is created, or 6 months before its release."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import run_bench_large as bl
    titles = pd.DataFrame({"id": [1, 2, 3, 4], "anime_ids": ["[10]", "[]", "[]", "[]"]})
    anime = pd.DataFrame({"anime_id": [10], "first_trend": ["2022-05-01"]})
    items = pd.DataFrame({"id": [1, 2, 3], "item": ["Q1", "Q2", "Q3"], "how": ["anilist"] * 3})
    works = pd.DataFrame({"item": ["Q1", "Q2", "Q3"], "work": ["W1", "W2", "W3"], "name": ["a", "b", "c"],
                          "types": ["Q11424", "Q5398426", "Q63952888"], "genres": ["", "", ""],
                          "release": ["2023-01-01", "2024-03-01", "2021-01-01"]})
    t = works["types"].str.split().map(set)
    works["live_action"] = [bool(a & bl.LIVE_TYPES) and not a & bl.ANIMATED for a in t]
    works["animated"] = [bool(a & bl.ANIMATED) for a in t]
    created = pd.DataFrame({"work": ["W1", "W2"], "created": ["2022-01-15", "2024-01-10"]})
    deal, out = bl.live_action_deals(titles, anime, items, works, created)
    assert deal[1] == pd.Timestamp("2022-01-15")        # the film's item, before the anime's entry
    assert deal[2] == pd.Timestamp("2023-09-01")        # 6 months before release, before the item
    assert out == {3: "animation_not_on_anilist"} and pd.isna(deal[4])


def test_bench_double_confirmation_needs_two_sources():
    """The bench's 'double' rule fires only when two sources light up within 3 months, while the
    mainstream still ignores the story; 'community' fires on one source."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import run_bench
    n = 8
    df = pd.DataFrame({"date": pd.date_range("2020-01-01", periods=n, freq="MS"),
                       "al_alert": [False] * n, "gt_alert": [False] * n, "wiki_rising": [False] * n,
                       "gt_slow": [False] * n, "al_slow": [False] * n, "unaware": [True] * n})
    df.loc[2, "al_alert"] = True              # fans accelerate in March
    df.loc[4, "wiki_rising"] = True           # a Wikipedia page appears in May (within 3 months)
    rules = run_bench.apply_rules(df)
    assert rules["community"].tolist().index(True) == 2
    assert rules["double"].tolist().index(True) == 4
    df["unaware"] = False                     # the mainstream already knows it: no alert at all
    assert not run_bench.apply_rules(df)["double"].any()


def test_press_matches_need_title_and_deal_words():
    """A headline counts only if it names the story AND talks about rights or adaptation;
    short one-word titles are skipped (too many false matches)."""
    from radar.enrich import press_matches
    press = pd.DataFrame({
        "date": ["2026-11-30"] * 3, "outlet": ["Deadline"] * 3, "link": ["a", "b", "c"],
        "title": ["Netflix options 'King of Greed' for a series", "King of Greed tops the charts",
                  "Verity film rights sold"],
        "summary": ["", "", ""]})
    stories = pd.DataFrame({"story_id": ["s1", "s2"], "title": ["King of Greed", "Verity"]})
    m = press_matches(stories, press)
    assert m["story_id"].tolist() == ["s1"] and int(m["press_hits"].iloc[0]) == 1


def test_twins_prefer_same_format_genres_and_age():
    """A romance book a year old is closer to another young romance book than to an old action webtoon."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_twins as bt
    me = {"format": "Book", "genres": {"romance"}, "age": 12, "has_page": False, "views": 0, "traj": None}
    book = {"format": "Book", "genres": {"romance", "young adult"}, "age": 18, "has_page": False, "views": 0, "traj": None}
    web = {"format": "Webtoon", "genres": {"action", "fantasy"}, "age": 60, "has_page": True, "views": 20000, "traj": None}
    s_book, why = bt.similarity(me, book)
    s_web, _ = bt.similarity(me, web)
    assert s_book > s_web and "même format" in why


def test_new_formats_wikipedia_matching():
    """Manhua and web novels: their own page is recognised, and so is the page of their adaptation."""
    from types import SimpleNamespace
    from radar.watchlist import _valid, is_screen_adaptation
    novel = SimpleNamespace(title="Omniscient Reader", author="Sing Shong", format="Novel", year=2018)
    assert _valid({"title": "Omniscient Reader", "description": "south korean web novel",
                   "disambiguation": False}, novel)
    assert is_screen_adaptation("2024 chinese television series", "Tian Guan", "Manhua")
    assert not is_screen_adaptation("chinese manhua series", "Tian Guan", "Manhua")
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_twins as bt
    assert bt.format_closeness("Manhua", "Webtoon") == 0.7 and bt.format_closeness("Novel", "Book") == 0.7
    assert bt.format_closeness("Book", "Manga") == 0.0


def test_wikipedia_cache_keeps_last_answer_when_refused():
    """When Wikipedia refuses our requests, a story keeps its last known page instead of losing it."""
    import tempfile
    import radar.watchlist as wlm
    from radar.sources import wikipedia as wp
    saved = (wlm.MATCHES, wp.page_info, wp.search_pages)
    wlm.MATCHES = Path(tempfile.mkdtemp()) / "matches.csv"
    pd.DataFrame({"story_id": ["s1"], "wiki_article": ["Omniscient Reader"],
                  "wiki_description": ["south korean web novel"], "wiki_adapted": [False],
                  "checked": [pd.Timestamp.today().date().isoformat()]}).to_csv(wlm.MATCHES, index=False)

    def refuse(*args, **kwargs):
        raise RuntimeError("429 Too Many Requests")
    wp.page_info = wp.search_pages = refuse
    try:
        stories = pd.DataFrame({"story_id": ["s1", "s2"], "title": ["Omniscient Reader", "A New Story"],
                                "author": ["Sing Shong", "Someone"], "format": ["Novel", "Novel"],
                                "year": [2018, 2025]})
        out = wlm.resolve_wikipedia(stories, use_cache=True).set_index("story_id")
    finally:
        wlm.MATCHES, wp.page_info, wp.search_pages = saved
    assert out.loc["s1", "wiki_article"] == "Omniscient Reader"
    assert pd.isna(out.loc["s2", "wiki_article"])


def test_large_bench_rules():
    """The large bench's variants only ever narrow the live rule, except 'sustained' and 'no_filter'."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import run_bench_large as bl
    df = pd.DataFrame({
        "hot": [True, True, True, False], "unaware": [True, True, False, True],
        "score": [80, 60, 90, 90], "reading_share": [0.6, 0.6, 0.6, 0.6], "read_med": [0.5] * 4,
        "hot_count": [3, 1, 3, 3], "hot_abs2": [False] * 4, "fans": [5000] * 4, "fans_med": [4000] * 4})
    r = bl.apply_rules(df)
    assert r["live"].tolist() == [True, True, False, False]
    assert r["quality"].tolist() == [True, False, False, False]           # score 60 < 75
    assert r["sustained"].tolist() == [True, False, False, True]          # 3 hot months of the last 4
    assert r["no_filter"].tolist() == [True, True, True, False]
    for rule in ("quality", "engaged", "big"):
        assert not (r[rule] & ~r["live"]).any()


def test_web_server_serves_interface():
    """server.py serves the interface (JS as JavaScript, or browsers refuse the modules) and its data."""
    import json
    import threading
    import urllib.request
    from http.server import ThreadingHTTPServer

    sys.path.insert(0, str(ROOT))
    import server

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        def get(path):
            with urllib.request.urlopen(base + path, timeout=10) as r:
                return r.headers.get("Content-Type", ""), r.read()
        assert get("/")[0].startswith("text/html")
        for js in ["/js/main.js", "/js/scoring.js", "/js/extensions/index.js"]:
            assert get(js)[0].startswith("text/javascript"), js
        assert json.loads(get("/api/status")[1])["running"] is False
        assert isinstance(json.loads(get("/api/suivi")[1]), dict)
        if (ROOT / "web" / "data" / "radar.json").exists():
            data = json.loads(get("/data/radar.json")[1])
            assert data["stories"] and all("py" in s and "s" in s for s in data["stories"])
    finally:
        httpd.shutdown()


def test_streamlit_app_runs():
    if not (ROOT / "data" / "processed" / "backtest_results.csv").exists():
        return
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=60).run()
    assert not at.exception


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
