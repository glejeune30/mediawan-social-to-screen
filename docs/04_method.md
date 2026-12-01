# 4. Method: how the radar decides that a story is emerging

## Pipeline

```
collect (APIs, weekly)  ->  match titles across sources  ->  monthly/weekly series per title
      ->  indicators (momentum, breadth, awareness gap)  ->  emergence score  ->  status
      ->  watchlist (web interface, web/)      and          test bench against past deals
```

## 1. Which titles do we track?

- **Seed list** from public rankings (Webtoon, Wattpad, bestseller lists) and award lists.
- **Discovery**: titles cited in Reddit posts and YouTube video titles. Week 2: extract them with
  a named-entity model or an LLM prompt, then match them to a canonical title (fuzzy matching on
  title + author). Matching the same story across sources is the hardest data-cleaning step.

## 2. Indicators (per title, per source)

| Plain-language question | Indicator | Definition |
|---|---|---|
| Is the buzz accelerating? | **Momentum** | mean of the last 3 months ÷ mean of the 6 months before |
| Is it real, not noise? | **Level floor** | the 3-month mean must exceed a minimum (e.g. 1,000 Wikipedia views/month, 2 points of Google Trends, 5 videos/month) |
| Is it spreading? | **Breadth** | share of sources on which the title is accelerating |
| Is the mainstream still unaware? | **Awareness gap** | niche momentum (YouTube, Reddit, rankings) minus mainstream momentum (Google Trends, Wikipedia) |

All indicators only use data available at each date (no look-ahead).

## 3. Alert rule (fixed before looking at results)

A source raises an **alert** for a title when momentum ≥ 2 **and** the level is above its floor,
**two months in a row**. The radar's alert date is the earliest alert across sources.

Two guards against cheating ourselves:
- a monthly point only counts once the month is over (lead time is measured from the end of the
  alert month);
- months before the title was first published are ignored (searches for a homonym).

In the proof of concept (26 Nov), the rule is applied to **Google Trends only**; Wikipedia is used
as the mainstream marker (date of the first page). Results: `data/processed/backtest_results.csv`.

## 4. Emergence score (live watchlist)

`score = 50 × strength + 30 × breadth + 20 × awareness gap` (0-100)

- strength = log2(momentum) capped at ×8, scaled to 0-1
- **Watch** < 40 ≤ **Prepare** < 70 ≤ **Act now**

Weights are a starting point; we will calibrate them on the backtest and the control group.

## 4b. Live watchlist v0 (prototype, sources without API keys)

Built by `scripts/run_watchlist.py`, logic in `src/radar/watchlist.py`.

| Question | Webtoons | Books |
|---|---|---|
| Accelerating? | AniList fans today vs 90 days ago (70 %) + AniList activity now (30 %) | Open Library reader logs, last 24 h vs previous week (z-score, 70 %) + volume in the last 24 h (30 %) |
| Spreading? | Wikipedia page less than 12 months old, or views +25 % vs the previous 6 months | same |
| Mainstream unaware? | No English Wikipedia page, or fewer than about 6,000 views a month (log scale: 100 views = unknown, 1M = mainstream) | same |

- Acceleration is ranked **within each format** (books are compared with books, webtoons with webtoons).
- Score = 60 % acceleration + 25 % unawareness + 15 % spreading.
- Status rules: **Already adapted** (anime relation on AniList, a Wikipedia "adapted into"
  category, or a TV series / film page under the story's own title) › **Act now** (acceleration
  in the top 10 % of its format and mainstream unaware) › **Prepare** (top 40 %) › **Watch**.
- Wikipedia pages are matched by exact title variants ("Title (novel)", "Title (manhwa)"…), then
  by search. A page is accepted only if its title matches (or, for books, it names the same
  author), its short description says it is a novel / manhwa / webtoon (or its TV / film
  adaptation), and, for books with the same title, the year matches.
