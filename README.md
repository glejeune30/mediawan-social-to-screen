# From Social to Screen: an early-warning radar for adaptable stories

Business Deep Dive **Mediawan × Albert School** (23 November - 11 December 2026).
**Team 21:** Christine Durand, Fiona Loison, Gabin Dupre Duval, Gabriel Lejeune.

> **The decision we inform:** which book or webtoon should Mediawan's development teams look at,
> and option, this quarter, before its rights become expensive?

The radar follows stories (books, webtoons) across online communities and public data, and gives
each one a weekly emergence score and a status: **Watch**, **Prepare** or **Act now**.

## Where we are (26 November)

- Framing, benchmark, sources and method written (`docs/`).
- **Proof of concept**: with free Google Trends data and one rule fixed in advance, the radar would
  have flagged **3 of 4** recent adaptations before the deal was announced:

| Story | Radar alert | Deal announced | Warning |
|---|---|---|---|
| Solo Leveling | Dec 2018 | Jul 2022 (anime, Crunchyroll / A-1 Pictures) | 42 months |
| A Good Girl's Guide to Murder | Apr 2020 | Sep 2022 (BBC Three) | 28 months |
| Fourth Wing | Jun 2023 | Oct 2023 (Amazon MGM Studios) | 3.5 months |
| Heartstopper | not flagged (slow, steady growth) | Jan 2021 (Netflix) | missed |

- **False-alarm test** on 16 popular stories with no adaptation listed: the same rule fired for
  **11 of the 12** truly never adapted (precision 29 %), and a trade-press check showed that 4
  "controls" had in fact been optioned (The Midnight Library; Netflix's Twisted series deal,
  flagged about three years earlier). Acceleration alone is a first filter, not a decision
  (`docs/04_method.md`, section 6).
- **Test bench (30 Nov)** on 19 adapted stories and 21 never-adapted ones, with AniList fan
  history, Google searches and Wikipedia (`scripts/run_bench.py`): the buzz flags **16 of 19**
  adaptations a median of **25 months** before the deal, but fires for 17 of 21 never-adapted hits
  too; no rule beats chance at telling which story will be bought. The radar surfaces candidates
  early; the choice rests on rights and fit (`docs/04_method.md`, section 7).
- **Large test bench (1 Dec)**: 467 manga, webtoons and manhua chosen by a fixed rule, eight rules
  committed before any data was fetched, replayed on AniList's history (`scripts/run_bench_large.py`).
  The live rule sees **76 of 113** anime adaptations a median of **30 months** ahead, but is barely
  better than chance at choosing within each format (×1.10). Only an acceleration on an already big
  community beats chance for sure (×1.40; ×2.2 month by month), while seeing fewer adaptations: the
  radar keeps its rule and flags those alerts as **priority** (`docs/04_method.md`, section 10).
- **Works already on screen (2 Dec)**: the radar also follows anime (AniList) and foreign series and
  films in live action from 14 remake markets (Korea, Japan, Spain and Latin America, Italy,
  Germany, Turkey, the Nordics...), found among the most read pages of their own Wikipedia, for
  their **remake rights**. Their audience at home is the views of their page in their language.
  Not tested on the past: a scouting aid, without priority flag (`docs/04_method.md`, section 11).
- On the Grill 1 deck, speaker script and Q&A prep (`presentation/`).
- **Story Radar interface** (`web/`), running on live public data without API keys.

## The prototype: Story Radar

