"""On the Grill 2 (Fri 4 Dec 2026, 5 minutes, 4 speakers): the deck as one HTML file and the
speakers' script as a PDF, each in French and in English.

The deck answers the jury's remarks from On the Grill 1 (27 Nov), one or two per slide, recalled in
the top left corner. It opens with a double click, without internet: data, screenshot, logos and
code are inside, and the file is pure ASCII (accents written as escapes), so that a mail system
cannot break it. Keys: right arrow, space or click = next; left arrow = back; F = full screen;
N = speaker notes (with a stopwatch).

Run:  python presentation/build_otg2.py
      (after scripts/export_web_data.py; the screenshot of the demo story is taken from the running
      interface into exports/otg2/shots/story_page.png)
Output: exports/otg2/OTG2_deck_FR.html, OTG2_deck_EN.html, OTG2_script_FR.pdf, OTG2_script_EN.pdf
Not on GitHub (see .gitignore): the deck shows the Mediawan logo.
"""
from __future__ import annotations

import base64
import io
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from export_web_standalone import html_ascii  # noqa: E402

OUT = ROOT / "exports" / "otg2"
SHOTS = OUT / "shots"
BROWSERS = [Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")]
NBSP = "\u00a0"
DEMO = "All-Class Awakening: God Slayer"
SCREEN = ("Anime", "Series", "Film")
GENRES = {
    "fr": {"Comedy": "Comédie", "Thriller & mystery": "Thriller et policier", "Drama": "Drame", "Horror": "Horreur",
           "Fantasy": "Fantasy", "Romance": "Romance", "Science fiction": "Science-fiction", "Adventure": "Aventure",
           "Action": "Action", "Young adult": "Young adult", "Historical": "Historique", "Supernatural": "Surnaturel",
           "Slice of Life": "Tranche de vie"},
    "en": {"Thriller & mystery": "Thriller & mystery", "Science fiction": "Science fiction"},
}

radar = json.loads((ROOT / "web" / "data" / "radar.json").read_text(encoding="utf-8"))


# ---- the facts the deck says, read from the data --------------------------------------------------
def facts() -> dict:
    meta, st = radar["meta"], radar["stories"]
    big_bench, live_bench = radar["benchLarge"]["by_rule"]["big"]["all"], radar["benchLarge"]["by_rule"]["live"]["all"]
    ll = radar.get("benchLargeLive") or {}
    demo = next(s for s in st if s["title"] == DEMO)
    escape = next(s for s in st if s["title"] == "The Escape")
    twins = demo.get("twins") or []
    solo = next((t for t in twins if t["title"] == "Solo Leveling"), twins[0] if twins else None)
    return {
        "n": meta["stories"], "act": meta["status_counts"]["Act now"],
        "prio": sum(1 for s in st if s["py"].get("priority")),
        "formats": len({s["format"] for s in st}),
        "bench_n": sum(radar["benchLarge"]["universe"].values()),
        "adapted": live_bench["adapted"], "seen": live_bench["seen"],
        "lead": round(live_bench["median_lead_months"]),
        "oe_live": live_bench["vs_chance_within_formats"], "oe_big": big_bench["vs_chance_within_formats"],
        "ll_adapted": ll.get("by_format", {}).get("all", {}).get("adapted"),
        "ll_oe_live": ll.get("by_rule", {}).get("live", {}).get("all", {}).get("vs_chance_within_formats"),
        "ll_oe_big": ll.get("by_rule", {}).get("big", {}).get("all", {}).get("vs_chance_within_formats"),
        "demo_growth": round(100 * demo["s"]["growth90d"]), "demo_score": int(demo["py"]["score"]),
        "demo_hot": sum(1 for p in (demo.get("gpct") or []) if p is not None and p > 0.9),
        "demo_pub": (demo["x"].get("muOriginalPublishers") or "").split(",")[0],
        "twin": solo["title"] if solo else "", "twin_lead": round(solo["lead"]) if solo else 0,
        "twins": [t["title"] for t in twins],
        "escape_rank": int(escape["screen"]["topRank"]), "escape_studio": escape["screen"]["studio"],
        "snapshot": meta["snapshot"],
    }


F = facts()


def dec(v: float, lang: str, d: int = 1) -> str:
    s = f"{v:.{d}f}"
    return s.replace(".", ",") if lang == "fr" else s


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def typo(text: str) -> str:
    """French spacing: a no-break space before : ; ? ! % and inside « »."""
    text = re.sub(r" ([:;?!%»])", NBSP + r"\1", text)
    return text.replace("« ", "«" + NBSP)


# ---- the words, in both languages ---------------------------------------------------------------
def words(lang: str) -> dict:
    fr = lang == "fr"
    x = lambda v, d=1: dec(v, lang, d)  # noqa: E731
    t = {
        "lang": lang,
        "event": "On the Grill 2 · 4 décembre 2026" if fr else "On the Grill 2 · 4 December 2026",
        "tagline": ("Repérer les histoires qui montent, avant que leurs droits coûtent cher." if fr
                    else "Spot the stories on the rise, before their rights get expensive."),
        "case": ("Business Deep Dive · Team 21 · avec Albert School" if fr
                 else "Business Deep Dive · Team 21 · with Albert School"),
        "remark": "Retour du jury" if fr else "Jury remark",
        "keys": ("→ suivant · ← retour · F plein écran · N notes" if fr
                 else "→ next · ← back · F full screen · N notes"),
        # 2
        "s2_eyebrow": "Le 27 novembre, à On the Grill 1" if fr else "On 27 November, at On the Grill 1",
        "s2_title": "Vous nous avez dit…" if fr else "You told us…",
        "chips": ([
            "Réduisez votre champ d'action", "Quels genres cherchez-vous ?", "Justifiez vos choix par la data",
            "Qu'est-ce qui marche en ce moment ?", "Qu'est-ce que l'utilisateur va trouver ?",
            "Cherchez autrement selon le type d'histoire", "Et Letterboxd ?", "Qu'est-ce qui a marché ?",
            "Montrez la vraie opportunité pour Mediawan"] if fr else [
            "Narrow your scope", "Which genres are you looking for?", "Back your choices with data",
            "What works right now?", "What will the user find?", "Search differently for each type of story",
            "What about Letterboxd?", "What has worked before?", "Show the real opportunity for Mediawan"]),
        "s2_answer": ("Notre réponse : <b>une seule décision</b>, des choix <b>prouvés par la donnée</b>, et un outil qui "
                      "dit <b>quoi faire le lundi matin</b>." if fr else
                      "Our answer: <b>one decision</b>, choices <b>proven by data</b>, and a tool that says "
                      "<b>what to do on Monday morning</b>."),
        "s2_hint": ("Chaque slide qui suit répond à une remarque : elle est rappelée en haut à gauche." if fr
                    else "Each of the next slides answers one remark: you will see it in the top left corner."),
        # 3
        "s3_tag": ["Réduisez votre champ d'action"] if fr else ["Narrow your scope"],
        "s3_title": ("Une seule décision : quelle histoire optionner avant que ses droits coûtent cher" if fr
                     else "One decision: which story to option before its rights get expensive"),
        "s3_n": "histoires suivies cette semaine" if fr else "stories tracked this week",
        "s3_act": "à traiter tout de suite : « Agir maintenant »" if fr else "to handle now: “Act now”",
        "s3_prio": "prioritaires : à lire en premier" if fr else "priority: read first",
        "s3_foot": (f"{F['formats']} formats suivis ; chacun se coupe dans les réglages : l'équipe choisit son périmètre."
                    if fr else f"{F['formats']} formats tracked; each one can be switched off: the team picks its scope."),
        # 4
        "s4_tag": (["Qu'est-ce que l'utilisateur va trouver ?", "Qu'est-ce qui a marché ?"] if fr
                   else ["What will the user find?", "What has worked before?"]),
        "s4_title": "Une fiche par histoire, qui dit quoi faire" if fr else "One page per story, telling you what to do",
        "callouts": ([
            ("Le statut, le score, la fenêtre d'achat",
             f"★ prioritaire, confirmée deux semaines de suite, score {F['demo_score']}."),
            ("Pourquoi, en clair",
             f"+{F['demo_growth']} % de fans en 90 jours, {F['demo_hot']} mois sur 4 en tête de son format, "
             "aucune page Wikipedia en anglais."),
            ("Ce qui a marché : ses jumeaux",
             f"{F['twin']}, repéré {F['twin_lead']} mois avant son anime, et {F['twins'][0] if F['twins'][0] != F['twin'] else F['twins'][-1]}."),
            ("Qui appeler",
             f"L'éditeur d'origine ({F['demo_pub']}), ceux qui ont déjà les droits en anglais, et le format conseillé."),
        ] if fr else [
            ("Status, score, buying window", f"★ priority, confirmed two weeks in a row, score {F['demo_score']}."),
            ("Why, in plain words", f"+{F['demo_growth']}% fans in 90 days, top of its format {F['demo_hot']} months "
             "out of 4, no English Wikipedia page."),
            ("What worked: its twins",
             f"{F['twin']}, flagged {F['twin_lead']} months before its anime, and "
             f"{F['twins'][0] if F['twins'][0] != F['twin'] else F['twins'][-1]}."),
            ("Who to call", f"The original publisher ({F['demo_pub']}), those who already hold the English rights, "
             "and the suggested screen format."),
        ]),
        "s4_caption": (f"{DEMO} · manhua chinois · notre prototype, données du 2 décembre" if fr
                       else f"{DEMO} · Chinese manhua · our prototype (in French), data of 2 December"),
        # 5
        "s5_tag": (["Cherchez autrement selon le type d'histoire", "Et Letterboxd ?"] if fr
                   else ["Search differently for each type of story", "What about Letterboxd?"]),
        "s5_title": ("Chaque type d'histoire a sa source et son signal" if fr
                     else "Each type of story has its own source and signal"),
        "tiles": ([
            ("comics", "Webtoons", "AniList", "fans gagnés en 90 jours", "Corée"),
            ("comics", "Mangas", "AniList", "fans gagnés en 90 jours", "Japon"),
            ("comics", "Manhua", "AniList", "fans gagnés en 90 jours", "Chine"),
            ("comics", "Light novels", "AniList", "fans gagnés en 90 jours", "Japon"),
            ("books", "Livres", "Open Library", "lecteurs des dernières 24 h", "anglophones"),
            ("screen", "Anime", "AniList", "fans gagnés en 90 jours", "droits de remake"),
            ("screen", "Séries étrangères", "Wikipedia dans leur langue", "audience chez elles", "14 langues"),
            ("screen", "Films étrangers", "Wikipedia dans leur langue", "place dans les 1 000 pages les plus lues",
             "14 langues"),
        ] if fr else [
            ("comics", "Webtoons", "AniList", "fans gained in 90 days", "Korea"),
            ("comics", "Manga", "AniList", "fans gained in 90 days", "Japan"),
            ("comics", "Manhua", "AniList", "fans gained in 90 days", "China"),
            ("comics", "Light novels", "AniList", "fans gained in 90 days", "Japan"),
            ("books", "Books", "Open Library", "readers in the last 24 h", "English-speaking"),
            ("screen", "Anime", "AniList", "fans gained in 90 days", "remake rights"),
            ("screen", "Foreign series", "Wikipedia in their language", "audience at home", "14 languages"),
            ("screen", "Foreign films", "Wikipedia in their language", "rank in the 1,000 most read pages",
             "14 languages"),
        ]),
        "s5_letterboxd": ("<b>Letterboxd</b> n'a pas d'accès ouvert : pour les films et les séries, on mesure leur "
                          "audience chez eux, sur Wikipedia dans leur langue." if fr else
                          "<b>Letterboxd</b> has no open access: for films and series, we measure their audience at "
                          "home, on Wikipedia in their own language."),
        "s5_q_intro": ("Chaque histoire est comparée à celles de son format :" if fr
                       else "Each story is compared with those of its format:"),
        "questions": (["Ça accélère ?", "Ça se propage ?", "Le grand public l'ignore encore ?"] if fr
                      else ["Is it accelerating?", "Is it spreading?", "Does the mainstream still ignore it?"]),
        "s5_score": "score 0–100 et statut" if fr else "score 0–100 and status",
        # 6
        "s6_tag": (["Quels genres cherchez-vous ?", "Qu'est-ce qui marche en ce moment ?"] if fr
                   else ["Which genres are you looking for?", "What works right now?"]),
        "s6_title": "Ce qui s'adapte à l'écran en ce moment" if fr else "What gets adapted for the screen right now",
        "s6_sub": ("Films et séries tirés d'un livre, d'un manga ou d'un webtoon (Wikidata), 2023–2025 comparé à 2020–2022"
                   if fr else "Films and series based on a book, a manga or a webtoon (Wikidata), 2023–2025 against 2020–2022"),
        "s6_up": "monte" if fr else "rising", "s6_down": "recule" if fr else "falling",
        "s6_side": ("On cherche des genres <b>encore rares à l'écran</b>, mais <b>qui montent</b>." if fr
                    else "We look for genres <b>still rare on screen</b>, but <b>rising</b>."),
        "s6_side2": ("Vos équipes cochent leurs genres cibles : le radar les fait remonter." if fr
                     else "Your teams tick their target genres: the radar brings them up."),
        "s6_titles": "titres" if fr else "titles",
        # 7
        "s7_tag": ["Justifiez vos choix par la data"] if fr else ["Back your choices with data"],
        "s7_title": (f"La preuve : {F['bench_n']} histoires rejouées mois par mois" if fr
                     else f"The proof: {F['bench_n']} stories replayed month by month"),
        "s7_chips": (["Mangas, webtoons et manhua parus en 2018–2022", "Règles écrites avant de regarder les données",
                      "Seulement ce qu'on savait à l'époque"] if fr else
                     ["Manga, webtoons and manhua published in 2018–2022", "Rules written before looking at the data",
                      "Only what was known at the time"]),
        "s7_alert": "Alerte du radar" if fr else "Radar alert",
        "s7_deal": "Annonce de l'adaptation" if fr else "Adaptation announced",
        "s7_months": "mois" if fr else "months",
        "s7_lead": "d'avance, en médiane" if fr else "ahead, median",
        "s7_seen": (f"{F['seen']} adaptations sur {F['adapted']} repérées à temps" if fr
                    else f"{F['seen']} of {F['adapted']} adaptations flagged in time"),
        "s7_choose": "Pour dire laquelle sera adaptée" if fr else "Telling which one will be adapted",
        "s7_alone": "Le buzz seul" if fr else "Buzz alone",
        "s7_alone2": "à peine mieux que le hasard" if fr else "barely better than chance",
        "s7_big": "Le buzz + une communauté déjà grande" if fr else "Buzz + an already big community",
        "s7_big2": "★ prioritaire" if fr else "★ priority",
        "s7_chance": "hasard" if fr else "chance",
        "s7_foot": (f"Avec aussi les séries et films en prises de vues réelles ({F['ll_adapted']} adaptations) : mêmes "
                    f"conclusions, ×{x(F['ll_oe_live'], 2)} et ×{x(F['ll_oe_big'], 2)}." if fr else
                    f"Counting live-action series and films too ({F['ll_adapted']} adaptations): same conclusions, "
                    f"×{x(F['ll_oe_live'], 2)} and ×{x(F['ll_oe_big'], 2)}."),
        # 8
        "s8_tag": ["Montrez la vraie opportunité pour Mediawan"] if fr else ["Show the real opportunity for Mediawan"],
        "s8_title": ("L'opportunité : deux ans et demi d'avance, là où les plateformes regardent peu" if fr
                     else "The opportunity: two and a half years ahead, where platforms rarely look"),
        "cards": ([
            (f"{F['lead']} mois", "d'avance sur l'annonce, en médiane : le temps d'optionner quand c'est encore abordable."),
            ("Homeland", f"était une série israélienne (Hatufim). Cette semaine, <b>The Escape</b> ({F['escape_studio']}) "
                         f"est la {F['escape_rank']}<sup>e</sup> page la plus lue de Wikipedia en hébreu, sans page en anglais."),
            (f"{F['prio']} ★", "manhua prioritaires cette semaine, avec leur éditeur d'origine et leurs éditeurs anglais : "
                               "qui appeler lundi."),
        ] if fr else [
            (f"{F['lead']} months", "ahead of the announcement, median: time to option while it is still affordable."),
            ("Homeland", f"was an Israeli series (Hatufim). This week, <b>The Escape</b> ({F['escape_studio']}) is the "
                         f"{ordinal(F['escape_rank'])} most read page on Hebrew Wikipedia, with no English page."),
            (f"{F['prio']} ★", "priority manhua this week, with their original publisher and English licensees: who to "
                               "call on Monday."),
        ]),
        "s8_next": ("D'ici la finale du 11 décembre : <b>le top 10 commenté</b>, construit avec vos équipes." if fr
                    else "By the final on 11 December: <b>the commented top 10</b>, built with your teams."),
        # 9
        "s9_title": "Merci" if fr else "Thank you",
        "s9_q": ("Une question pour vous : <b>quels genres vos labels cherchent-ils ?</b> Le radar les fera remonter."
                 if fr else "One question for you: <b>which genres are your labels looking for?</b> The radar will bring "
                 "them up."),
        "sectors": ({"comics": "BD ET LIGHT NOVELS", "screen": "ANIME · SÉRIES · FILMS", "books": "LIVRES"} if fr
                    else {"comics": "COMICS & LIGHT NOVELS", "screen": "ANIME · SERIES · FILMS", "books": "BOOKS"}),
    }
    if fr:     # French spacing in every text
        for k, v in t.items():
            if isinstance(v, str) and k not in ("lang",):
                t[k] = typo(v)
            elif isinstance(v, list):
                t[k] = [typo(e) if isinstance(e, str) else tuple(typo(p) for p in e) for e in v]
            elif isinstance(v, dict):
                t[k] = {kk: typo(vv) for kk, vv in v.items()}
    return t


# the speakers' text: (slide, speaker, target time, text); [brackets] = optional
NOTES = {
    "fr": [
        (1, "Christine", "0:15", "Bonjour. Nous sommes la Team 21 : Christine, Fiona, Gabin et Gabriel. Voici Story Radar : "
         "il repère les histoires qui montent, avant que leurs droits deviennent chers."),
        (2, "Christine", "0:40", "Le 27 novembre, vous nous avez fait neuf remarques. Les voici. Réduire notre champ "
         "d'action. Dire quels genres nous cherchons. Justifier nos choix par la donnée. Montrer ce qui marche en ce "
         "moment, ce qui a marché, et ce que l'utilisateur va trouver. Chercher autrement selon le type d'histoire. "
         "Regarder Letterboxd. Et surtout, montrer la vraie opportunité pour Mediawan. Chaque slide qui suit répond à "
         "l'une d'elles : vous la verrez rappelée en haut à gauche. Fiona ?"),
        (3, "Fiona", "0:35", f"Merci Christine. D'abord, réduire le champ. Le radar ne sert qu'à une décision : quelle "
         f"histoire optionner avant que ses droits deviennent chers. Cette semaine, il suit {F['n']} histoires. Il en "
         f"sort {F['act']} à traiter tout de suite, et {F['prio']} prioritaires, marquées d'une étoile. Lundi matin, "
         f"l'équipe de développement n'a pas {F['n']} histoires à lire : elle en a {F['prio']}, puis {F['act']}. [Et "
         "chaque format peut être coupé dans les réglages.]"),
        (4, "Fiona", "0:40", f"Ce que l'utilisateur trouve, c'est une fiche par histoire. Voici la première prioritaire : "
         f"All-Class Awakening, un manhua chinois. La fiche dit pourquoi : {F['demo_growth']} % de fans en plus en trois "
         f"mois, {F['demo_hot']} mois sur 4 en tête de son format, et toujours aucune page Wikipedia en anglais. Elle "
         f"montre ce qui a marché avant : ses jumeaux, comme {F['twin']}, que le radar aurait repéré {F['twin_lead']} "
         f"mois avant son anime. Et elle dit qui appeler : l'éditeur d'origine, {F['demo_pub']}, et ceux qui ont déjà "
         "acheté les droits en anglais. Gabin ?"),
        (5, "Gabin", "0:45", "Merci Fiona. Vous nous avez dit de chercher autrement selon le type d'histoire. Chaque "
         "format a donc sa source et son signal. Webtoons, mangas, manhua, light novels et anime : les fans gagnés sur "
         "AniList en 90 jours. Les livres : les lecteurs d'Open Library. Les séries et films étrangers : leur audience "
         "chez eux, sur Wikipedia dans leur langue. Letterboxd n'a pas d'accès ouvert : c'est notre façon d'écouter le "
         "public des films. Et chaque histoire n'est comparée qu'aux histoires de son format, avec trois questions : ça "
         "accélère, ça se propage, et le grand public l'ignore-t-il encore ?"),
        (6, "Gabin", "0:35", "Ensuite, les genres. Nous avons compté sur Wikidata les films et séries tirés d'un livre, "
         "d'un manga ou d'un webtoon. Sur les trois dernières années, comparées aux trois d'avant, l'action progresse "
         "de 19 % et la science-fiction de 15 %. Le thriller recule de 43 %. Ce que nous cherchons : des genres encore "
         "rares à l'écran, mais qui montent. Et vos équipes peuvent cocher leurs genres cibles : le radar les fait "
         "remonter. Gabriel ?"),
        (7, "Gabriel", "1:05", f"Merci Gabin. Vous nous avez demandé de justifier nos choix par la donnée. Alors nous "
         f"avons fait un vrai test, pas un exemple choisi après coup. Nous avons pris les {F['bench_n']} mangas, "
         "webtoons et manhua les plus suivis parus entre 2018 et 2022, et nous avons rejoué le radar mois par mois, "
         "avec seulement ce qu'on savait à l'époque. [Les règles ont été écrites et publiées sur GitHub avant de "
         "récupérer les données : impossible de les ajuster après coup.] Résultat : le radar repère "
         f"{F['seen']} des {F['adapted']} adaptations, en médiane {F['lead']} mois avant leur annonce. Deux ans et "
         "demi d'avance : le temps d'optionner une histoire quand elle coûte encore peu. Mais soyons honnêtes : pour "
         f"dire laquelle sera adaptée, il fait à peine mieux que le hasard, {dec(F['oe_live'], 'fr')} fois. Le buzz "
         "construit le vivier, il ne choisit pas. Nous avons donc testé sept variantes. Une seule fait mieux à coup "
         "sûr : une histoire qui accélère alors que sa communauté est déjà dans la moitié la plus suivie de son "
         f"format. {dec(F['oe_big'], 'fr')} fois mieux que le hasard, et deux fois plus d'alertes par mois pour une "
         "future adaptation. C'est notre étoile prioritaire. [Et en comptant aussi les séries et films en prises de "
         "vues réelles, la conclusion ne change pas.]"),
        (8, "Gabriel", "0:40", "Pourquoi est-ce une vraie opportunité pour Mediawan ? Parce que ce temps d'avance "
         "porte sur des histoires que les grandes plateformes regardent peu : des webtoons coréens, des manhua chinois, "
         "des séries étrangères. Un exemple : Homeland, l'une des séries américaines les plus connues, était au départ "
         "une série israélienne, Hatufim. Cette semaine, une nouvelle série israélienne, The Escape, est la deuxième "
         "page la plus lue de Wikipedia en hébreu, et n'a toujours pas de page en anglais : hors d'Israël, le grand "
         "public ne la connaît pas encore. C'est le moment où des droits de remake coûtent le moins. D'ici la finale du "
         "11 décembre, nous voulons construire avec vous le top 10 commenté : pour chaque histoire, pourquoi elle, qui "
         "appeler et sous quel format."),
        (9, "Gabriel", "0:10", "Une question pour vous : quels genres vos labels cherchent-ils ? Le radar les fera "
         "remonter. Merci, nous sommes prêts pour vos questions."),
    ],
    "en": [
        (1, "Christine", "0:15", "Hello. We are Team 21: Christine, Fiona, Gabin and Gabriel. This is Story Radar: it "
         "spots the stories on the rise, before their rights get expensive."),
        (2, "Christine", "0:40", "On 27 November, you gave us nine remarks. Here they are. Narrow our scope. Say which "
         "genres we are looking for. Back our choices with data. Show what works right now, what has worked, and what "
         "the user will find. Search differently for each type of story. Look at Letterboxd. And above all, show the "
         "real opportunity for Mediawan. Each of the next slides answers one of them: you will see it in the top left "
         "corner. Fiona?"),
        (3, "Fiona", "0:35", f"Thank you, Christine. First, narrowing the scope. The radar serves one decision only: "
         f"which story to option before its rights get expensive. This week it tracks {F['n']} stories. It brings out "
         f"{F['act']} to handle now, and {F['prio']} priority ones, marked with a star. On Monday morning, the "
         f"development team does not have {F['n']} stories to read: it has {F['prio']}, then {F['act']}. [And each "
         "format can be switched off in the settings.]"),
        (4, "Fiona", "0:40", f"What the user finds is one page per story. Here is the first priority one: All-Class "
         f"Awakening, a Chinese manhua. The page says why: {F['demo_growth']} percent more fans in three months, top of "
         f"its format {F['demo_hot']} months out of 4, and still no English Wikipedia page. It shows what worked "
         f"before: its twins, like {F['twin']}, which the radar would have flagged {F['twin_lead']} months before its "
         f"anime. And it says who to call: the original publisher, {F['demo_pub']}, and those who already bought the "
         "English rights. Gabin?"),
        (5, "Gabin", "0:45", "Thank you, Fiona. You told us to search differently for each type of story. So each "
         "format has its own source and signal. Webtoons, manga, manhua, light novels and anime: the fans gained on "
         "AniList in 90 days. Books: Open Library readers. Foreign series and films: their audience at home, on "
         "Wikipedia in their own language. Letterboxd has no open access: this is how we listen to film audiences. And "
         "each story is only compared with stories of its own format, with three questions: is it accelerating, is it "
         "spreading, and does the mainstream still ignore it?"),
        (6, "Gabin", "0:35", "Next, genres. On Wikidata, we counted the films and series based on a book, a manga or a "
         "webtoon. Over the last three years, compared with the three before, action is up 19 percent and science "
         "fiction 15 percent. Thrillers are down 43 percent. What we look for: genres still rare on screen, but "
         "rising. And your teams can tick their target genres: the radar brings them up. Gabriel?"),
        (7, "Gabriel", "1:05", f"Thank you, Gabin. You asked us to back our choices with data. So we ran a real test, "
         f"not an example picked afterwards. We took the {F['bench_n']} most followed manga, webtoons and manhua "
         "published between 2018 and 2022, and replayed the radar month by month, with only what was known at the "
         "time. [The rules were written and published on GitHub before we fetched the data: no way to tune them "
         f"afterwards.] The result: the radar flags {F['seen']} of the {F['adapted']} adaptations, a median of "
         f"{F['lead']} months before their announcement. Two and a half years ahead: time to option a story while it "
         "is still cheap. But let us be honest: to tell which one will be adapted, it is barely better than chance, "
         f"{dec(F['oe_live'], 'en')} times. The buzz builds the pool; it does not choose. So we tested seven variants. "
         "Only one does better for sure: a story that accelerates while its community is already in the most "
         f"followed half of its format. {dec(F['oe_big'], 'en')} times better than chance, and twice as many alerts "
         "a month for a future adaptation. That is our priority star. [And counting live-action series and films "
         "too, the conclusion does not change.]"),
        (8, "Gabriel", "0:40", "Why is this a real opportunity for Mediawan? Because this head start is on stories "
         "that the big platforms rarely look at: Korean webtoons, Chinese manhua, foreign series. One example: "
         "Homeland, one of the best-known American series, started as an Israeli series, Hatufim. This week, a new "
         "Israeli series, The Escape, is the second most read page on Hebrew Wikipedia, and still has no English "
         "page: outside Israel, the mainstream does not know it yet. That is when remake rights cost the least. By the "
         "final on 11 December, we want to build the commented top 10 with you: for each story, why it, who to call "
         "and in which format."),
        (9, "Gabriel", "0:10", "One question for you: which genres are your labels looking for? The radar will bring "
         "them up. Thank you, we are ready for your questions."),
    ],
}

# likely questions: (who answers first, question, short answer)
QA = {
    "fr": [
        ("Gabriel", "Si le radar fait à peine mieux que le hasard, à quoi sert-il ?",
         f"Il repère tôt : {F['seen']} adaptations sur {F['adapted']}, {F['lead']} mois avant. Il réduit {F['n']} "
         f"histoires à {F['act']}, puis {F['prio']}. Le choix final reste humain (lecture, droits, catalogue), et "
         f"l'étoile, testée, fait {dec(F['oe_big'], 'fr')} fois mieux que le hasard."),
        ("Fiona", "Vous deviez réduire, et vous suivez huit formats ?",
         "Une seule décision et une liste courte. Les formats sont des réglages : l'équipe coupe ceux qui ne "
         "l'intéressent pas, en un clic."),
        ("Gabin", "Pourquoi pas TikTok, Letterboxd ou Wattpad ?",
         "Pas d'accès public ouvert pour ce type de projet, et récupérer leurs pages irait contre leurs conditions "
         "d'utilisation. Nous passons par des sources ouvertes : AniList, Open Library, Wikipedia, Wikidata."),
        ("Gabin", "Comment mesurez-vous l'audience d'une série étrangère ?",
         "Les vues de sa page Wikipedia dans sa langue, cumulées mois après mois, et sa place parmi les 1 000 pages "
         "les plus lues ; sa notoriété mondiale, par sa page en anglais."),
        ("Fiona", "Comment savez-vous si les droits sont libres ?",
         "Nous ne le savons pas à coup sûr : la fiche liste les adaptations annoncées (Wikidata), les annonces de "
         "contrat dans la presse professionnelle et les licences étrangères (MangaUpdates). Le juridique confirme."),
        ("Gabriel", "Combien de fausses alertes ?",
         "Sur le grand banc, la règle seule sonne pour 230 témoins sur 354 ; avec l'étoile, 52 sur 354. C'est pour "
         "cela que l'étoile passe en premier."),
        ("Gabriel", "Concrètement, « 1,4 fois mieux que le hasard », ça veut dire quoi ?",
         "Sur les mangas du banc, 21 des 30 histoires marquées d'une étoile ont été adaptées, soit 70 %, contre 51 % "
         "pour l'ensemble des mangas. Sur les webtoons, 4 sur 30, soit 13 %, contre 7 %. On compare chaque format à "
         "son propre hasard, sinon une règle qui sonne surtout pour les mangas paraîtrait meilleure qu'elle n'est."),
        ("Gabriel", "Pourquoi la date de l'annonce, et pas celle du contrat ?",
         "Les options sont rarement publiques ; l'annonce, elle, est datée. Pour un anime, c'est le jour où AniList "
         "crée sa fiche, et une alerte ne compte que si elle arrive au moins 3 mois avant. Les options étant souvent "
         "signées plus tôt, nos 30 mois d'avance sont un maximum, pas une promesse."),
        ("Gabriel", "Comment savoir que vous n'avez pas ajusté les règles pour avoir de bons résultats ?",
         "Les huit règles et leurs seuils ont été publiés sur GitHub (commit daté du 1er décembre) avant de "
         "récupérer les données du banc. Et nous montrons aussi les variantes qui ne marchent pas."),
        ("Gabin", "D'où viennent les chiffres des genres ?",
         "De Wikidata : les films et séries dont l'œuvre d'origine est un livre, un manga ou un webtoon, comptés par "
         "année et par genre."),
        ("Christine", "Qu'est-ce que ça coûte, et qui le fait tourner ?",
         "Rien : des données publiques, sans clé ni abonnement. Une collecte par semaine, environ 30 minutes, lancée "
         "d'un bouton dans l'interface."),
        ("Christine", "Et les données personnelles ?",
         "Aucune : uniquement des chiffres publics agrégés (fans, vues, lecteurs)."),
        ("Gabriel", "Les anime, séries et films sont-ils testés ?",
         "Pas encore : un remake n'a pas de date publique fiable. C'est un repérage, sans étoile, et nous le disons."),
    ],
    "en": [
        ("Gabriel", "If the radar is barely better than chance, what is it for?",
         f"It spots early: {F['seen']} of {F['adapted']} adaptations, {F['lead']} months ahead. It narrows {F['n']} "
         f"stories to {F['act']}, then {F['prio']}. The final choice stays human (reading, rights, catalogue), and the "
         f"star, tested, is {dec(F['oe_big'], 'en')} times better than chance."),
        ("Fiona", "You were told to narrow down, and you track eight formats?",
         "One decision and a short list. Formats are settings: the team switches off the ones it does not want, in "
         "one click."),
        ("Gabin", "Why not TikTok, Letterboxd or Wattpad?",
         "No open public access for this kind of project, and scraping their pages would break their terms of use. "
         "We use open sources: AniList, Open Library, Wikipedia, Wikidata."),
        ("Gabin", "How do you measure a foreign series' audience?",
         "The views of its Wikipedia page in its own language, added up month after month, and its rank among the "
         "1,000 most read pages; its global awareness, through its English page."),
        ("Fiona", "How do you know whether the rights are free?",
         "Not for sure: the page lists announced adaptations (Wikidata), deal announcements in the trade press and "
         "foreign licences (MangaUpdates). Legal confirms."),
        ("Gabriel", "How many false alarms?",
         "On the large bench, the rule alone fires for 230 of 354 controls; with the star, 52 of 354. That is why the "
         "star comes first."),
        ("Gabriel", "In practice, what does “1.4 times better than chance” mean?",
         "Among the bench's manga, 21 of the 30 stories with a star were adapted, 70%, against 51% for all manga. "
         "Among webtoons, 4 of 30, 13%, against 7%. Each format is compared with its own chance level; otherwise a "
         "rule firing mostly for manga would look better than it is."),
        ("Gabriel", "Why the announcement date, not the deal date?",
         "Options are rarely public; announcements are dated. For an anime, it is the day AniList creates its entry, "
         "and an alert only counts if it comes at least 3 months earlier. Options are often signed earlier, so our "
         "30 months ahead are a maximum, not a promise."),
        ("Gabriel", "How do we know you did not tune the rules to get good results?",
         "The eight rules and their thresholds were published on GitHub (commit dated 1 December) before the bench's "
         "data was fetched. And we also show the variants that do not work."),
        ("Gabin", "Where do the genre figures come from?",
         "Wikidata: films and series whose source work is a book, a manga or a webtoon, counted by year and genre."),
        ("Christine", "What does it cost, and who runs it?",
         "Nothing: public data, no key, no subscription. One collection a week, about 30 minutes, started from a "
         "button in the interface."),
        ("Christine", "What about personal data?", "None: only aggregated public figures (fans, views, readers)."),
        ("Gabriel", "Are anime, series and films tested?",
         "Not yet: a remake has no reliable public date. It is a scouting aid, without the star, and we say so."),
    ],
}
ROLES = {
    "fr": [("Christine", "le marché, le coût, les données personnelles"),
           ("Fiona", "la décision, l'utilisateur, les droits, le périmètre"),
           ("Gabin", "les sources, la méthode, les genres"),
           ("Gabriel", "les tests, les chiffres, la fiabilité, la suite")],
    "en": [("Christine", "the market, the cost, personal data"),
           ("Fiona", "the decision, the user, rights, the scope"),
           ("Gabin", "sources, the method, genres"),
           ("Gabriel", "tests, figures, reliability, next steps")],
}
SPEAKER_COLOR = {"Christine": "#FF5A4E", "Fiona": "#8E74C2", "Gabin": "#2E9E6A", "Gabriel": "#E9A23B"}


# ---- pictures and data for the deck ---------------------------------------------------------------
def data_url(path: Path, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def jpeg_url(path: Path, width: int, quality: int = 82) -> tuple[str, int, int]:
    from PIL import Image
    im = Image.open(path).convert("RGB")
    h = round(im.height * width / im.width)
    im = im.resize((width, h), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
    return f"data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode('ascii')}", width, h


def sectors_and_blips(labels: dict) -> tuple[list, list]:
    """The radar's beacons (stories not adapted yet), as on the interface: three sectors, the
    closer to the centre and the taller, the higher the score."""
    rows = [s for s in radar["stories"] if s["py"]["status"] != "Already adapted"]
    groups = [("comics", lambda f: f != "Book" and f not in SCREEN), ("screen", lambda f: f in SCREEN),
              ("books", lambda f: f == "Book")]
    n = {g: sum(1 for s in rows if test(s["format"])) for g, test in groups}
    gap = 14
    free = 360 - gap * len(groups)
    w = {g: n[g] ** 0.5 for g, _ in groups}
    at, secs = gap / 2, []
    for g, test in groups:
        span = free * w[g] / sum(w.values())
        secs.append({"id": g, "from": at, "span": span, "label": labels[g], "test": test})
        at += span + gap
    code = {"Act now": 0, "Prepare": 1, "Watch": 2}
    blips = []
    for s in rows:
        sec = next(x for x in secs if x["test"](s["format"]))
        t = (zlib.crc32(s["id"].encode()) % 997) / 997
        blips.append([round(sec["from"] + t * sec["span"], 2), round(s["py"]["score"]), code[s["py"]["status"]],
                      1 if s["py"].get("priority") else 0])
    return [{k: v for k, v in x.items() if k != "test"} for x in secs], blips


def genre_rows(lang: str) -> list[tuple[str, float, int]]:
    g = radar["genresScreen"]["genres"]
    names = GENRES.get(lang, {})
    rows = [(names.get(k, k), v["trend"] - 1, v["recent"]) for k, v in g.items() if v["recent"] + v["before"] >= 20]
    return sorted(rows, key=lambda r: -r[1])


# ---- the deck -------------------------------------------------------------------------------------
CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%;background:#06040b;overflow:hidden;color:#EDE9F6;
  font-family:"Segoe UI Variable Display","Segoe UI",system-ui,-apple-system,"Helvetica Neue",Arial,sans-serif;
  -webkit-font-smoothing:antialiased}
#stage{position:absolute;left:50%;top:50%;width:1600px;height:900px;transform-origin:center center;overflow:hidden;
  background:radial-gradient(1100px 650px at 82% 12%,rgba(91,63,140,.38),transparent 62%),
    radial-gradient(900px 600px at 0% 100%,rgba(255,90,78,.13),transparent 60%),#0E0B16}
#stage:after{content:"";position:absolute;inset:0;pointer-events:none;
  background-image:linear-gradient(rgba(255,255,255,.025) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.025) 1px,transparent 1px);
  background-size:64px 64px;mask-image:radial-gradient(circle at 50% 40%,#000 30%,transparent 80%)}
.slide{position:absolute;inset:0;padding:64px 96px 90px;opacity:0;visibility:hidden;
  transition:opacity .55s ease,transform .55s ease,visibility 0s linear .55s;transform:scale(1.015);z-index:1}
.slide.on{opacity:1;visibility:visible;transform:none;transition:opacity .55s ease,transform .55s ease;z-index:2}
.slide.off{visibility:visible;opacity:0;transform:scale(.985)}
.num{font-family:Bahnschrift,"Segoe UI Variable Display","Segoe UI",system-ui,sans-serif;font-variant-numeric:tabular-nums}
h1{font-size:132px;line-height:.9;font-weight:800;letter-spacing:-.035em}
h2{font-size:54px;line-height:1.06;font-weight:760;letter-spacing:-.02em;max-width:1340px}
b{font-weight:700}
.eyebrow{font-size:17px;font-weight:700;letter-spacing:.18em;text-transform:uppercase;color:#FF5A4E}
.tag{display:inline-flex;flex-wrap:wrap;gap:8px 14px;align-items:center;font-size:18px;color:#DCD6EA;
  background:rgba(255,255,255,.045);border:1px solid rgba(207,200,224,.16);padding:8px 18px;border-radius:999px;margin-bottom:24px}
.tag em{font-style:normal;color:#FF5A4E;font-weight:700;letter-spacing:.12em;text-transform:uppercase;font-size:12.5px}
.tag q{quotes:none}
.tag q+q:before{content:"\\00b7";margin:0 10px 0 -4px;color:#6B6680}
.muted{color:#A79FBF}
.a{opacity:0}
.slide.on .a{animation:rise .8s cubic-bezier(.2,.7,.2,1) var(--d,0s) both}
.slide.on .pop{animation-name:pop}
@keyframes rise{from{opacity:0;transform:translateY(26px)}to{opacity:1;transform:none}}
@keyframes pop{0%{opacity:0;transform:scale(.6)}70%{opacity:1;transform:scale(1.06)}100%{opacity:1;transform:none}}
#hud{position:absolute;left:0;right:0;bottom:0;height:56px;z-index:5;display:flex;align-items:center;
  justify-content:space-between;padding:0 40px;font-size:14px;color:#8E86A6;pointer-events:none}
#hud .brand{display:flex;align-items:center;gap:10px;font-weight:600;letter-spacing:.04em}
#hud .brand img{width:22px;height:22px}
#bar{position:absolute;left:0;bottom:0;height:3px;background:linear-gradient(90deg,#FF5A4E,#8E74C2);
  transition:width .5s ease;width:0}
#keys{position:absolute;left:50%;bottom:18px;transform:translateX(-50%);font-size:13px;color:#6B6680;
  transition:opacity 1s;z-index:6;pointer-events:none}
#keys.gone{opacity:0}
/* 1 */
.s1 canvas,.s9 canvas{position:absolute;left:0;top:0}
.s1 .txt{position:absolute;left:96px;top:150px;width:640px;z-index:2}
.s1 h1{margin:22px 0 26px;background:linear-gradient(100deg,#fff 30%,#CFC8E0 60%,#FF5A4E 100%);
  -webkit-background-clip:text;background-clip:text;color:transparent}
.s1 .lead{font-size:30px;line-height:1.3;color:#DCD6EA;max-width:540px}
.s1 .team{margin-top:42px;font-size:19px;color:#A79FBF;line-height:1.7}
.s1 .case{display:flex;align-items:center;gap:16px;margin-top:28px;font-size:16px;color:#8E86A6}
.s1 .case img{height:30px;background:#fff;border-radius:8px;padding:6px 10px}
/* 2 */
.s2 .wall{display:flex;flex-wrap:wrap;gap:16px 18px;margin-top:40px;max-width:1380px}
.s2 .chip{font-size:28px;font-weight:600;padding:16px 26px;border-radius:18px;background:rgba(255,255,255,.05);
  border:1px solid rgba(207,200,224,.18);color:#F2EFF8}
.s2 .chip:before{content:"\\201C";color:#FF5A4E;margin-right:6px;font-weight:800}
.s2 .chip:nth-child(3n+2){background:rgba(142,116,194,.14);border-color:rgba(142,116,194,.35)}
.s2 .chip:nth-child(3n){background:rgba(255,90,78,.09);border-color:rgba(255,90,78,.3)}
.s2 .chip.hot{background:linear-gradient(120deg,rgba(255,90,78,.28),rgba(142,116,194,.22));border-color:rgba(255,90,78,.6)}
.s2 .answer{margin-top:46px;font-size:34px;line-height:1.35;max-width:1300px;padding-left:28px;border-left:5px solid #FF5A4E}
.s2 .answer b{color:#fff;background:linear-gradient(transparent 62%,rgba(255,90,78,.35) 62%)}
.s2 .hint{margin-top:18px;font-size:19px}
/* 3 */
.s3 .grid{display:grid;grid-template-columns:520px 1fr;gap:56px;margin-top:34px;align-items:center}
.s3 .ct{display:flex;align-items:center;gap:22px;margin-bottom:26px}
.s3 .ct .num{font-size:120px;font-weight:700;line-height:.9;min-width:220px;text-align:right}
.s3 .ct span:last-child{font-size:24px;line-height:1.25;color:#DCD6EA}
.s3 .c1 .num{color:#CFC8E0}.s3 .c2 .num{color:#FF5A4E}.s3 .c3 .num{color:#E9A23B}
.s3 .dots{display:grid;grid-template-columns:repeat(29,1fr);gap:9px;width:760px}
.s3 .dots i{display:block;width:17px;height:17px;border-radius:50%;background:#8E74C2;opacity:0;transform:scale(.3)}
.s3.on .dots i{animation:dIn .45s calc(var(--k) * 2ms) forwards}
.s3.on .dots i.o{animation:dIn .45s calc(var(--k) * 2ms) forwards,dDim .9s 2.3s forwards}
.s3.on .dots i.x{animation:dIn .45s calc(var(--k) * 2ms) forwards,dAct .7s 2.3s forwards}
.s3.on .dots i.p{animation:dIn .45s calc(var(--k) * 2ms) forwards,dAct .7s 2.3s forwards,dPrio .9s 3.9s forwards}
@keyframes dIn{to{opacity:.75;transform:none}}
@keyframes dDim{to{opacity:.12;transform:scale(.55);background:#5B3F8C}}
@keyframes dAct{to{opacity:1;transform:scale(1.15);background:#FF5A4E;box-shadow:0 0 14px rgba(255,90,78,.85)}}
@keyframes dPrio{to{opacity:1;transform:scale(2.1);background:#E9A23B;box-shadow:0 0 24px 4px rgba(233,162,59,.9)}}
.s3 .foot{position:absolute;left:96px;bottom:92px;font-size:20px}
/* 4 */
.s4 .grid{display:grid;grid-template-columns:1fr 560px;gap:60px;margin-top:6px}
.s4 ol{list-style:none;counter-reset:c;margin-top:22px}
.s4 li{counter-increment:c;position:relative;padding:14px 22px 14px 76px;margin-bottom:12px;border-radius:18px;
  border:1px solid rgba(207,200,224,.14);background:rgba(255,255,255,.03);cursor:pointer;transition:all .5s ease;opacity:.45}
.s4 li:before{content:counter(c);position:absolute;left:20px;top:15px;width:38px;height:38px;border-radius:50%;
  display:grid;place-items:center;font-weight:800;font-size:19px;background:rgba(142,116,194,.25);color:#CFC8E0;transition:all .5s}
.s4 li b{display:block;font-size:24px;margin-bottom:4px}
.s4 li span{font-size:19px;line-height:1.35;color:#CFC8E0}
.s4[data-st="1"] li:nth-child(1),.s4[data-st="2"] li:nth-child(2),.s4[data-st="3"] li:nth-child(3),
.s4[data-st="4"] li:nth-child(4){opacity:1;border-color:rgba(255,90,78,.55);background:rgba(255,90,78,.08);transform:translateX(10px)}
.s4[data-st="1"] li:nth-child(1):before,.s4[data-st="2"] li:nth-child(2):before,.s4[data-st="3"] li:nth-child(3):before,
.s4[data-st="4"] li:nth-child(4):before{background:#FF5A4E;color:#fff;box-shadow:0 0 20px rgba(255,90,78,.7)}
.s4 .phone{position:relative;width:560px;height:740px;margin-top:-34px;border-radius:30px;padding:14px;
  background:linear-gradient(160deg,#2a2240,#120e1d);box-shadow:0 40px 90px rgba(0,0,0,.55),0 0 0 1px rgba(207,200,224,.18) inset}
.s4 .screen{width:100%;height:100%;border-radius:20px;overflow:hidden;position:relative}
.s4 .screen img{display:block;width:532px;transition:transform 1.4s cubic-bezier(.6,0,.2,1)}
.s4 .caption{margin-top:4px;font-size:15px}
.s5 .qs .intro{flex-basis:100%;margin-bottom:2px}
/* 5 */
.s5 .tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-top:8px}
.s5 .tile{border-radius:18px;padding:18px 20px 18px;background:rgba(255,255,255,.035);border:1px solid rgba(207,200,224,.14);
  border-top:4px solid #8E74C2;min-height:150px}
.s5 .tile.books{border-top-color:#CFC8E0}.s5 .tile.screen{border-top-color:#FF5A4E}
.s5 .tile b{display:block;font-size:27px;margin-bottom:8px}
.s5 .tile .src{font-size:16px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#FF8A80}
.s5 .tile.comics .src,.s5 .tile.books .src{color:#B9A6E6}
.s5 .tile .sig{font-size:19px;color:#DCD6EA;margin-top:6px;line-height:1.3}
.s5 .tile .where{font-size:15px;color:#8E86A6;margin-top:6px}
.s5 .lb{margin-top:20px;font-size:21px;line-height:1.4;padding:14px 22px;border-radius:14px;
  background:rgba(255,90,78,.08);border:1px dashed rgba(255,90,78,.45);max-width:1400px}
.s5 .qs{display:flex;align-items:center;gap:14px;margin-top:22px;font-size:21px;flex-wrap:wrap}
.s5 .qs .q{padding:10px 18px;border-radius:999px;background:rgba(142,116,194,.18);border:1px solid rgba(142,116,194,.45);font-weight:600}
.s5 .qs .q i{font-style:normal;color:#FF5A4E;margin-right:8px;font-weight:800}
.s5 .qs .arrow{color:#FF5A4E;font-size:28px}
.s5 .qs .res{font-weight:700;color:#fff}
/* 6 */
.s6 .sub{font-size:20px;margin-top:12px}
.s6 .grid{display:grid;grid-template-columns:1fr 360px;gap:50px;margin-top:30px}
.s6 .row{display:grid;grid-template-columns:230px 330px 2px 330px 80px;align-items:center;height:42px}
.s6 .row .lab{text-align:right;padding-right:18px;font-size:21px;color:#DCD6EA}
.s6 .row .axis{height:42px;background:rgba(207,200,224,.35)}
.s6 .bar{height:22px;border-radius:6px;transform:scaleX(0)}
.s6 .neg .bar{margin-left:auto;background:linear-gradient(90deg,#FF5A4E,rgba(255,90,78,.45));transform-origin:right center}
.s6 .pos .bar{background:linear-gradient(90deg,rgba(46,158,106,.5),#3ACB89);transform-origin:left center}
.s6.on .bar{animation:grow .9s cubic-bezier(.2,.7,.2,1) var(--d,0s) forwards}
@keyframes grow{to{transform:scaleX(1)}}
.s6 .row .val{padding-left:14px;font-size:19px;font-weight:700}
.s6 .row.up .val{color:#3ACB89}.s6 .row.down .val{color:#FF8A80}
.s6 .row small{display:block;font-size:13px;font-weight:400;color:#8E86A6}
.s6 .side{align-self:center}
.s6 .side p{font-size:27px;line-height:1.35;margin-bottom:26px}
.s6 .side p b{color:#3ACB89}
.s6 .side .small{font-size:21px;color:#CFC8E0;padding:16px 20px;border-radius:14px;background:rgba(142,116,194,.15);border:1px solid rgba(142,116,194,.4)}
/* 7 */
.s7 .chips{display:flex;gap:12px;margin-top:20px;flex-wrap:wrap}
.s7 .chips span{font-size:18px;padding:8px 16px;border-radius:999px;background:rgba(255,255,255,.05);border:1px solid rgba(207,200,224,.2)}
.s7 .tl{position:relative;height:236px;margin-top:22px}
.s7 .tl svg{position:absolute;left:0;top:0}
.s7 .tl .path{stroke-dasharray:1400;stroke-dashoffset:1400}
.s7.on .tl .path{animation:draw 1.8s .5s cubic-bezier(.5,0,.2,1) forwards}
@keyframes draw{to{stroke-dashoffset:0}}
.s7 .big{position:absolute;left:50%;top:6px;transform:translateX(-50%);text-align:center}
.s7 .big .num{font-size:96px;font-weight:700;color:#fff;line-height:1}
.s7 .big .num small{font-size:40px;margin-left:8px;color:#CFC8E0}
.s7 .big div{font-size:20px;color:#CFC8E0}
.s7 .ends{position:absolute;top:176px;left:0;right:0;display:flex;justify-content:space-between;font-size:20px;font-weight:600}
.s7 .ends span:first-child{color:#FF8A80}
.s7 .seen{position:absolute;top:208px;left:0;right:0;text-align:center;font-size:21px;color:#DCD6EA}
.s7 .cmp{margin-top:30px}
.s7 .cmp h3{font-size:22px;color:#CFC8E0;font-weight:600;margin-bottom:14px}
.s7 .cr{display:grid;grid-template-columns:390px 1fr;align-items:center;gap:24px;margin-bottom:12px}
.s7 .cr .who{font-size:22px;text-align:right}
.s7 .track{position:relative;height:50px}
.s7 .track .fill{position:absolute;left:0;top:7px;height:36px;border-radius:8px;transform:scaleX(0);transform-origin:left center}
.s7.on .track .fill{animation:grow 1.1s cubic-bezier(.2,.7,.2,1) var(--d,0s) forwards}
.s7 .track .lbl{position:absolute;top:7px;height:36px;display:flex;align-items:center;gap:12px;padding-left:14px;font-size:21px;white-space:nowrap}
.s7 .track .lbl .num{font-size:34px;font-weight:700}
.s7 .chance{position:absolute;top:-6px;bottom:-6px;width:2px;background:repeating-linear-gradient(#CFC8E0 0 6px,transparent 6px 11px)}
.s7 .chance span{position:absolute;top:-26px;left:-24px;font-size:14px;color:#A79FBF;width:60px;text-align:center}
.s7 .foot{position:absolute;left:96px;bottom:90px;font-size:18px}
/* 8 */
.s8 .cards{display:grid;grid-template-columns:repeat(3,1fr);gap:24px;margin-top:40px}
.s8 .card{border-radius:24px;padding:30px 30px 34px;background:rgba(255,255,255,.04);border:1px solid rgba(207,200,224,.16);min-height:330px}
.s8 .card .num{font-size:78px;font-weight:700;line-height:1;margin-bottom:18px;color:#fff}
.s8 .card:nth-child(1) .num{color:#FF5A4E}.s8 .card:nth-child(2) .num{color:#B9A6E6;font-family:inherit;font-weight:800;letter-spacing:-.02em}
.s8 .card:nth-child(3) .num{color:#E9A23B}
.s8 .card p{font-size:23px;line-height:1.42;color:#DCD6EA}
.s8 .next{margin-top:34px;font-size:27px;padding:20px 28px;border-radius:18px;
  background:linear-gradient(110deg,rgba(255,90,78,.16),rgba(142,116,194,.14));border:1px solid rgba(255,90,78,.35);display:inline-block}
/* 9 */
.s9 .txt{position:absolute;left:0;right:0;top:110px;text-align:center;z-index:2}
.s9 h1{font-size:150px}
.s9 .q{font-size:32px;line-height:1.35;max-width:1100px;margin:28px auto 0;color:#DCD6EA}
.s9 .q b{color:#fff}
.s9 .team{margin-top:18px;text-align:center;font-size:19px;color:#A79FBF}
/* notes */
#notes{position:fixed;left:0;right:0;bottom:0;max-height:46vh;overflow:auto;z-index:20;transform:translateY(105%);
  transition:transform .35s ease;background:rgba(12,9,20,.96);border-top:2px solid #FF5A4E;padding:18px 28px 22px;
  font-size:19px;line-height:1.5;color:#EDE9F6}
#notes.open{transform:none}
#notes .top{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;font-size:15px;color:#A79FBF}
#notes .who{font-weight:800;font-size:17px;letter-spacing:.04em}
#notes #clock{font-family:Bahnschrift,"Segoe UI",sans-serif;font-size:20px;color:#fff}
.note-src{display:none}
"""

JS = r"""
(function () {
  var stage = document.getElementById('stage');
  var slides = [].slice.call(document.querySelectorAll('.slide'));
  var bar = document.getElementById('bar'), numEl = document.getElementById('num');
  var notes = document.getElementById('notes'), nbody = document.getElementById('nbody');
  var clock = document.getElementById('clock'), keys = document.getElementById('keys');
  var cur = 0, started = 0, stepTimer = null;
  function fit() {
    var s = Math.min(window.innerWidth / 1600, window.innerHeight / 900);
    stage.style.transform = 'translate(-50%,-50%) scale(' + s + ')';
  }
  window.addEventListener('resize', fit); fit();
  setTimeout(function () { keys.className = 'gone'; }, 7000);

  function countUp(el) {
    var to = +el.getAttribute('data-count'), delay = 1000 * (+(el.getAttribute('data-delay') || 0));
    var suffix = el.getAttribute('data-suffix') || '', t0 = null;
    el.textContent = '0' + suffix;
    setTimeout(function () {
      function step(ts) {
        if (!t0) t0 = ts;
        var p = Math.min(1, (ts - t0) / 1100);
        el.textContent = Math.round(to * (1 - Math.pow(1 - p, 3))) + suffix;
        if (p < 1) requestAnimationFrame(step);
      }
      requestAnimationFrame(step);
    }, delay);
  }
  function setStage(el, k) { el.setAttribute('data-st', k); var img = el.querySelector('.screen img');
    if (img) img.style.transform = 'translateY(' + (-(+img.getAttribute('data-y' + k) || 0)) + 'px)'; }
  function enter(el) {
    [].forEach.call(el.querySelectorAll('[data-count]'), countUp);
    clearInterval(stepTimer);
    if (el.classList.contains('s4')) {
      var k = 1; setStage(el, 1);
      stepTimer = setInterval(function () { k = k % 4 + 1; setStage(el, k); }, 6500);
    }
  }
  function show(i) {
    i = Math.max(0, Math.min(slides.length - 1, i));
    var old = slides[cur];
    if (i !== cur) {
      old.classList.remove('on'); old.classList.add('off');
      setTimeout(function () { old.classList.remove('off'); }, 600);
    }
    cur = i;
    var el = slides[i];
    el.classList.remove('on'); void el.offsetWidth; el.classList.add('on');
    if (i > 0 && !started) started = Date.now();
    bar.style.width = (100 * (i + 1) / slides.length) + '%';
    numEl.textContent = (i + 1) + ' / ' + slides.length;
    var src = el.querySelector('.note-src'); nbody.innerHTML = src ? src.innerHTML : '';
    if (window.history && history.replaceState) history.replaceState(null, '', '#' + (i + 1));
    enter(el);
  }
  setInterval(function () {
    if (!started) { clock.textContent = '0:00'; return; }
    var s = Math.floor((Date.now() - started) / 1000);
    clock.textContent = Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2);
  }, 500);
  document.addEventListener('keydown', function (e) {
    var k = e.key;
    if (k === 'ArrowRight' || k === 'PageDown' || k === ' ' || k === 'Enter') { e.preventDefault(); show(cur + 1); }
    else if (k === 'ArrowLeft' || k === 'PageUp' || k === 'Backspace') { e.preventDefault(); show(cur - 1); }
    else if (k === 'Home') show(0);
    else if (k === 'End') show(slides.length - 1);
    else if (k === 'f' || k === 'F') {
      if (!document.fullscreenElement) { if (document.documentElement.requestFullscreen) document.documentElement.requestFullscreen(); }
      else if (document.exitFullscreen) document.exitFullscreen();
    }
    else if (k === 'n' || k === 'N') notes.classList.toggle('open');
    else if (k === 'r' || k === 'R') { started = Date.now(); }
  });
  document.addEventListener('click', function (e) {
    var li = e.target.closest ? e.target.closest('.s4 li') : null;
    if (li) {
      var el = slides[cur], k = [].indexOf.call(li.parentNode.children, li) + 1;
      clearInterval(stepTimer); setStage(el, k); return;
    }
    if (e.target.closest && e.target.closest('#notes')) return;
    show(cur + (e.clientX < window.innerWidth * 0.18 ? -1 : 1));
  });
  var x0 = null;
  document.addEventListener('touchstart', function (e) { x0 = e.touches[0].clientX; }, { passive: true });
  document.addEventListener('touchend', function (e) {
    if (x0 === null) return;
    var dx = e.changedTouches[0].clientX - x0; x0 = null;
    if (Math.abs(dx) > 50) { e.preventDefault(); show(cur + (dx < 0 ? 1 : -1)); }
  });

  // the radar: beacons as tall as their score, closer to the centre when higher, turning slowly
  var BL = JSON.parse(document.getElementById('blips').textContent);
  var COL = ['255,90,78', '142,116,194', '207,200,224'];
  function radar(canvas, o) {
    var g = canvas.getContext('2d'), dpr = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = o.w * dpr; canvas.height = o.h * dpr;
    canvas.style.width = o.w + 'px'; canvas.style.height = o.h + 'px';
    var labs = [].slice.call(document.querySelectorAll(o.labels)).map(function (e) {
      return { t: e.textContent, a: (+e.getAttribute('data-a')) * Math.PI / 180,
               s: (+e.getAttribute('data-s')) * Math.PI / 180 }; });
    return function (now) {
      var t = now / 1000, R = o.r, cx = o.cx, cy = o.cy, tilt = o.tilt, hMax = R * 0.62;
      var phi = -0.5 + t * 0.045, sweep = (t * 1.15) % (2 * Math.PI);
      g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, o.w, o.h);
      function P(a, d) {
        var u = d * R * Math.sin(a), w = -d * R * Math.cos(a);
        var uu = u * Math.cos(phi) - w * Math.sin(phi), ww = u * Math.sin(phi) + w * Math.cos(phi);
        return [cx + uu, cy + ww * tilt, uu, ww];
      }
      var grd = g.createRadialGradient(cx, cy, 0, cx, cy, R);
      grd.addColorStop(0, 'rgba(91,63,140,.22)'); grd.addColorStop(1, 'rgba(91,63,140,.03)');
      g.beginPath(); g.ellipse(cx, cy, R, R * tilt, 0, 0, 2 * Math.PI); g.fillStyle = grd; g.fill();
      [0.264, 0.448, 0.632, 0.816, 1].forEach(function (d, i) {
        g.beginPath(); g.ellipse(cx, cy, d * R, d * R * tilt, 0, 0, 2 * Math.PI);
        g.lineWidth = i === 4 ? 1.6 : 1; g.strokeStyle = i === 4 ? 'rgba(190,170,240,.42)' : 'rgba(190,170,240,.15)'; g.stroke();
      });
      g.setLineDash([5, 7]); g.strokeStyle = 'rgba(190,170,240,.22)';
      labs.forEach(function (l) { var p = P(l.s - 0.122, 1); g.beginPath(); g.moveTo(cx, cy); g.lineTo(p[0], p[1]); g.stroke(); });
      g.setLineDash([]);
      for (var k = 0; k < 28; k++) {
        var a0 = sweep - 1.0 + k / 28, a1 = a0 + 1 / 28 + 0.004;
        g.beginPath(); g.moveTo(cx, cy);
        g.lineTo(cx + R * Math.sin(a0), cy - R * Math.cos(a0) * tilt);
        g.lineTo(cx + R * Math.sin(a1), cy - R * Math.cos(a1) * tilt);
        g.closePath(); g.fillStyle = 'rgba(255,90,78,' + (0.16 * k / 28).toFixed(3) + ')'; g.fill();
      }
      g.beginPath(); g.moveTo(cx, cy); g.lineTo(cx + R * Math.sin(sweep), cy - R * Math.cos(sweep) * tilt);
      g.strokeStyle = 'rgba(255,90,78,.75)'; g.lineWidth = 2; g.stroke();
      var pts = BL.map(function (b) {
        var d = 0.08 + 0.92 * (1 - b[1] / 100), p = P(b[0] * Math.PI / 180, d);
        var wa = Math.atan2(p[2], -p[3]); if (wa < 0) wa += 2 * Math.PI;
        var diff = (sweep - wa + 4 * Math.PI) % (2 * Math.PI);
        return { x: p[0], y: p[1], z: p[3], h: hMax * Math.pow(b[1] / 100, 1.6), s: b[2], q: b[3],
                 glow: diff < 1.3 ? 1 - diff / 1.3 : 0 };
      }).sort(function (a, b) { return a.z - b.z; });
      pts.forEach(function (p) {
        var c = COL[p.s], top = p.y - p.h, al = (p.s === 2 ? 0.28 : 0.45) + 0.45 * p.glow;
        g.beginPath(); g.moveTo(p.x, p.y); g.lineTo(p.x, top);
        g.strokeStyle = 'rgba(' + c + ',' + al.toFixed(2) + ')'; g.lineWidth = p.s === 0 ? 2.2 : 1.3; g.stroke();
        var r = p.s === 0 ? 4.6 + 1.6 * Math.sin(t * 4 + p.x) : (p.s === 1 ? 3.2 : 2.4);
        r += 1.4 * p.glow;
        if (p.q) {
          g.beginPath(); g.arc(p.x, top, 15 + 4 * Math.sin(t * 3), 0, 2 * Math.PI);
          g.fillStyle = 'rgba(233,162,59,.18)'; g.fill();
          g.beginPath(); g.arc(p.x, top, 7, 0, 2 * Math.PI); g.fillStyle = '#E9A23B'; g.fill();
          g.lineWidth = 2; g.strokeStyle = '#fff'; g.stroke();
          return;
        }
        if (p.s === 0 || p.glow > 0.2) { g.shadowColor = 'rgba(' + c + ',.9)'; g.shadowBlur = p.s === 0 ? 14 : 8 * p.glow; }
        g.beginPath(); g.arc(p.x, top, r, 0, 2 * Math.PI);
        g.fillStyle = 'rgba(' + c + ',' + Math.min(1, al + 0.35).toFixed(2) + ')'; g.fill();
        g.shadowBlur = 0;
      });
      g.font = '700 15px "Segoe UI", system-ui, sans-serif'; g.textAlign = 'center';
      labs.forEach(function (l) {
        var p = P(l.a, 1.13), half = g.measureText(l.t).width / 2 + 12;
        var x = Math.max(o.lx0 + half, Math.min(o.w - half, p[0]));
        g.lineWidth = 6; g.strokeStyle = 'rgba(14,11,22,.9)';
        g.strokeText(l.t, x, p[1] + 5); g.fillStyle = 'rgba(220,214,234,.92)'; g.fillText(l.t, x, p[1] + 5);
      });
      g.beginPath(); g.arc(cx, cy, 4, 0, 2 * Math.PI); g.fillStyle = '#fff'; g.fill();
    };
  }
  var draw1 = radar(document.getElementById('cv1'), { w: 1600, h: 900, cx: 1120, cy: 530, r: 430, tilt: 0.42, lx0: 660, labels: '#sec1 span' });
  var draw9 = radar(document.getElementById('cv9'), { w: 1600, h: 900, cx: 800, cy: 672, r: 430, tilt: 0.30, lx0: 60, labels: '#sec9 span' });
  function loop(now) {
    var el = slides[cur];
    if (el.classList.contains('s1')) draw1(now);
    else if (el.classList.contains('s9')) draw9(now);
    requestAnimationFrame(loop);
  }
  requestAnimationFrame(loop);
  var start = parseInt((location.hash || '#1').slice(1), 10);
  show(isNaN(start) ? 0 : start - 1);
})();
"""


def deck(lang: str) -> str:
    t = words(lang)
    fr = lang == "fr"
    oq, cq = ("«" + NBSP, NBSP + "»") if fr else ("“", "”")
    remark = lambda rs: (f'<div class="tag a" style="--d:.05s"><em>&#8617; {t["remark"]}</em>'  # noqa: E731
                         + "".join(f"<q>{oq}{r}{cq}</q>" for r in rs) + "</div>")
    logo = data_url(ROOT / "web" / "assets" / "logo.svg", "image/svg+xml")
    partner = ROOT / "web" / "assets" / "partners" / "mediawan.png"
    partner_img = f'<img src="{data_url(partner, "image/png")}" alt="Mediawan">' if partner.exists() else "<b>MEDIAWAN</b>"
    secs, blips = sectors_and_blips(t["sectors"])
    labels = "".join(f'<span data-a="{s["from"] + s["span"] / 2:.1f}" data-s="{s["from"]:.1f}">{s["label"]}</span>'
                     for s in secs)
    # slide 3: the 439 stories as dots, in a fixed random order
    st = radar["stories"]
    kinds = ["p" if s["py"].get("priority") else "x" if s["py"]["status"] == "Act now" else "o" for s in st]
    random.Random(21).shuffle(kinds)
    dots = "".join(f'<i class="{k}" style="--k:{i}"></i>' for i, k in enumerate(kinds))
    # slide 4: the story page, scrolled in four stops
    img, iw, ih = jpeg_url(SHOTS / "story_page.png", 532)
    frame_h = 712
    stops = [0, round(ih * 0.255), round(ih * 0.455), max(0, ih - frame_h)]
    # slide 6: genres
    rows = genre_rows(lang)
    top = max(abs(r[1]) for r in rows)
    grows = []
    for i, (name, ch, recent) in enumerate(rows):
        w = round(330 * abs(ch) / top)
        bar = f'<div class="bar" style="width:{w}px;--d:{0.3 + 0.07 * i:.2f}s"></div>'
        sign = "up" if ch > 0.001 else "down" if ch < -0.001 else ""
        pct = f"{'+' if ch > 0 else ''}{round(100 * ch)}{NBSP if fr else ''}%"
        grows.append(f'<div class="row {sign}"><div class="lab">{name}</div><div class="neg">{bar if ch < 0 else ""}</div>'
                     f'<div class="axis"></div><div class="pos">{bar if ch > 0 else ""}</div>'
                     f'<div class="val">{pct}<small>{recent} {t["s6_titles"]}</small></div></div>')
    # slide 7: bars for x1.1 and x1.4 (x1 = chance at 300 px)
    unit = 300
    w_live, w_big = round(unit * F["oe_live"]), round(unit * F["oe_big"])
    notes = {n[0]: n for n in NOTES[lang]}

    def note(i: int) -> str:
        _, who, tm, text = notes[i]
        text = typo(text) if fr else text
        return (f'<div class="note-src"><div class="top"><span class="who" style="color:{SPEAKER_COLOR[who]}">'
                f'{who} · {tm}</span></div><p>{text}</p></div>')

    tiles = "".join(f'<div class="tile {fam} a" style="--d:{0.15 + 0.08 * i:.2f}s"><b>{name}</b>'
                    f'<div class="src">{src}</div><div class="sig">{sig}</div><div class="where">{where}</div></div>'
                    for i, (fam, name, src, sig, where) in enumerate(t["tiles"]))
    qs = "".join(f'<span class="q a" style="--d:{1.0 + 0.15 * i:.2f}s"><i>{i + 1}</i>{q}</span>'
                 for i, q in enumerate(t["questions"]))
    chips = "".join(f'<span class="chip a pop{" hot" if i == 8 else ""}" style="--d:{0.25 + 0.16 * i:.2f}s">{c}</span>'
                    for i, c in enumerate(t["chips"]))
    callouts = "".join(f"<li><b>{h}</b><span>{d}</span></li>" for h, d in t["callouts"])
    cards = "".join(f'<div class="card a" style="--d:{0.3 + 0.25 * i:.2f}s"><div class="num">{n}</div><p>{p}</p></div>'
                    for i, (n, p) in enumerate(t["cards"]))
    s7chips = "".join(f"<span>{c}</span>" for c in t["s7_chips"])
    team = "Christine Durand · Fiona Loison · Gabin Dupre Duval · Gabriel Lejeune"

    body = f"""
<div id="stage">
<section class="slide s1 on">
  <canvas id="cv1"></canvas><div id="sec1" hidden>{labels}</div>
  <div class="txt">
    <div class="eyebrow a" style="--d:.2s">{t["event"]}</div>
    <h1 class="a" style="--d:.35s">Story<br>Radar</h1>
    <p class="lead a" style="--d:.6s">{t["tagline"]}</p>
    <div class="team a" style="--d:.9s">{team}</div>
    <div class="case a" style="--d:1.1s">{partner_img}<span>{t["case"]}</span></div>
  </div>
  {note(1)}
</section>
<section class="slide s2">
  <div class="eyebrow a" style="--d:.05s">{t["s2_eyebrow"]}</div>
  <h2 class="a" style="--d:.15s;margin-top:14px">{t["s2_title"]}</h2>
  <div class="wall">{chips}</div>
  <p class="answer a" style="--d:2.0s">{t["s2_answer"]}</p>
  <p class="hint muted a" style="--d:2.4s">{t["s2_hint"]}</p>
  {note(2)}
</section>
<section class="slide s3">
  {remark(t["s3_tag"])}
  <h2 class="a" style="--d:.15s">{t["s3_title"]}</h2>
  <div class="grid">
    <div>
      <div class="ct c1 a" style="--d:.3s"><span class="num" data-count="{F["n"]}">{F["n"]}</span><span>{t["s3_n"]}</span></div>
      <div class="ct c2 a" style="--d:2.3s"><span class="num" data-count="{F["act"]}" data-delay="2.3">{F["act"]}</span><span>{t["s3_act"]}</span></div>
      <div class="ct c3 a" style="--d:3.9s"><span class="num">{F["prio"]} ★</span><span>{t["s3_prio"]}</span></div>
    </div>
    <div class="dots">{dots}</div>
  </div>
  <p class="foot muted a" style="--d:4.6s">{t["s3_foot"]}</p>
  {note(3)}
</section>
<section class="slide s4" data-st="1">
  {remark(t["s4_tag"])}
  <div class="grid">
    <div><h2 class="a" style="--d:.15s">{t["s4_title"]}</h2><ol class="a" style="--d:.4s">{callouts}</ol>
      <p class="caption muted a" style="--d:.6s">{t["s4_caption"]}</p></div>
    <div class="phone a" style="--d:.3s"><div class="screen"><img src="{img}" alt=""
      data-y1="{stops[0]}" data-y2="{stops[1]}" data-y3="{stops[2]}" data-y4="{stops[3]}"></div></div>
  </div>
  {note(4)}
</section>
<section class="slide s5">
  {remark(t["s5_tag"])}
  <h2 class="a" style="--d:.1s;margin-bottom:22px">{t["s5_title"]}</h2>
  <div class="tiles">{tiles}</div>
  <p class="lb a" style="--d:.9s">{t["s5_letterboxd"]}</p>
  <div class="qs"><span class="intro a" style="--d:1.0s">{t["s5_q_intro"]}</span>{qs}<span class="arrow a" style="--d:1.5s">&#8594;</span><span class="res a" style="--d:1.6s">{t["s5_score"]}</span></div>
  {note(5)}
</section>
<section class="slide s6">
  {remark(t["s6_tag"])}
  <h2 class="a" style="--d:.1s">{t["s6_title"]}</h2>
  <p class="sub muted a" style="--d:.2s">{t["s6_sub"]}</p>
  <div class="grid">
    <div class="chart">{"".join(grows)}</div>
    <div class="side"><p class="a" style="--d:1.4s">{t["s6_side"]}</p><p class="small a" style="--d:1.8s">{t["s6_side2"]}</p></div>
  </div>
  {note(6)}
</section>
<section class="slide s7">
  {remark(t["s7_tag"])}
  <h2 class="a" style="--d:.1s">{t["s7_title"]}</h2>
  <div class="chips a" style="--d:.25s">{s7chips}</div>
  <div class="tl a" style="--d:.35s">
    <svg width="1408" height="186" viewBox="0 0 1408 186">
      <defs><linearGradient id="lg" gradientUnits="userSpaceOnUse" x1="18" y1="0" x2="1390" y2="0"><stop offset="0" stop-color="#FF5A4E"/><stop offset="1" stop-color="#8E74C2"/></linearGradient></defs>
      <path class="path" d="M18 154 L1390 154" stroke="url(#lg)" stroke-width="6" stroke-linecap="round" fill="none"/>
      <circle cx="18" cy="154" r="14" fill="#FF5A4E"/><circle cx="18" cy="154" r="26" fill="none" stroke="rgba(255,90,78,.45)" stroke-width="2"/>
      <rect x="1376" y="138" width="30" height="30" rx="6" fill="#EDE9F6"/>
    </svg>
    <div class="big"><div class="num"><span data-count="{F["lead"]}" data-delay="0.6">{F["lead"]}</span><small>{t["s7_months"]}</small></div><div>{t["s7_lead"]}</div></div>
    <div class="ends"><span>{t["s7_alert"]}</span><span>{t["s7_deal"]}</span></div>
    <div class="seen">{t["s7_seen"]}</div>
  </div>
  <div class="cmp a" style="--d:1.6s">
    <h3>{t["s7_choose"]}</h3>
    <div class="cr"><div class="who">{t["s7_alone"]}</div><div class="track">
      <div class="fill" style="width:{w_live}px;background:linear-gradient(90deg,rgba(142,116,194,.35),#8E74C2);--d:1.9s"></div>
      <div class="lbl" style="left:{w_live + 4}px"><span class="num">×{dec(F["oe_live"], lang)}</span><span class="muted">{t["s7_alone2"]}</span></div>
      <div class="chance" style="left:{unit}px"><span>{t["s7_chance"]}</span></div></div></div>
    <div class="cr"><div class="who"><b>{t["s7_big"]}</b></div><div class="track">
      <div class="fill" style="width:{w_big}px;background:linear-gradient(90deg,rgba(233,162,59,.4),#E9A23B);--d:2.4s"></div>
      <div class="lbl" style="left:{w_big + 4}px"><span class="num" style="color:#E9A23B">×{dec(F["oe_big"], lang)}</span><span>{t["s7_big2"]}</span></div>
      <div class="chance" style="left:{unit}px"></div></div></div>
  </div>
  <p class="foot muted a" style="--d:3s">{t["s7_foot"]}</p>
  {note(7)}
</section>
<section class="slide s8">
  {remark(t["s8_tag"])}
  <h2 class="a" style="--d:.1s">{t["s8_title"]}</h2>
  <div class="cards">{cards}</div>
  <div class="next a" style="--d:1.3s">{t["s8_next"]}</div>
  {note(8)}
</section>
<section class="slide s9">
  <canvas id="cv9"></canvas><div id="sec9" hidden>{labels}</div>
  <div class="txt"><h1 class="a" style="--d:.1s">{t["s9_title"]}</h1><p class="q a" style="--d:.4s">{t["s9_q"]}</p>
    <div class="team a" style="--d:.7s">{team} · Team 21</div></div>
  {note(9)}
</section>
<div id="hud"><span class="brand"><img src="{logo}" alt="">Story Radar · Team 21</span><span id="num"></span></div>
<div id="bar"></div>
</div>
<div id="keys">{t["keys"]}</div>
<aside id="notes"><div class="top"><span>N</span><span id="clock">0:00</span></div><div id="nbody"></div></aside>
"""
    page = f"""<!doctype html>
<html lang="{lang}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Story Radar · On the Grill 2</title>
<link rel="icon" href="{logo}" type="image/svg+xml">
<style>{CSS}</style></head>
<body>{body}
<script type="application/json" id="blips">{json.dumps(blips, separators=(",", ":"))}</script>
<script>{JS}</script>
</body></html>"""
    return html_ascii(page)


# ---- the speakers' script (PDF) -------------------------------------------------------------------
def script_html(lang: str) -> str:
    fr = lang == "fr"
    t = words(lang)
    titles = {1: "Story Radar", 2: t["s2_title"], 3: t["s3_title"], 4: t["s4_title"], 5: t["s5_title"],
              6: t["s6_title"], 7: t["s7_title"], 8: t["s8_title"], 9: t["s9_title"]}
    notes = NOTES[lang]
    sec = lambda m: sum(int(a) * 60 + int(b) for a, b in [m.split(":")])  # noqa: E731
    total = sum(sec(n[2]) for n in notes)
    words_n = sum(len(re.sub(r"\[.*?\]", "", n[3]).split()) for n in notes)
    split, cum = [], 0
    for who in ("Christine", "Fiona", "Gabin", "Gabriel"):
        mine = [n for n in notes if n[1] == who]
        s = sum(sec(n[2]) for n in mine)
        cum += s
        split.append((who, ", ".join(str(n[0]) for n in mine), f"{s // 60}:{s % 60:02d}", f"{cum // 60}:{cum % 60:02d}"))
    T = typo if fr else (lambda s: s)
    head = ("On the Grill 2 · texte de l'oral" if fr else "On the Grill 2 · speakers' script")
    spoken = round(60 * words_n / 150)
    intro = (f"Vendredi 4 décembre, 11 h · 5 minutes, 4 orateurs · environ {words_n} mots, soit {spoken // 60}:{spoken % 60:02d} "
             f"à 150 mots par minute ; le reste des {total // 60}:{total % 60:02d} sert aux pauses et aux changements de slide. "
             "Répétez au moins deux fois avec un chrono. Les phrases [entre crochets] sont facultatives : supprimez-les "
             "d'abord si vous dépassez 5:00. Chacun termine en passant la parole au suivant par son prénom." if fr else
             f"Friday 4 December, 11:00 · 5 minutes, 4 speakers · about {words_n} words, that is "
             f"{spoken // 60}:{spoken % 60:02d} at 150 words a minute; the rest of the {total // 60}:{total % 60:02d} is for "
             "pauses and slide changes. Rehearse at least twice with a stopwatch. Sentences [in brackets] are optional: "
             "drop them first if you run over 5:00. Each speaker hands over to the next one by name.")
    deck_keys = ("Le diapo (fichier HTML) s'ouvre d'un double-clic, sans internet. Flèche droite, espace ou clic : "
                 "suivant ; flèche gauche : retour ; F : plein écran ; N : ce texte sous la slide, avec un chrono (R le "
                 "remet à zéro). Sur la slide 4, la fiche défile seule ; un clic sur un encadré l'y amène." if fr else
                 "The deck (HTML file) opens with a double click, without internet. Right arrow, space or click: next; "
                 "left arrow: back; F: full screen; N: this text under the slide, with a stopwatch (R resets it). On "
                 "slide 4 the story page scrolls by itself; clicking a box jumps to it.")
    rows = "".join(f"<tr><td><b style='color:{SPEAKER_COLOR[w]}'>{w}</b></td><td>{s}</td><td>{d}</td><td>{c}</td></tr>"
                   for w, s, d, c in split)
    parts = []
    for n, who, tm, text in notes:
        text = T(text).replace("[", "<span class='opt'>[").replace("]", "]</span>")
        parts.append(f"<section class='part'><div class='ph'><span class='sn'>{n}</span><span class='st'>{T(titles[n])}</span>"
                     f"<span class='who' style='background:{SPEAKER_COLOR[who]}'>{who} · {tm}</span></div>"
                     f"<p>{text}</p></section>")
    roles = "".join(f"<li><b style='color:{SPEAKER_COLOR[w]}'>{w}</b> : {T(r)}</li>" if fr else
                    f"<li><b style='color:{SPEAKER_COLOR[w]}'>{w}</b>: {r}</li>" for w, r in ROLES[lang])
    qa = "".join(f"<div class='qa'><div class='q'><span style='color:{SPEAKER_COLOR[w]}'>{w}</span> · {T(q)}</div>"
                 f"<div class='r'>{T(r)}</div></div>" for w, q, r in QA[lang])
    labels = (("Qui dit quoi", "Orateur", "Slides", "Durée", "Cumul", "Le texte", "Les questions (7 minutes)",
               "Qui répond en premier", "Les questions probables, et nos réponses")
              if fr else ("Who says what", "Speaker", "Slides", "Time", "Total", "The script", "Questions (7 minutes)",
                          "Who answers first", "Likely questions, and our answers"))
    css = """
@page { size: A4; margin: 14mm 15mm 15mm; }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: "Segoe UI", Calibri, Arial, sans-serif; color: #1F1A2E; font-size: 10.6pt; line-height: 1.5; margin: 0; }
.cover { background: #1F1A2E; color: #fff; border-radius: 14px; padding: 18px 24px; }
.cover .k { color: #FF5A4E; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; font-size: 9pt; }
.cover h1 { font-size: 22pt; margin: 6px 0 4px; }
.cover p { color: #CFC8E0; margin: 0; font-size: 9.6pt; }
h2 { font-size: 13.5pt; margin: 18px 0 8px; padding-bottom: 4px; border-bottom: 2px solid #FF5A4E; break-after: avoid; }
table { width: 100%; border-collapse: collapse; }
th { text-align: left; background: #F1EEF7; font-size: 9pt; padding: 5px 8px; }
td { padding: 5px 8px; border-bottom: 1px solid #E4E0EC; font-size: 10pt; }
.part { break-inside: avoid; margin: 0 0 10px; padding: 10px 14px; border-radius: 10px; background: #FAF9FC; border: 1px solid #ECE8F3; }
.ph { display: flex; align-items: center; gap: 10px; margin-bottom: 4px; }
.sn { width: 22px; height: 22px; border-radius: 50%; background: #1F1A2E; color: #fff; font-weight: 700; font-size: 9pt;
  display: inline-flex; align-items: center; justify-content: center; }
.st { font-weight: 700; flex: 1; }
.who { color: #fff; font-weight: 700; font-size: 8.6pt; padding: 2px 10px; border-radius: 999px; white-space: nowrap; }
.part p { margin: 0; font-size: 11pt; }
.opt { color: #8E86A6; }
.note { color: #6B6680; font-size: 9.4pt; }
ul { margin: 4px 0 0 18px; padding: 0; }
.qa { break-inside: avoid; margin-bottom: 8px; }
.qa .q { font-weight: 700; }
.qa .r { margin-left: 12px; }
"""
    body = f"""
<div class="cover"><div class="k">Story Radar · Team 21</div><h1>{T(head)}</h1>
<p>Christine Durand · Fiona Loison · Gabin Dupre Duval · Gabriel Lejeune</p></div>
<p class="note">{T(intro)}</p>
<p class="note">{T(deck_keys)}</p>
<h2>{labels[0]}</h2>
<table><tr><th>{labels[1]}</th><th>{labels[2]}</th><th>{labels[3]}</th><th>{labels[4]}</th></tr>{rows}</table>
<h2>{labels[5]}</h2>
{"".join(parts)}
<h2>{labels[6]}</h2>
<p class="note">{labels[7]} :</p><ul>{roles}</ul>
<h2>{labels[8]}</h2>
{qa}
"""
    return f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><title>{head}</title>
<style>{css}</style></head><body>{body}</body></html>"""


def print_pdf(html_path: Path, pdf: Path) -> None:
    browser = next((b for b in BROWSERS if b.exists()), None)
    if browser is None:
        print(f"saved {html_path} (no Edge or Chrome to print the PDF)")
        return
    profile = Path(tempfile.mkdtemp(prefix="otg2-print-"))
    try:
        subprocess.run([str(browser), "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}",
                        "--no-pdf-header-footer", f"--print-to-pdf={pdf}", html_path.resolve().as_uri()],
                       check=True, timeout=180, capture_output=True)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    print(f"saved {pdf} ({pdf.stat().st_size / 1e3:.0f} kB)")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for lang in ("fr", "en"):
        html = deck(lang)
        if not html.isascii():
            raise RuntimeError("the deck holds a non-ASCII character")
        path = OUT / f"OTG2_deck_{lang.upper()}.html"
        path.write_text(html, encoding="ascii")
        print(f"saved {path} ({path.stat().st_size / 1e3:.0f} kB)")
        src = OUT / f"OTG2_script_{lang.upper()}.html"
        src.write_text(script_html(lang), encoding="utf-8")
        print_pdf(src, OUT / f"OTG2_script_{lang.upper()}.pdf")


if __name__ == "__main__":
    main()