- Cleaning: books with no reader activity in the last 8 days, titles outside the Latin alphabet
  and books by Open Library's own team are left out.

## 5. Backtest protocol

1. **Positive set**: titles adapted recently, with a public announcement date
   (`data/seeds/backtest_titles.csv`).
2. **Control set** (done 26 Nov, see section 6): titles that buzzed in the same communities but
   were *not* adapted.
3. For each title, compute the first alert before the announcement. Report:
   - **hit rate**: share of adapted titles flagged before the deal;
   - **lead time**: months between alert and deal (median);
   - **false-alarm rate**: share of control titles that were flagged.
4. Google Trends is queried with a window ending at the announcement date, so its 0-100 scale
   only uses information that existed at the time.

## 6. Results of the false-alarm test (26 Nov, `scripts/run_control_test.py`)

Control group chosen *before* looking at any curve: the 8 webtoons from 2018-2022 with the most
AniList fans and the 8 most wanted books from 2019-2022 on Open Library, all with no adaptation
listed on AniList or Wikipedia (titles whose name is ambiguous on Wikipedia left out). Same rule,
window from 12 months before to 46 months after publication (46 = median publication-to-deal
time of the adapted titles).

| | Result |
|---|---|
| Adapted titles flagged before the deal | **3 / 4** |
| Never-adapted titles that still raised an alert (false alarms) | **11 / 12** |
| Of those false alarms, in the first 6 months after publication | 5 |
| "Controls" that a trade-press check showed were in fact optioned | **4** (The Midnight Library, optioned in 2020; Netflix's Twisted series deal, Jan 2025) |
| Twisted series: alert before Netflix's deal | ~34 months before (2 of the 3 books) |
| Precision (alerts followed by a deal / all alerts) | **29 %** |

**Reading:** acceleration in Google searches catches the hits but fires for almost every popular
story. It is a necessary first filter, not a decision rule. Consequences for the radar:
1. rank stories against each other (the live watchlist only flags the top 10 % of each format);
2. require the mainstream gap and, with YouTube and Reddit, spreading across communities;
3. check rights in the trade press: our automatic check (AniList, Wikipedia categories) missed
   4 deals out of 16 titles.

Sources of the checks: `data/seeds/control_checks.csv`. Per-title results:
`data/processed/control_results.csv`.

## 7. Test bench (30 Nov, `scripts/run_bench.py`)

Goal: measure the radar on more than 4 cases before changing its rules, and test the
improvements announced after On the Grill 1 (double confirmation, slow burners, launch effect).

**Titles.**
- **19 adapted stories** (7 webtoons, 12 books), first published 2014 or later, each with the
  date the deal was announced and one trade-press source (`data/seeds/bench_adapted.csv`): the 4
  of the first backtest, plus Sweet Home, Lore Olympus, Lookism, Viral Hit, The Beginning After
  the End, A Court of Thorns and Roses, Six of Crows, The Seven Husbands of Evelyn Hugo, It Ends
  with Us, Where the Crawdads Sing, Mexican Gothic, People We Meet on Vacation, The Housemaid,
  Reminders of Him, Twisted Love.
- **21 controls** never adapted: the 12 of the false-alarm test plus 9 more chosen by the same
  rule (next most popular on AniList and Open Library), each checked in the trade press; 3
  candidates turned out to be optioned and were left out (`data/seeds/control_checks.csv`).

**Signals**, month by month, with only what was known at the time:
AniList fans (AniList keeps a daily history: Solo Leveling had 132 fans in December 2018 and
42,667 in January 2021), Google searches, the creation date and monthly views of the English
Wikipedia page.

**Rules, written before looking at the results:**

| Rule | Adapted seen before the deal | Median lead | Controls that fire too | Precision |
|---|---|---|---|---|
| Google searches double, two months in a row (On the Grill 1) | **16 / 19** | **25 months** | 17 / 21 | 48 % |
| Community accelerates (AniList +30 % in 3 months, or searches) and mainstream unaware (closest to the live radar) | 15 / 19 | 28 months | 19 / 21 | 44 % |
| Double confirmation: two sources within 3 months, mainstream unaware | 3 / 19 | 36 months | 10 / 21 | 23 % |
| Double confirmation + slow burners (12 months of growth) | 14 / 19 | 28 months | 20 / 21 | 41 % |
| *Fire for everything (the bar to beat)* | *19 / 19* | | *21 / 21* | *47 %* |

Also tested, not kept: ignoring the first 3, 6 or 12 months after publication (the "launch
effect"). It loses adaptations faster than false alarms (6 months: 8 / 19 seen, 14 / 21 controls,
precision 36 %): many books were bought within a year of their launch.

**Reading.**
1. The buzz finds the pool early: 16 of 19 adaptations were flagged, a median of about 2 years
   before the deal.
2. It cannot tell which popular story will be bought: every rule fires for most never-adapted
   hits, and none beats the "fire for everything" precision. Acceleration measures popularity,
   not adaptability.
3. Double confirmation through Wikipedia makes things worse: for most adapted books the English
   page appears after the deal (It Ends with Us: page in 2022, deal in 2019).
4. So the live rules are left unchanged, and the radar is presented as what it is: **a tool to
   surface candidates early**. The choice then rests on what buzz does not measure: rights still
   free, genre and format fit with Mediawan's catalogue, reading. For Mediawan, a popular story
   never adapted is not an error: it may be an opportunity.
5. Exploratory, to re-test on a larger bench: community acceleration *and* an existing Wikipedia
   page fired for only 5 titles, 4 of them adapted. Studios may buy what is starting to be
   notable rather than what nobody knows yet.

**What comes next.** Every new source (Reddit, YouTube, TMDB, Letterboxd) is added to the bench
first and kept only if it beats this table. Each collection is now archived
(`data/history/watchlist_<date>.csv`) so the live signals (Open Library has no history) can be
tested in a few weeks. Not kept: an automatic press check with GDELT (it only searches the last
few months and refused about half of the requests).

Outputs: `data/processed/bench_results.csv`, `data/processed/bench_summary.json`, and the Tests
page of the interface.

## 8. Rights and potential: the enrichment (30 Nov, `scripts/run_enrich.py`)

The test bench showed that buzz surfaces candidates but cannot choose between them. The choice
rests on what buzz does not measure, so each collection now adds, from public sources without keys:

| Question | Source | What we keep |
|---|---|---|
| Is it already adapted, or announced? | Wikidata, property "based on" (P144) | films, TV series, anime, announced projects; one found = status "Already adapted" |
| Has a deal been reported? | RSS feeds of Deadline, Variety, The Hollywood Reporter, Anime News Network | headlines naming the story together with deal words (option, rights, series, film…), shown on the story page to check by hand |
| Who can we talk to? | MangaUpdates, Wikidata (P123), Open Library | original and foreign publishers (1 Dec: 130 of the 160 webtoons and manga have an English publisher; an original publisher is known for 213 of the 231 stories) |
| Can it feed several seasons? | Wikidata (series of a book, number of volumes), MangaUpdates (chapters, completed) | shown on the story page; "Prime aux sagas" extension |
| Does it travel? | Open Library editions | languages of the editions; "Potentiel international" extension |

The feeds only keep their latest items, so the headline archive (`data/raw/press_headlines.csv`)
grows with each collection: the press check gets better week after week. First run (30 Nov):
Wikidata confirmed 5 adaptations already flagged by AniList or Wikipedia, no new one; 72 headlines
archived, none naming a story of the radar yet.

None of these enter the base score: they are shown on each story page, used by the team's
follow-up board, and can add points through extensions (off by default).

**Buying window** (interface, `buyingWindow` in `web/js/scoring.js`): a landmark for the team,
not a prediction and not part of the score. Closed (adapted) › deal reported? (trade press) ›
already well known (top 10 % community: 50,000 AniList fans or 1,000 "want to read" on Open
Library, or 30,000 Wikipedia views a month) › too early (acceleration below the "Prepare"
threshold) › open (accelerating, mainstream unaware, no spreading yet) › closing. This week: 37
open, 2 closing, 10 already well known, 46 too early, 10 closed. Like any new source, they
go through the test bench before changing the rules.

## 9. Twins, contact, genres on screen (1 Dec)

**Twins** (`scripts/build_twins.py`). Each story of the radar is compared with the 19 adapted
stories of the bench as they were at their first alert: format (a manga counts as close to a
webtoon), genres (`data/seeds/bench_genres.csv`: AniList for webtoons, labelled by hand for books),
months since publication, Wikipedia page and views, and, for webtoons and manga, the AniList fan
curve over the 2 previous years. Weights: genres 35 %, format 25 %, age 15 %, curve 15 %,
mainstream 10 %. The two closest are shown with their deal and its source.

Tested like the rules, leaving each flagged bench story out and looking at its 3 nearest
neighbours: **57 % right, against 54 % by always answering the majority**; 12 of 17 books, 8 of 18
webtoons (the never-adapted webtoons of the bench are almost all action-fantasy, the adapted ones
are more varied). Twins are therefore shown as a way to explain a story ("it looks like...,
here is what happened to it"), not as a forecast.

**Contact and format** (`web/js/insights.js`): the original publisher (MangaUpdates, Wikidata,
Open Library editions), the English licensees, and a suggested screen format from simple rules
(manga: animation; action-fantasy webtoon: animation; romance or drama webtoon: live-action series;
book saga of 3 volumes or more: multi-season series; standalone thriller: mini-series or film).

**Genres on screen** (`scripts/run_genres.py`): films and series with "based on" (P144) a work
whose genre (P136) is known on Wikidata, released per year since 2018, mapped to the radar's
genres. Ranked into thirds: very adapted, common, still rare. Wikidata genres are incomplete: an
order of magnitude, used by the story page and an optional extension ("Genres rares à l'écran"),
not by the score. First run, 2023–2025 (trend against 2020–2022):

| Level | Genres (films and series released in 2023–2025) |
|---|---|
| Very adapted | comedy 131 (−22 %), thriller & mystery 91 (−43 %), drama 82 (−25 %), horror 63 (−16 %) |
| Common | fantasy 62 (−13 %), romance 60 (−6 %), science fiction 53 (+15 %), adventure 48 (+2 %) |
| Still rare | action 44 (+19 %), young adult 28 (−15 %), historical 24 (0 %), supernatural 17 (+13 %), slice of life 5 |

Part of the falls may come from Wikidata filling in recent works slowly: compare genres with each
other rather than years.

**Confirmed alerts**: an "Act now" story that was already "Act now" at the previous collection.
1 Dec: none yet. Only 46 stories of the 26 Nov collection are still trending, and none of them was
"Act now" both times; the archive (`data/history/`) grows with each collection.

**Coverage**: from 1 December, 100 trending webtoons and 60 trending Japanese manga on AniList,
and more Open Library books per genre: 231 stories (100 webtoons, 60 manga, 71 books), of which
53 are already adapted (36 found through Wikidata) and 22 are "Act now".

## Known limits

- **Survivorship bias**: we start from known successes. The control set is there to correct it.
- **Launch effect**: every new book accelerates at launch; breadth and the awareness gap are meant
  to separate real phenomena from ordinary launches.
- **Announcement ≠ option date**: rights are often optioned months before the public announcement
  (Heartstopper was optioned about 18 months before Netflix's order), so the real window is shorter
  than the measured lead time.
- **Platform bias**: public APIs over-represent English-speaking communities.
- **Google Trends** is relative and sampled; values can change slightly between two queries.