![Story Radar: this week's radar](presentation/assets/web_radar.png)

| Watchlist | Story page | Settings and extensions |
|---|---|---|
| ![Watchlist](presentation/assets/web_list.png) | ![Story page](presentation/assets/web_story.png) | ![Settings](presentation/assets/web_settings.png) |

A web interface in plain HTML, CSS and JavaScript (`web/`, no framework, no build step), served
by a small Python server (`server.py`, standard library only). In French, for the team.

- **Radar** ("control room" theme by default, light theme one click away): three gauges, the
  radar in **3D** (one beacon per story, as high as its score, turned with the mouse), as a flat
  plan or as a map of community acceleration against mainstream awareness, an event log, and the
  five strongest signals.
- **Liste**: every story with its cover, status, score and reason, filterable by keyword, format,
  status and genre, as cards or as a table.
- **Story page** (opens on the side): what to do, why, where the score comes from, **rights and
  deals** found in our sources, **potential** (series, translations, foreign licences), the
  community and Wikipedia curves, the story's history, links to check the rights.
- **Suivi**: the team's board (spotted, read, rights checked, proposed, dropped), with the rights
  status and notes of each story; exportable to share. The list exports to a spreadsheet.
- **Twins**: the past adaptations each story resembles most when the radar would have flagged
  them (format, genres, age, mainstream awareness, fan curve), with what happened to them; tested
  on the bench (barely better than chance, so an explanation, not a forecast).
- **Contact and format**: original publisher, foreign licensees, suggested screen format. A
  printable **dossier** per story and a **note of the week** (5 stories to look at), as PDF.
- **Confirmed alerts** ("Act now" two collections in a row) and **genres on screen** (how many
  films and series adapted from books, manga and webtoons came out by genre, from Wikidata).
- **Comparer**: up to 3 stories side by side. **Buying window** on every story (open, closing,
  already well known, deal reported?, too early, closed): a landmark for the team, not a score.
- **Tests**: the large test bench (467 comics), the test bench (40 stories), the twins' test, the
  backtest on four past adaptations and the false-alarm test.
- **Méthode**: the three questions, the formula and the status rules with the current values,
  the sources and the limits.
- **Réglages**: every rule of the radar is a setting (weights, thresholds, scope), with three
  presets and a live view of the effect. Settings are kept in the browser and can be exported.
- **Extensions**: one idea = one file in `web/js/extensions/` (extra points, hidden stories). It
  shows up in the settings by itself. Three examples are included. How-to: `web/README.md`.

The browser recomputes the scores itself, so every setting changes the result at once. With the
reference settings it gives exactly the Python results (same scores and statuses for the 231
stories). Live sources: **AniList** (fans of webtoons, manga, manhua, Japanese light novels and
anime), **Open Library** (book readers), **Wikidata and Wikipedia in 14 languages** (foreign series
and films: their place in the most read pages at home and their views there,
`src/radar/sources/screen.py`), **Wikipedia** in English (mainstream gauge). Rights and potential (`scripts/run_enrich.py`): **Wikidata**
(existing or announced adaptations, book series), **MangaUpdates** (foreign licences, chapters),
**Open Library** editions (translations), and the RSS feeds of **Deadline, Variety, The Hollywood
Reporter, Anime News Network**, archived at each collection. Scoring rules: `docs/04_method.md`,
section 4b; enrichment: section 8.

The first prototype in Streamlit (`app/streamlit_app.py`) is kept for reference.

**To send it by email** (no Python needed on the other side):
- `python scripts/export_web_standalone.py` builds `exports/story_radar_interface.html`: today's
  interface in one file (about 1.3 MB) that opens with a double click, data included. It holds the
  Mediawan logo and the synopses, so it is for the team and stays off GitHub. The file is pure
  ASCII (accents written as escapes): a mail system once re-encoded it in Latin-1 on the way, and
  every accent showed as "�".
- `python scripts/build_recap.py` builds the team's recap in French
  (`exports/Story_Radar_recap_equipe.pdf`), with the latest numbers; also off GitHub.
- First prototype's look, in English: `exports/story_radar.html` (5 MB) and
  `exports/story_radar_screenshots.pdf`, rebuilt with `python scripts/export_static.py` and
  `python scripts/export_screenshots_pdf.py`.

## Repository map

```
README.md
docs/
  01_framing.md            problem, decision, axis, scope, success criteria
  02_benchmark.md          existing trend tools and what they miss
  03_sources.md            sources, access, history, rules (ToS, no personal data)
  04_method.md             indicators, alert rule, score, backtest protocol, limits
  05_roadmap.md            plan to 13 December, roles
  scoping_note_draft.md    draft of the 2-4 page deliverable
  comment_ca_marche_FR.pdf how we collect the data and compute everything, in French (+ .md)
  feedback_log.md          jury feedback, round by round
presentation/
  OTG1_deck.pptx           On the Grill 1 deck (7 slides + 1 backup, speaker notes included)
  OTG1_deck_FR.pptx/.pdf   same deck in French (build_deck_fr.py), notes from the French script
  OTG1_speaker_script_FR.* French script split between the 4 speakers (md + pdf)
  fiche_Gabriel_FR.*       Gabriel's part explained, with expected questions (md + pdf)
  assets/prototype.png     screenshot of the prototype (used in the backup slide)
  OTG1_deck.pdf            same, as PDF
  OTG1_speaker_script.md   5-minute script split between the 4 speakers (+ French version)
  OTG1_speaker_script.pdf  same, as PDF (build_script_pdf.py rebuilds it)
  OTG1_jury_QA.md          expected questions, answers, questions for the jury
  build_deck.py            regenerates the deck from the data
src/radar/
  sources/                 anilist, openlibrary, wikipedia, screen (foreign series and films), google_trends,
                           youtube, reddit, nyt_bestsellers
  watchlist.py             live watchlist: Wikipedia matching, score, status, reasons
  indicators.py            momentum, alerts (backtest)
  config.py                paths and API keys (read from .env)
scripts/run_watchlist.py   builds this week's watchlist from live public data (+ web/data/radar.json)
scripts/run_enrich.py      rights, series, translations, publishers, trade press (src/radar/enrich.py)
scripts/build_twins.py     the past adaptations each story resembles, and their test on the bench
scripts/run_genres.py      films and series adapted from books, manga and webtoons, by genre (Wikidata)
collecte_quotidienne.bat   the whole chain, for a daily Windows task (see web/README.md)
scripts/export_web_data.py writes web/data/radar.json, the data of the interface
scripts/run_poc.py         collects data and runs the backtest
scripts/run_control_test.py  false-alarm test on stories never adapted
scripts/run_bench.py       test bench: every rule replayed on 19 adapted and 21 never-adapted stories
scripts/run_bench_large.py large test bench: ~480 manga, webtoons and manhua chosen by a fixed rule,
                           eight rules fixed in advance and replayed on AniList's history
scripts/export_web_standalone.py  the interface as one HTML file to send to the team
scripts/build_recap.py     the team's recap (French PDF) with the latest numbers
server.py                  serves the interface on http://localhost:8600, runs the data refresh
web/                       Story Radar interface (HTML, CSS, JS); how to extend it: web/README.md
  js/extensions/           one idea per file, switched on in the settings
app/streamlit_app.py       first prototype, in Streamlit (kept for reference)
.streamlit/config.toml     its theme
data/
  seeds/backtest_titles.csv   adapted titles, deal dates and source links (first backtest)
  seeds/bench_adapted.csv     19 adapted titles of the test bench, with deal dates and sources
  history/                    one file per live collection, kept to test the live signals later
  raw/                        collected data (backtest series, watchlist signals and history)
  processed/                  watchlist, backtest results and series used by the app and the deck
tests/test_smoke.py        indicator tests + headless run of the app
```

## Run it

**Windows, simplest:** double-click `lancer_app.bat`. The first time, it creates a Python
environment in `%USERPROFILE%\.mediawan-radar` (about 3 minutes), then it opens the interface at
http://localhost:8600. Close its window to stop it.

By hand:

```powershell
python server.py                        # open http://localhost:8600 (plain Python is enough)
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt         # needed to collect data, rebuild the deck, run the tests
python scripts/run_watchlist.py         # refresh the live watchlist and the interface (about 10 minutes)
python scripts/run_poc.py --offline     # recompute the backtest from the saved snapshot
python scripts/run_poc.py               # refetch Google Trends + Wikipedia for the backtest
python presentation/build_deck.py       # rebuild the deck with the latest numbers
python tests/test_smoke.py              # checks
```

Keep the virtual environment outside OneDrive if the folder is synced, or exclude `.venv`.

For YouTube, Reddit and NYT: copy `.env.example` to `.env` and add your own keys (never commit `.env`).

## Rules we follow

Public data only, official APIs where possible, terms of use respected, aggregate counts only
(no usernames, no private individuals). The case brief belongs to Mediawan and is not in this
repository; any public post about the case needs Mediawan's approval first.

## Key dates

| Date | Milestone |
|---|---|
| Fri 27 Nov, 13:00 | On the Grill 1 (5 min + 7 min Q&A), 30 % |
| Fri 4 Dec, 11:00 | On the Grill 2: prototype demo + use of feedback |
| Thu 10 Dec, 18:00 | Final deliverables on Inside |
| Fri 11 Dec | Final at Mediawan (best teams) |
| Sun 13 Dec, 23:59 | Peer review, 20 % |

---

## En bref (français)

- **Pour vendredi** : le diapo `presentation/OTG1_deck.pptx` (notes de l'orateur incluses), le texte
  à dire `presentation/OTG1_speaker_script.md` (anglais + traduction française), et la préparation
  des questions du jury `presentation/OTG1_jury_QA.md`.
- **Le texte de l'oral en PDF** : `presentation/OTG1_speaker_script.pdf` (réparti entre les quatre
  orateurs, avec la version française).
- **L'interface** (Story Radar) : double-cliquer sur `lancer_app.bat` (Windows), ou
  `python server.py`, puis ouvrir http://localhost:8600. Elle tourne sur de vraies données
  publiques de cette semaine (AniList, Open Library, Wikipedia). Tous les réglages du radar se
  changent dans la page Réglages, et chaque nouvelle idée peut s'y brancher comme extension :
  le mode d'emploi est dans `web/README.md`.
- **Pour la suite** : le plan est dans `docs/05_roadmap.md`, la note de cadrage commencée dans
  `docs/scoping_note_draft.md`.
- **Partie technique** : `src/`, `scripts/`, `app/`, à ne pas montrer dans la présentation.
