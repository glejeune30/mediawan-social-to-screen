"""The final at Mediawan (11 Dec 2026): the 10-minute speakers' script in English, for the 15 slides
of the final deck (Final_team_21.html), as a PDF.

Run:  python presentation/build_final_script.py
Output: exports/final/Final_script_EN.pdf (and its .html). Not on GitHub (exports/ is for the team).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "presentation"))
from build_otg2 import QA, SPEAKER_COLOR, print_pdf  # noqa: E402

OUT = ROOT / "exports" / "final"

# (slide, title, speaker, target time, text); [brackets] = stage directions or optional
SCRIPT = [
    (1, "Story Radar", "Christine", "0:15",
     "Good morning. We are Team 21: Christine, Fiona, Gabin and Gabriel. This is Story Radar. Every week, it spots "
     "the books, comics and foreign series that are rising among fans, before the general public knows them, and "
     "before their rights get expensive."),
    (2, "The problem", "Christine", "0:45",
     "Stories are now born online. On BookTok, YouTube, Reddit or Webtoon, fans discover a story, recommend it to "
     "each other and build its audience, long before it reaches the bestseller lists. Three examples. Fourth Wing: "
     "only five months between the novel's release and Amazon developing the series. Heartstopper: when Netflix "
     "ordered the series, it did not even have an English Wikipedia page, so a tool watching the mainstream would "
     "have missed it. Solo Leveling: four years of growing global fandom before the anime was announced. So the "
     "window to option a story is short, and it opens among fans, not in the charts. Hence our question for "
     "Mediawan: which story should your teams read and option, before its rights get expensive? Fiona?"),
    (3, "The decision", "Fiona", "0:30",
     "Thank you, Christine. Our radar serves one decision only: which story to option before its rights get "
     "expensive. This week, it tracks 439 stories in eight formats. It brings out 28 to handle now, and 2 priority "
     "ones, marked with a star. So on Monday morning, your development team does not have 439 stories to read: it "
     "has 2, then 28. And each format can be switched off: the team picks its own scope."),
    (4, "The method", "Fiona", "0:50",
     "How does the radar decide? It asks three questions about every story. First, is it accelerating? We look at "
     "the fans it gained in the last 90 days, compared only with stories of the same format, so a webtoon is never "
     "judged against a novel. That counts for 60 percent of the score. Second, does the mainstream still ignore "
     "it? No English Wikipedia page, or fewer than about 6,000 views a month. That is 25 percent. Third, is it "
     "spreading? Its English page is recent, or its views are rising by a quarter or more. That is the last 15 "
     "percent. The result is a score out of 100 and a status. Act now: the top 10 percent of its format, still "
     "unknown to the mainstream. The star, when that story already has a big community. Then Prepare, Watch, and "
     "Already adapted, where the rights are probably gone. [For All-Class Awakening: 57 plus 25 plus 0, a score of "
     "82.]"),
    (5, "What the user finds", "Fiona", "0:40",
     "What does the user actually find? One page per story, which says what to do. Take All-Class Awakening, a "
     "Chinese manhua and our first priority this week. The page explains why: 47 percent more fans in three months, "
     "at the top of its format four months out of four, and still no English Wikipedia page. It shows what worked "
     "before: its twins, past adaptations that looked like it, such as Solo Leveling, which the radar would have "
     "flagged 42 months before its anime. And it says who to call: the original publisher, AC.QQ, the companies "
     "that already hold the English rights, and the screen format we suggest."),
    (6, "The buying window", "Fiona", "0:35",
     "On top of the score, each story has a buying window: is it still the right moment to call? Open: the "
     "mainstream is absent and the story is not spreading yet. That is the best moment, and this week 89 stories "
     "are there. Closing: it accelerates and starts to be known, so call soon. Deal reported: the trade press "
     "already mentions it with words like option or rights. Already known: it is probably expensive. Closed: it is "
     "already adapted. It is a landmark, not a promise: legal always confirms the rights. Gabin?"),
    (7, "The data", "Gabin", "0:40",
     "Thank you, Fiona. Now, the data. Each type of story has its own source and its own signal. For webtoons, "
     "manga, manhua, light novels and anime, we use the fans gained on AniList in 90 days. For books, the readers "
     "who add them on Open Library. For foreign series and films, their audience at home: the views of their "
     "Wikipedia page in their own language, in 14 languages. Letterboxd has no open access, so this is how we "
     "listen to film audiences. Everything is public: no key, and no personal data."),
    (8, "This week in numbers", "Gabin", "0:35",
     "Here is this week's radar in numbers, with the data of 2 December. 439 stories in eight formats. 28 to act "
     "on now, mostly webtoons, manhua and foreign series. 127 to prepare, and 97 already adapted, which the radar "
     "sets aside. [No book and no light novel is in Act now this week: their signal is the noisiest, and that is "
     "why books are next on our list.]"),
    (9, "What gets adapted right now", "Gabin", "0:35",
     "Next, genres: what gets adapted for the screen right now. On Wikidata, we counted the films and series based "
     "on a book, a manga or a webtoon. Over the last three years, compared with the three before, action is up 19 "
     "percent, science fiction 15 percent and the supernatural 13 percent. Thrillers are down 43 percent, drama and "
     "comedy by about a fifth. So we look for genres still rare on screen, but rising. And your teams can tick "
     "their target genres: the radar then brings those stories up. Gabriel?"),
    (10, "Three tests", "Gabriel", "0:45",
     "Thank you, Gabin. How do we know it works? We ran three tests, each one harder. First, four famous "
     "adaptations: the radar flagged three of them before the deal, up to 42 months ahead for Solo Leveling. But "
     "four stories prove nothing. So the second test took 40 stories, some adapted and some never adapted. The "
     "radar saw 16 of the 19 adaptations, but it also rang for 17 of the 21 stories that were never adapted. The "
     "lesson: the buzz finds the pool, but it does not choose."),
    (11, "The proof", "Gabriel", "0:55",
     "Our third test is the big one. We took 480 manga, webtoons and manhua published between 2018 and 2022, and "
     "replayed the radar month by month, as if it had been running back then, with only what was known at the "
     "time. The rules were published before we looked at the data, so we could not adjust them afterwards. The "
     "radar flags 76 of the 113 adaptations, and for half of them more than 30 months before the announcement: two "
     "and a half years ahead. But to tell which story will be adapted, it is barely better than chance: 1.1 times. "
     "So we tested seven ways to sharpen the alert. Only one really works: a story that accelerates while its "
     "community is already big. Those are adapted 1.4 times more often than chance. That is our priority star. "
     "[And when we also count live-action series and films, the conclusion does not change.]"),
    (12, "Live demo", "Gabriel", "1:20",
     "Let me show you a Monday morning. [Radar page.] The radar page gives the week at a glance: 28 stories to act "
     "on, 89 open windows, and a journal of what moved since last week. [Open All-Class Awakening.] I open our first "
     "priority, All-Class Awakening: why it rises, its twins, who to call. [Follow-up board.] I put it on the team "
     "board, where it moves from spotted, to read, to rights checked, to proposed, or is set aside with a reason. "
     "[The week.] I print the week's note: the five stories to look at, ready for the Monday meeting. [Settings.] "
     "And in the settings, your team switches off the formats it does not want and ticks its genres. The whole "
     "tool is one file, opened with a double click. Christine?"),
    (13, "For Mediawan", "Christine", "0:45",
     "So what does it change for Mediawan? First, time: a median of 30 months before the announcement, enough to "
     "read and option while the rights are still affordable. Second, cost: nothing. Public data only, no key, no "
     "subscription, no personal data, and one collection a week of about 30 minutes. Third, it looks where "
     "platforms rarely look. Homeland started as an Israeli series. On 2 December, a new Israeli series, The "
     "Escape, was the second most read page on Hebrew Wikipedia, with still no English page. On Monday, your team "
     "reads the 2 priority stories, then the 28. Reading, rights and the final choice stay with you. Gabin?"),
    (14, "Limits and next steps", "Gabin", "0:40",
     "We also want to be clear about the limits. Our sources lean: AniList towards Korean action and fantasy, Open "
     "Library towards a small English-speaking community. The rights are not in the data: the page says what our "
     "sources see, and legal confirms. The ranking is relative: the top of the list is the strongest signal of the "
     "week, not a guaranteed hit. And TikTok, Letterboxd and Wattpad offer no open access, so we do not use them. "
     "Next steps: Reddit and YouTube, whose code is ready, will enter the score only if they beat chance on our "
     "test. Books need a history, which our daily collection is building. Korean web novels need another source. "
     "And above all, the commented top 10, built with your development teams. Christine?"),
    (15, "Thank you", "Christine", "0:10",
     "Story Radar finds and sorts, early. Your teams read, check the rights, and choose. Thank you, we are ready "
     "for your questions."),
]


def secs(m: str) -> int:
    a, b = m.split(":")
    return int(a) * 60 + int(b)


def main() -> None:
    total = sum(secs(s[3]) for s in SCRIPT)
    words = sum(len(re.sub(r"\[.*?\]", "", s[4]).split()) for s in SCRIPT)
    spoken = round(60 * words / 140)
    rows, parts = [], []
    for who in ("Christine", "Fiona", "Gabin", "Gabriel"):
        mine = [s for s in SCRIPT if s[2] == who]
        t = sum(secs(s[3]) for s in mine)
        rows.append(f"<tr><td><b style='color:{SPEAKER_COLOR[who]}'>{who}</b></td><td>{', '.join(str(s[0]) for s in mine)}</td>"
                    f"<td>{t // 60}:{t % 60:02d}</td></tr>")
    cum = 0
    for n, title, who, tm, text in SCRIPT:
        cum += secs(tm)
        text = text.replace("[", "<span class='opt'>[").replace("]", "]</span>")
        parts.append(f"<section class='part'><div class='ph'><span class='sn'>{n}</span><span class='st'>{title}</span>"
                     f"<span class='cum'>ends at {cum // 60}:{cum % 60:02d}</span>"
                     f"<span class='who' style='background:{SPEAKER_COLOR[who]}'>{who} · {tm}</span></div><p>{text}</p></section>")
    qa = "".join(f"<div class='qa'><div class='q'><span style='color:{SPEAKER_COLOR[w]}'>{w}</span> · {q}</div>"
                 f"<div class='r'>{r}</div></div>" for w, q, r in QA["en"])
    css = """
