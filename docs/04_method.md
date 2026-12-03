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

## 10. The large test bench (1 Dec, `scripts/run_bench_large.py`)

**Why.** The first bench has 40 hand-picked stories: one story more or less moves precision by 5
points, so it cannot tell a better rule from luck. The large bench is ten times bigger and chosen
by a fixed rule.

**Who.** The most popular comics on AniList first published in 2018–2022: 200 Japanese manga, 200
Korean webtoons, 80 Chinese manhua. *Adapted*: AniList lists an anime adapted from the story; the
date of the deal is the day AniList's entry for that anime starts its history (AniList adds an
anime when it is announced: for Solo Leveling and Viral Hit this matches the trade-press date to the
day; Lookism's entry only starts at release, 2.5 months late, so an alert must come at least 3
months before that date to count). *Controls*: no anime on AniList and no film or series "based on"
the story on Wikidata, watched 46 months after publication. Stories adapted in live action only are
left out (their date is unknown).

**Rules fixed in advance.** Eight rules, all replayed month by month with only what was known at
the time (AniList's daily history of fans, average score and readers; English Wikipedia views).
Their thresholds were committed before any data was fetched (commit `29213e0`). Three things changed
after that commit, none of them a rule: the Wikipedia page now counts as existing from its first
month with views (the creation-date API refused our requests); a month-by-month check was added
after a dry run on half the data (see below); and the fetch can run AniList and Wikipedia apart.

**The month-by-month check.** Precision per story rewards a rule that simply fires less often: a
rare rule has not yet fired for many controls when the 46 months end. So each rule is also measured
month by month: how many times more often it fires for a future adaptation than for a control
(×1 = no better than chance). A rule only counts as better if both measures agree.

**The format check.** About half of the manga in the bench got an anime, under a tenth of the
webtoons: a rule that fires relatively more for manga gets a better raw precision without sorting
any better. A second dry run showed exactly that (on the full data, "sustained" looks 3.5 points
better overall, and no better inside the formats), so
each rule is compared with chance *inside each format* (adapted stories among those it flags,
divided by what picking at random in each format would give), and month by month within each
format (Mantel–Haenszel rate ratio). These are the fair measures; raw precision is shown for
reference only.

**Results** (467 stories, 113 adapted: manga 97 of 191, webtoons 14 of 196, manhua 2 of 80; left out:
11 adapted in live action only, 2 with too little history). 95 % intervals from resampling the
stories (2,000 draws).

| Rule | Alerts | Adaptations seen in time | Controls alerted | Raw precision | Against chance, within formats | Gain over the live rule | Month by month, within formats | Median lead |
|---|---|---|---|---|---|---|---|---|
| live (the radar's "Act now") | 306 | 76/113 | 230/354 | 25 % | ×1.10 (0.99–1.21) | — | ×1.19 (0.82–1.71) | 29.6 months |
| bench (+30 % in 3 months, twice) | 426 | 101/113 | 325/354 | 24 % | ×0.98 (0.94–1.02) | −0.23 to −0.01 | ×1.30 (1.10–1.53) | 27.4 |
| quality (score ≥ 75) | 138 | 31/113 | 107/354 | 23 % | ×1.11 (0.85–1.35) | −0.21 to +0.21 | ×1.21 (0.66–2.13) | 28.7 |
| engaged (readers now) | 232 | 48/113 | 184/354 | 21 % | ×1.03 (0.87–1.20) | −0.20 to +0.06 | ×1.07 (0.65–1.72) | 28.5 |
| sustained (3 of 4 months) | 184 | 52/113 | 132/354 | 28 % | ×1.15 (0.97–1.32) | −0.09 to +0.19 | ×1.23 (0.76–1.98) | 27.2 |
| **big (bigger half of its format)** | 77 | 25/113 | 52/354 | 32 % | **×1.40 (1.08–1.75)** | 0.00 to +0.63 | **×2.23 (1.04–4.87)** | 24.6 |
| quality + sustained | 96 | 24/113 | 72/354 | 25 % | ×1.14 (0.85–1.43) | −0.24 to +0.30 | ×1.30 (0.64–2.57) | 26.7 |
| no mainstream filter | 310 | 77/113 | 233/354 | 25 % | ×1.08 (0.98–1.19) | −0.05 to +0.01 | ×1.25 (0.87–1.78) | 29.5 |

What it says:

- The live rule finds two thirds of the future adaptations (76 of 113) about **two and a half
  years** before the announcement, but to tell which one will be adapted it is barely better than
  chance within each format (×1.10, interval touching 1). The first bench's conclusion holds on
  ten times more stories: the buzz builds the pool, it does not choose.
- **An acceleration on a community that is already in the bigger half of its format** is the only
  variant better than chance for sure, on both measures (×1.40; ×2.23 month by month). Manga: 21
  of the 30 stories it flags were adapted (70 %, against 51 % for the whole format); webtoons: 4 of
  30 (13 %, against 7 %). It sees only 25 adaptations instead of 76, 24.6 months ahead instead of
29.6, and its gain
  over the live rule is not certain (interval from 0.00). Decision: the live rule stays, and its
  "Act now" alerts that pass this test are flagged **priority** (`priority` in
  `src/radar/watchlist.py`, same flag in the interface). A setting makes it the only "Act now" rule.
  "Big" uses the bench's own yardstick, its median over its last 12 months: 11,600 AniList fans for a
  manga, 12,100 for a webtoon, 4,300 for a manhua (`big_threshold_last_12_months` in
  `data/processed/bench_large_summary.json`). The radar's trending lists are bigger than that, so
  their own median would be the wrong yardstick. Light novels and books were not tested: no flag.
  On 1 December only one "Act now" story passes it: this week's fast risers are small communities.
- A lasting acceleration, the readers' score and the share of active readers add nothing clear.
  "Sustained" stays as an option (off by default).
- The first bench's rule fires for almost everything (101 of 113 adaptations, 325 of 354 controls).

Limits of this bench: the stories are the most popular *today*, which favours those that grew; AniList
only lists anime, so the webtoons (14 adaptations) and manhua (2) are too few to judge, and their
Korean and Chinese live-action series are missing (left out only when Wikidata knows them); an anime
entry can start after the announcement (hence the 3-month margin); controls may still be adapted
later; the mainstream filter is weaker than in the live radar (Wikipedia found through Wikidata only).
Books are not in it: Open Library keeps no history, so they stay on the first bench.

**Complement: films and series in live action (fixed on 2 Dec, before fetching their data).** The
limit above matters most for webtoons, which are mostly adapted as Korean dramas. The complement
counts them and leaves the reference result above untouched:

- *Adapted* also counts a film or a series in live action "based on" the story on Wikidata (P144,
  or listed as the story's derivative work, P4969): a film, television series, web series,
  television programme, television film, miniseries, film project, film series, season or short
  film that is not an animation (no anime or animation type or genre). The exact lists are
  `LIVE_TYPES`, `ANIMATED` and `COMICS` in `scripts/run_bench_large.py`.
- The story's Wikidata item is found by its AniList ID (P8731), else its MyAnimeList ID (P4087),
  else its exact title (original, English or romaji) among comics items; a title that matches
  several comics items stays unmatched. The signals (fans, Wikipedia views) are the reference's:
  only who counts as adapted, and when, changes.
- *Date of the deal* for a live-action adaptation: the day its Wikidata item was created, or 6
  months before its first release if that is earlier (items are often created at the announcement,
  sometimes later). With an anime too, the earliest date counts; the same 3-month margin applies.
- Same stories, same months, same rules and measures. A story adapted with no usable date stays out.

*Results of the complement* (`scripts/run_bench_large.py --live-action`,
`data/processed/bench_large_live_action_summary.json`). Wikidata knows 234 of the 480 stories (225
by their AniList ID, 9 by their title; their MyAnimeList ID adds none). It lists a film or series in
live action for 25 of them, 11 of which have no anime: these are the 11 the reference left out.
476 stories, 124 adapted (manga 104 of 198, webtoons 18 of 199, manhua 2 of 79); left out: 2
adapted in animation unknown to AniList, 2 with too little history.

| Rule | Adaptations seen in time | Against chance, within formats | Month by month, within formats | Median lead |
|---|---|---|---|---|
| live (the radar's "Act now") | 82/124 | ×1.08 (0.97–1.18) | ×1.23 (0.88–1.75) | 28.5 months |
| **big (bigger half of its format)** | 27/124 | **×1.35 (1.05–1.65)** | **×2.35 (1.15–4.98)** | 24.6 |
| sustained (3 of 4 months) | 56/124 | ×1.13 (0.97–1.29) | ×1.28 (0.81–2.01) | 26.5 |
| no mainstream filter | 83/124 | ×1.06 (0.96–1.16) | ×1.29 (0.92–1.82) | 28.0 |

The conclusion holds with live action counted: the live rule builds the pool and barely sorts it;
an acceleration on a big community is still the only variant better than chance for sure. The
complement cannot fix the webtoons' limit: Wikidata does not know half the bench, so Korean dramas
adapted from the webtoons it does not know stay invisible, and 18 adaptations among 199 webtoons
remain too few to judge that format.

## 11. Works already on screen: remake rights (2 Dec, `src/radar/sources/screen.py`)

**Why.** A story can also be bought after a first screen life: a Korean drama remade in France, an
anime made into a live-action series, a foreign film remade locally. The decision is the same: buy
early, before the work is known outside its home country and its remake rights get expensive.

**What the radar follows.**

- *Anime* (AniList, 40 a week, later seasons left out): same signals as the manga (fans gained in
  90 days, AniList activity), with the studio and what the anime is adapted from (AniList's
  "source").
- *Foreign series and films in live action* (Wikidata): from 14 remake markets, one Wikipedia
  language each (Korean, Japanese, Spanish, Italian, German, Turkish, Danish, Swedish, Norwegian,
  Dutch, Polish, Hebrew, Portuguese, Chinese for Taiwan and Hong Kong), first released in the last
  24 months. US, British and French productions are left out (another market), and animation too
  (anime come from AniList). Each week, the works in their Wikipedia's 1,000 most read pages of the
  last two months are kept, the best placed of each country first (5 series and 3 films).
- *Their audience at home*: the monthly views of their page in their own language, added up month
  after month like a number of fans. Acceleration = growth of that total over 3 months (70 %) and
  the work's place in the top 1,000 last month (30 %, comparable from one language to another),
  ranked among the works of its format.
- *The mainstream*: the English Wikipedia page, as for every story (none, or under 6,000 views a
  month = unaware).
- *Already adapted*: a remake or an adaptation in live action is listed on Wikidata ("based on" the
  work, or its "derivative work"). For an anime, its own TV page, its other anime and its "adapted
  into" categories do not count: only a live-action film or series does.
- *Contact*: the production company (Wikidata) or the studio (AniList), the broadcaster, and the
  work it comes from: a series based on a webtoon needs the webtoon's rights too.

**Not tested.** A remake deal has no reliable public date, so these alerts are not checked on the
past: they are a scouting aid, without the priority flag. Wikipedia measures only part of the
audience, in 14 languages; a work popular on a streaming platform abroad may already be known while
its English page is small.

## Known limits

- **Wikipedia and Wikidata refusals**: both slow down clients that call them too often. A story
  Wikipedia never answered for has an unknown mainstream, not an unaware one: it gets no "Act now"
  until a collection checks it (it stays in "Prepare", buying window "notoriety to check";
  `wiki_checked` in `src/radar/watchlist.py`). A source of the enrichment that does not answer
  (Wikidata, MangaUpdates, Open Library) keeps its last answer for that story (`keep_last` in
  `src/radar/enrich.py`).
- **Survivorship bias**: we start from known successes. The control set is there to correct it.
- **Launch effect**: every new book accelerates at launch; breadth and the awareness gap are meant
  to separate real phenomena from ordinary launches.
- **Announcement ≠ option date**: rights are often optioned months before the public announcement
  (Heartstopper was optioned about 18 months before Netflix's order), so the real window is shorter
  than the measured lead time.
- **Platform bias**: public APIs over-represent English-speaking communities.
- **Google Trends** is relative and sampled; values can change slightly between two queries.