@page { size: A4; margin: 14mm 15mm 15mm; }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: "Segoe UI", Calibri, Arial, sans-serif; color: #1F1A2E; font-size: 10.6pt; line-height: 1.5; margin: 0; }
.cover { background: #1F1A2E; color: #fff; border-radius: 14px; padding: 18px 24px; }
.cover .k { color: #FF5A4E; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; font-size: 9pt; }
.cover h1 { font-size: 22pt; margin: 6px 0 4px; }
.cover p { color: #CFC8E0; margin: 0; font-size: 9.6pt; }
h2 { font-size: 13.5pt; margin: 18px 0 8px; padding-bottom: 4px; border-bottom: 2px solid #FF5A4E; break-after: avoid; }
table { border-collapse: collapse; min-width: 55%; }
th { text-align: left; background: #F1EEF7; font-size: 9pt; padding: 5px 10px; }
td { padding: 5px 10px; border-bottom: 1px solid #E4E0EC; font-size: 10pt; }
.part { break-inside: avoid; margin: 0 0 10px; padding: 10px 14px; border-radius: 10px; background: #FAF9FC; border: 1px solid #ECE8F3; }
.ph { display: flex; align-items: center; gap: 10px; margin-bottom: 4px; }
.sn { width: 22px; height: 22px; border-radius: 50%; background: #1F1A2E; color: #fff; font-weight: 700; font-size: 9pt;
  display: inline-flex; align-items: center; justify-content: center; }
.st { font-weight: 700; flex: 1; }
.cum { color: #8E86A6; font-size: 8.6pt; }
.who { color: #fff; font-weight: 700; font-size: 8.6pt; padding: 2px 10px; border-radius: 999px; white-space: nowrap; }
.part p { margin: 0; font-size: 11pt; }
.opt { color: #8E86A6; }
.note { color: #6B6680; font-size: 9.4pt; }
.qa { break-inside: avoid; margin-bottom: 8px; } .qa .q { font-weight: 700; } .qa .r { margin-left: 12px; }
"""
    body = f"""
<div class="cover"><div class="k">Story Radar · Team 21 · Final at Mediawan, 11 December 2026</div>
<h1>The 10-minute pitch: speakers' script</h1>
<p>Christine Durand · Fiona Loison · Gabin Dupre Duval · Gabriel Lejeune</p></div>
<p class="note">15 slides, {total // 60}:{total % 60:02d} targeted. About {words} spoken words, {spoken // 60}:{spoken % 60:02d} at a calm
140 words a minute; the rest is for the live demo and slide changes. Grey text [in brackets] is either a stage direction
(the demo) or optional: drop the optional sentences first if you run long. Each speaker hands over to the next one by
name. In the deck, N shows your text under the slide with a stopwatch.</p>
<p class="note">If the live demo fails (slide 12), stay on the slide: its five numbered steps carry the same story; say them
in the same order.</p>
<h2>Who says what</h2>
<table><tr><th>Speaker</th><th>Slides</th><th>Time</th></tr>{"".join(rows)}</table>
<h2>The script</h2>
{"".join(parts)}
<h2>Likely questions, and who answers first</h2>
<p class="note">Figures as of the collection of 2 December. Christine: market, cost, personal data. Fiona: the decision, the
user, rights, scope. Gabin: sources, method, genres. Gabriel: tests, figures, reliability, next steps.</p>
{qa}
"""
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Story Radar · final script</title>'
            f"<style>{css}</style></head><body>{body}</body></html>")
    OUT.mkdir(parents=True, exist_ok=True)
    src = OUT / "Final_script_EN.html"
    src.write_text(page, encoding="utf-8")
    print(f"{words} words, {total // 60}:{total % 60:02d} targeted")
    print_pdf(src, OUT / "Final_script_EN.pdf")


if __name__ == "__main__":
    main()
