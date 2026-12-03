"""The methods document, in French: every calculation of the radar, how it is done, and what the
tests say, with the figures of the last collection. For the team (On the Grill 2, the final).

Run:  python scripts/build_methods_doc.py      (after scripts/export_web_data.py)
Output: exports/otg2/Story_Radar_methodes_de_calcul.pdf (and its .html)
The English reference of the method is docs/04_method.md.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "data" / "processed"
OUT = ROOT / "exports" / "otg2"
NAME = "Story_Radar_methodes_de_calcul"
BROWSERS = [Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")]
NB = "\u00a0"
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
          "novembre", "décembre"]
FORMATS_FR = {"Webtoon": "Webtoons", "Manga": "Mangas", "Manhua": "Manhua", "Novel": "Light novels", "Book": "Livres",
              "Anime": "Anime", "Series": "Séries étrangères", "Film": "Films étrangers"}
GENRES_FR = {"Comedy": "Comédie", "Thriller & mystery": "Thriller et policier", "Drama": "Drame", "Horror": "Horreur",
             "Fantasy": "Fantasy", "Romance": "Romance", "Science fiction": "Science-fiction", "Adventure": "Aventure",
             "Action": "Action", "Young adult": "Young adult", "Historical": "Historique", "Supernatural": "Surnaturel",
             "Slice of Life": "Tranche de vie"}
LEVEL_FR = {"crowded": "très adapté", "common": "courant", "rare": "encore rare"}
RULES_FR = {
    "live": ("Radar en ligne", "top 10 % du format en gain de fans sur 3 mois, grand public absent"),
    "bench": ("Règle du premier banc", "+30 % de fans en 3 mois, deux mois de suite, grand public absent"),
    "quality": ("+ bien notée", "radar en ligne et note moyenne ≥ 75/100"),
    "engaged": ("+ lecteurs actifs", "radar en ligne et part de fans en train de lire ≥ médiane du format"),
    "sustained": ("Accélération qui dure", "top 10 % au moins 3 mois sur les 4 derniers, grand public absent"),
    "big": ("+ grande communauté", "radar en ligne et fans ≥ médiane du format ce mois-là"),
    "quality_sustained": ("Qui dure et bien notée", "accélération qui dure et note ≥ 75/100"),
    "no_filter": ("Sans filtre grand public", "top 10 % du format, sans regarder le grand public"),
}


def load(name: str):
    return json.loads((P / name).read_text(encoding="utf-8"))


def x(v: float, d: int = 2) -> str:
    return f"{v:.{d}f}".replace(".", ",")


def pct(v: float) -> str:
    return f"{round(100 * v)}{NB}%"


def nb(v) -> str:
    return f"{int(v):,}".replace(",", NB)


def day(iso: str) -> str:
    y, m, d = (int(p) for p in iso[:10].split("-"))
    return f"{'1er' if d == 1 else d} {MONTHS[m - 1]} {y}"


def ci(c: list) -> str:
    return f"{x(c[0])} à {x(c[1])}"


def main() -> None:
    radar = json.loads((ROOT / "web" / "data" / "radar.json").read_text(encoding="utf-8"))
    meta, stories = radar["meta"], radar["stories"]
    sc = meta["status_counts"]
    by_fmt = pd.Series([s["format"] for s in stories]).value_counts()
    act_fmt = pd.Series([s["format"] for s in stories if s["py"]["status"] == "Act now"]).value_counts()
    prio = [s for s in stories if s["py"].get("priority")]
    demo = next(s for s in stories if s["title"] == "All-Class Awakening: God Slayer")
    L, LL = load("bench_large_summary.json"), load("bench_large_live_action_summary.json")
    B, BT = load("bench_summary.json"), load("backtest_summary.json")
    T = load("twins.json")["test"]
    G = radar["genresScreen"]
    thr = L["big_threshold_last_12_months"]
    bt = pd.read_csv(P / "backtest_results.csv")
    universe = sum(L["universe"].values())

    fmt_rows = "".join(
        f"<tr><td>{FORMATS_FR[f]}</td><td class='n'>{nb(by_fmt.get(f, 0))}</td><td class='n'>{nb(act_fmt.get(f, 0))}</td></tr>"
        for f in ("Webtoon", "Manga", "Manhua", "Novel", "Book", "Anime", "Series", "Film"))
    genre_rows = "".join(
        f"<tr><td>{GENRES_FR.get(k, k)}</td><td class='n'>{v['recent']}</td><td class='n'>{v['before']}</td>"
        f"<td class='n'>{'' if v['trend'] is None else ('+' if v['trend'] > 1 else '') + str(round(100 * (v['trend'] - 1))) + NB + '%'}</td>"
        f"<td>{LEVEL_FR[v['level']]}</td></tr>" for k, v in G["genres"].items())
    large_rows = ""
    for rid, r in L["by_rule"].items():
        a = r["all"]
        name, desc = RULES_FR[rid]
        gain = a.get("within_formats_gain_vs_live_ci")
        large_rows += (f"<tr{' class=hl' if rid == 'live' else ''}><td><b>{name}</b><div class='d'>{desc}</div></td>"
                       f"<td class='n'>{a['alerts']}</td><td class='n'>{a['seen']}/{a['adapted']}</td>"
                       f"<td class='n'>{a['false_alarms']}/{a['controls']}</td><td class='n'>{pct(a['precision'])}</td>"
                       f"<td class='n'>×{x(a['vs_chance_within_formats'])}<div class='d'>{ci(a['vs_chance_within_formats_ci'])}</div></td>"
                       f"<td class='n'>{ci(gain) if gain else '—'}</td>"
                       f"<td class='n'>×{x(a['monthly_lift_within_formats'])}<div class='d'>{ci(a['monthly_lift_within_formats_ci'])}</div></td>"
                       f"<td class='n'>{x(a['median_lead_months'], 1)}</td></tr>")
    ll_rows = ""
    for rid in ("live", "big", "sustained", "no_filter"):
        a, b = L["by_rule"][rid]["all"], LL["by_rule"][rid]["all"]
        ll_rows += (f"<tr><td>{RULES_FR[rid][0]}</td><td class='n'>{a['seen']}/{a['adapted']}</td>"
                    f"<td class='n'>×{x(a['vs_chance_within_formats'])}</td><td class='n'>{b['seen']}/{b['adapted']}</td>"
                    f"<td class='n'>×{x(b['vs_chance_within_formats'])} <span class='d'>({ci(b['vs_chance_within_formats_ci'])})</span></td>"
                    f"<td class='n'>×{x(b['monthly_lift_within_formats'])}</td></tr>")
    bench_names = {"otg1": "Recherches Google (règle d'On the Grill 1)",
                   "community": "Communauté qui accélère, grand public absent (la règle en ligne)",
                   "double": "Double confirmation (deux sources en 3 mois)",
                   "double_slow": "Double confirmation + combustion lente (12 mois)"}
    bench_rows = "".join(
        f"<tr><td>{bench_names.get(rid, rid)}</td><td class='n'>{r['seen']}/{r['adapted']}</td><td class='n'>{r['false_alarms']}/{r['controls']}</td>"
        f"<td class='n'>{pct(r['precision'])}</td><td class='n'>{x(r['median_lead_months'], 1)}</td></tr>"
        for rid, r in B["by_rule"].items())
    bt_rows = "".join(
        f"<tr><td>{r.title}</td><td>{day(r.announcement_date)}</td><td>{day(r.radar_alert) if isinstance(r.radar_alert, str) else 'pas d’alerte'}</td>"
        f"<td class='n'>{x(r.lead_months, 1) + ' mois' if pd.notna(r.lead_months) else '—'}</td></tr>" for r in bt.itertuples())
    lf = L["by_format"]
    lfl = LL["by_format"]
    accel = demo["py"]["accel"]

    body = f"""
<header class="cover">
  <div class="k">Story Radar · Team 21 · document de l'équipe</div>
  <h1>Les méthodes de calcul</h1>
  <p>Tout ce que le radar calcule, comment, et ce que les tests en disent. Chiffres de la collecte du
  {day(meta["snapshot"])}. Christine Durand · Fiona Loison · Gabin Dupre Duval · Gabriel Lejeune.</p>
</header>
<ol class="toc"><li>Ce que fait le radar</li><li>La collecte</li><li>Les signaux</li><li>Le score</li><li>Les statuts et
l'étoile</li><li>La fenêtre d'achat</li><li>Ce que la fiche ajoute</li><li>Les tests</li><li>Anime, séries et films : la
méthode « remake »</li><li>Les limites</li><li>Où trouver quoi</li></ol>

<section><h2>1. Ce que fait le radar</h2>
<p>Une seule décision : <b>quelle histoire optionner avant que ses droits deviennent chers</b>. Chaque semaine, le radar
collecte des données publiques (sans clé ni donnée personnelle), calcule pour chaque histoire trois signaux (le buzz
accélère-t-il ? se propage-t-il ? le grand public l'ignore-t-il encore ?), en tire un score de 0 à 100 et un statut, et
présente une fiche par histoire : pourquoi, droits et contrats, qui contacter, format conseillé, jumeaux.</p>
<div class="kpis"><div><b>{nb(meta["stories"])}</b><span>histoires suivies</span></div>
<div><b class="hot">{sc["Act now"]}</b><span>« Agir maintenant »</span></div>
<div><b class="gold">{len(prio)} ★</b><span>prioritaires</span></div>
<div><b>{sc["Prepare"]}</b><span>« Préparer »</span></div><div><b>{sc["Already adapted"]}</b><span>déjà adaptées</span></div></div>
<table class="narrow"><tr><th>Format</th><th class="n">Histoires</th><th class="n">« Agir maintenant »</th></tr>{fmt_rows}</table>
<p class="d">Les deux prioritaires : {", ".join(s["title"] for s in prio)}.</p>
</section>

<section><h2>2. La collecte (chaque semaine, environ 30 minutes)</h2>
<table><tr><th>Format</th><th>Source</th><th>Ce qui est pris</th></tr>
<tr><td>Webtoons, mangas, manhua</td><td>AniList (API publique)</td><td>Les séries les plus actives du moment (« trending ») : 100 webtoons coréens, 60 mangas japonais, 40 manhua chinois, hors contenus pour adultes</td></tr>
<tr><td>Light novels</td><td>AniList</td><td>Les 40 romans (format NOVEL) les plus actifs, en pratique japonais</td></tr>
<tr><td>Anime</td><td>AniList</td><td>Les 80 anime (séries, séries web, films) les plus actifs, puis les 40 premiers qui ne sont pas une suite (une entrée par série)</td></tr>
<tr><td>Livres</td><td>Open Library</td><td>La fiction récente « trending », 60 par genre ; retirés : aucune activité sur 8 jours, titres hors alphabet latin, livres de l'équipe d'Open Library</td></tr>
<tr><td>Séries et films étrangers</td><td>Wikidata + Wikipedia</td><td>Films et séries en prises de vues réelles sortis depuis 24 mois, de 14 marchés de remake (Corée, Japon, Espagne et Amérique latine, Italie, Allemagne, Turquie, pays nordiques, Pays-Bas et Belgique, Pologne, Israël, Brésil, Taïwan et Hong Kong) ; gardés s'ils sont dans les 1 000 pages les plus lues de leur Wikipedia sur les deux derniers mois : 5 séries et 3 films par langue, les mieux classés. Exclus : productions américaines, britanniques et françaises, animation</td></tr>
<tr><td>Grand public</td><td>Wikipedia en anglais</td><td>La page de chaque histoire (titre exact, puis recherche ; une histoire est cherchée au plus une fois par semaine) et ses vues mensuelles sur 24 mois ; séries et films : la page anglaise donnée par Wikidata</td></tr>
<tr><td>Droits et potentiel</td><td>Wikidata, MangaUpdates, Open Library, presse</td><td>Adaptations « tirées de » l'histoire (propriété P144), séries de livres, éditeurs ; éditeurs d'origine et étrangers, licence anglaise, chapitres ; langues de traduction ; titres de Deadline, Variety, The Hollywood Reporter et Anime News Network, archivés à chaque collecte</td></tr>
</table>
<p class="d">Robustesse : quand une source ne répond pas (coupure, refus), l'histoire garde la dernière réponse connue de cette
source ; une histoire que Wikipedia n'a jamais pu vérifier ne peut pas être « Agir maintenant » cette semaine.</p>
</section>

<section><h2>3. Les signaux</h2>
<table><tr><th>Signal</th><th>Calcul</th></tr>
<tr><td><b>Fans</b> (AniList : BD, light novels, anime)</td><td>« popularity » d'AniList = nombre de membres qui ont l'œuvre dans leur liste ; AniList en garde l'historique jour par jour</td></tr>
<tr><td><b>Croissance sur 90 jours</b></td><td class="f">croissance = fans aujourd'hui / fans il y a 90 jours − 1</td></tr>
<tr><td><b>Activité</b> (AniList)</td><td>« trending » d'AniList : l'activité des membres ces derniers jours</td></tr>
<tr><td><b>Accélération d'un livre</b> (Open Library)</td><td>score z des ajouts « à lire » des dernières 24 h par rapport aux jours précédents (calculé par Open Library) ; activité = ajouts des dernières 24 h</td></tr>
<tr><td><b>Audience chez elle</b> (séries, films)</td><td class="f">« fans » = vues cumulées de la page dans sa langue sur 24 mois ; croissance = cumul aujourd'hui / cumul il y a 3 mois − 1 (vide si la page n'avait aucune vue il y a 3 mois : œuvre « nouvelle ») ; activité = (1 001 − rang dans le top 1 000 du dernier mois) / 1 000</td></tr>
<tr><td><b>Vues Wikipedia</b> (anglais)</td><td>V = vues du dernier mois complet</td></tr>
<tr><td><b>Momentum</b></td><td class="f">momentum = moyenne des vues des 3 derniers mois / moyenne des 6 mois d'avant (infini si la page n'avait pas de vues : « page récente »)</td></tr>
<tr><td><b>Âge de la page</b></td><td>mois depuis le premier mois avec des vues</td></tr>
<tr><td><b>Mois chauds</b></td><td>la croissance sur 3 mois mesurée maintenant, il y a 1, 2 et 3 mois ; nombre de ces mesures dans le top 10 % du format (histoires d'au moins 1 000 fans à ce moment)</td></tr>
</table></section>

<section><h2>4. Le score (0 à 100)</h2>
<p><b>Accélération A.</b> Dans chaque format, chaque signal est remplacé par son rang centile c (comme <code>rank(pct=True)</code>
de pandas : les ex-aequo prennent la moyenne de leurs rangs). Puis :</p>
<p class="formula">mélange = 0,70 × c(croissance) + 0,30 × c(activité) &nbsp;&nbsp;(si la croissance est inconnue : c(activité))<br>A = rang centile du mélange dans le format</p>
<p><b>Méconnaissance M.</b> Notoriété N sur une échelle logarithmique : 100 vues par mois = 0 ; 10 000 = 0,5 ; 1 million = 1.</p>
<p class="formula">N = min(1 ; max(0 ; (log₁₀ V − 2) / 4)) &nbsp;&nbsp;&nbsp; M = 1 sans page anglaise ; sinon M = 0,9 × (1 − N)</p>
<p><b>Diffusion D.</b> D = 1 si la page anglaise existe et que son momentum ≥ 1,25 ou qu'elle a au plus 12 mois ; sinon D = 0.</p>
<p class="formula">Score = arrondi( 100 × ( 0,60 × A + 0,25 × M + 0,15 × D ) )</p>
<p class="d">L'arrondi se fait à l'unité supérieure pour les demis (80,5 → 81), comme dans le navigateur : l'interface recalcule
tout et donne exactement les mêmes scores et statuts que Python (vérifié sur les {nb(meta["stories"])} histoires).</p>
<div class="callout"><b>Exemple : All-Class Awakening: God Slayer.</b> A = {x(accel)} (top 5 % des manhua) → 0,60 × {x(accel)} = {round(60 * accel)}
points ; pas de page Wikipedia en anglais → M = 1 → 25 points ; pas de diffusion → 0. Score : {int(demo["py"]["score"])}.</div>
</section>

<section><h2>5. Les statuts et l'étoile</h2>
<table><tr><th>Statut</th><th>Règle (dans cet ordre)</th></tr>
<tr><td><span class="pill done">Déjà adaptée</span></td><td>BD, light novels, livres : un anime est listé sur AniList, ou une page Wikipedia de série ou de film porte son titre (page coréenne, japonaise ou chinoise selon le format, ou titre d'au moins 3 mots), ou une catégorie Wikipedia « adapted into », ou un film, une série ou un anime « tiré de » l'histoire sur Wikidata. Anime, séries et films : un remake ou une adaptation en prises de vues réelles est listé sur Wikidata.</td></tr>
<tr><td><span class="pill act">Agir maintenant</span></td><td>A ≥ 0,90 (top 10 % de son format) <b>et</b> M ≥ 0,5 (pas de page anglaise, ou moins d'environ 6 000 vues par mois) <b>et</b> Wikipedia a répondu pour cette histoire</td></tr>
<tr><td><span class="pill prep">Préparer</span></td><td>A ≥ 0,60 (top 40 %)</td></tr>
<tr><td><span class="pill watch">Surveiller</span></td><td>toutes les autres</td></tr>
<tr><td><span class="pill prio">★ prioritaire</span></td><td>« Agir maintenant » <b>et</b> fans ≥ seuil du format : {nb(thr["Manga"])} pour un manga, {nb(thr["Webtoon"])} pour un webtoon, {nb(thr["Manhua"])} pour un manhua. Seuil = médiane des fans des histoires du grand banc sur ses 12 derniers mois. Pas d'étoile pour les livres, light novels, anime, séries et films : non testés.</td></tr>
</table>
<p class="d">Réglages (interface) : poids du score, seuils, « double confirmation » (diffusion exigée), « accélération qui dure »
(N mois chauds sur 4), « grandes communautés seulement ». Les valeurs par défaut sont celles présentées au jury.</p>
</section>

<section><h2>6. La fenêtre d'achat (un repère, pas un score)</h2>
<table><tr><th>Fenêtre</th><th>Règle, dans cet ordre</th></tr>
<tr><td>Fermée</td><td>déjà adaptée</td></tr>
<tr><td>Contrat signalé ?</td><td>la presse professionnelle la cite avec des mots de contrat</td></tr>
<tr><td>Déjà connue</td><td>vues Wikipedia ≥ 30 000 par mois, ou fans AniList ≥ 50 000, ou « à lire » ≥ 1 000 (livres)</td></tr>
<tr><td>Trop tôt</td><td>A &lt; 0,60</td></tr>
<tr><td>Notoriété à vérifier</td><td>Wikipedia n'a pas répondu cette semaine</td></tr>
<tr><td>Ouverte</td><td>grand public absent et pas de diffusion</td></tr>
<tr><td>Se referme</td><td>les autres : elle accélère et commence à se faire connaître</td></tr>
</table></section>

<section><h2>7. Ce que la fiche ajoute</h2>
<p><b>Droits et contrats.</b> Adaptations listées sur Wikidata ; titres de presse qui contiennent le titre entier de l'histoire
<i>et</i> un mot de contrat (option, rights, adaptation, series, film, anime, remake, greenlit, order…) ; les titres d'un seul mot
de moins de 8 lettres sont ignorés (trop de faux résultats) ; licence anglaise et éditeurs étrangers (MangaUpdates).</p>
<p><b>Qui contacter.</b> Éditeur d'origine (MangaUpdates, sinon Wikidata, sinon Open Library) et éditeurs étrangers ; anime :
le studio ; séries et films : la société de production et le diffuseur (Wikidata), et l'œuvre d'origine s'il y en a une.</p>
<p><b>Format conseillé</b> (règle simple) : manga, manhua, light novel japonais → animation ; webtoon romance ou drame → série
en prises de vues réelles ; webtoon horreur ou thriller → série courte ; webtoon action ou fantasy → animation ; livre d'une
saga d'au moins 3 tomes → série en plusieurs saisons ; fantasy et science-fiction → série ; thriller → mini-série ou film ;
romance → film ou mini-série ; anime → série en prises de vues réelles ; série étrangère → remake en série ; film étranger →
remake en film ou mini-série.</p>
<p><b>Genres à l'écran</b> (Wikidata). Les films et séries « tirés de » (P144) une œuvre, comptés par année selon le genre de
l'œuvre d'origine (P136) ; {G["recent_years"][0]}–{G["recent_years"][1]} comparé à {G["before_years"][0]}–{G["before_years"][1]}. Niveaux : le tiers des genres les plus
adaptés = « très adapté », le tiers suivant = « courant », le dernier tiers = « encore rare ».</p>
<table class="narrow"><tr><th>Genre</th><th class="n">{G["recent_years"][0]}–{G["recent_years"][1]}</th><th class="n">{G["before_years"][0]}–{G["before_years"][1]}</th><th class="n">Évolution</th><th>Niveau</th></tr>{genre_rows}</table>
<p><b>Jumeaux.</b> Chaque histoire est comparée aux adaptations du premier banc, au moment où le radar les aurait repérées.
Similarité = moyenne pondérée de cinq parts (les parts inconnues sont retirées et les poids renormalisés) :</p>
<table><tr><th>Part</th><th class="n">Poids</th><th>Calcul</th></tr>
<tr><td>Format</td><td class="n">25 %</td><td>1 même format ; 0,7 même famille (BD entre elles, livre et roman web) ; 0,4 roman web et BD ; 0 livre et BD</td></tr>
<tr><td>Genres</td><td class="n">35 %</td><td>indice de Jaccard : genres communs / genres réunis</td></tr>
<tr><td>Âge</td><td class="n">15 %</td><td class="f">exp(−|écart d'âge en mois| / 24)</td></tr>
<tr><td>Notoriété</td><td class="n">10 %</td><td>1 si aucune des deux n'a de page ; exp(−|écart des log₁₀ des vues|) si les deux en ont une ; 0,3 sinon</td></tr>
<tr><td>Trajectoire</td><td class="n">15 %</td><td class="f">fans il y a 24, 18, 12, 9, 6 et 3 mois rapportés aux fans du moment ; exp(−2 × écart quadratique moyen des log de ces rapports)</td></tr>
</table>
<p class="d">Test (on retire une histoire, on vote avec ses 3 plus proches voisines) : {pct(T["accuracy"])} de bonnes réponses sur
{T["stories"]} histoires, contre {pct(T["majority_rate"])} en répondant toujours la réponse la plus fréquente. Les jumeaux expliquent
une histoire ; ils ne prédisent pas un achat.</p>
</section>

<section><h2>8. Les tests</h2>
<h3>8.1 Premier test (On the Grill 1) : 4 adaptations</h3>
<p>Règle fixée avant de regarder : les recherches Google des 3 derniers mois font au moins le double des 6 mois précédents,
deux mois de suite.</p>
<table class="narrow"><tr><th>Histoire</th><th>Annonce</th><th>Alerte du radar</th><th class="n">Avance</th></tr>{bt_rows}</table>
<h3>8.2 Les fausses alertes : 16 histoires populaires sans adaptation connue</h3>
<p>La même règle sonne pour {BT["controls_flagged"]} des {BT["controls_total"]} histoires vraiment jamais adaptées ; {BT["controls_found_adapted"]} « témoins » avaient en
fait été achetés ({", ".join(BT["controls_found_adapted_titles"])}). L'accélération seule repère les succès, elle ne trie pas.</p>
<h3>8.3 Le banc de test : 40 histoires (30 novembre)</h3>
<p>{B["adapted_total"]} adaptées et {B["controls_total"]} jamais adaptées, rejouées mois par mois (fans AniList, recherches Google,
Wikipedia) ; une alerte compte si elle précède le contrat. Hasard : {pct(B["base_rate"])} d'adaptées.</p>
<table class="narrow"><tr><th>Règle</th><th class="n">Adaptations vues</th><th class="n">Témoins qui sonnent</th><th class="n">Précision</th><th class="n">Avance médiane (mois)</th></tr>{bench_rows}</table>
<h3>8.4 Le grand banc : {universe} histoires (1er décembre)</h3>
<p><b>Qui.</b> Les BD les plus suivies sur AniList parues en 2018–2022 : 200 mangas, 200 webtoons, 80 manhua. <b>Adaptée</b> :
AniList liste un anime adapté de l'histoire ; date du contrat = le jour où AniList ouvre la fiche de l'anime (à son annonce ;
Solo Leveling et Viral Hit : au jour près). Une alerte compte si elle arrive au moins 3 mois avant. <b>Témoins</b> : aucun anime
sur AniList ni film ou série sur Wikidata ; suivis 46 mois après leur parution. Chaque mois, seulement ce qu'on savait à
l'époque. Les 8 règles et leurs seuils ont été commités avant de récupérer les données.</p>
<p><b>Les mesures.</b></p>
<p class="formula">précision = histoires alertées puis adaptées / histoires alertées &nbsp;&nbsp;(intervalle à 95 % : 2 000 tirages au sort des histoires)</p>
<p class="formula">face au hasard, format par format = Σ alertées adaptées / Σ<sub>formats</sub> ( alertées du format × part d'adaptées du format )</p>
<p class="formula">mois par mois (Mantel–Haenszel) = Σ<sub>f</sub> a<sub>f</sub> · T0<sub>f</sub> / (T1<sub>f</sub> + T0<sub>f</sub>) &nbsp;÷&nbsp; Σ<sub>f</sub> c<sub>f</sub> · T1<sub>f</sub> / (T1<sub>f</sub> + T0<sub>f</sub>)</p>
<p class="d">a<sub>f</sub>, c<sub>f</sub> : mois en alerte des futures adaptations et des témoins du format f ; T1<sub>f</sub>, T0<sub>f</sub> : leurs mois observés.
×1 = pas mieux que le hasard. Pourquoi format par format : la moitié des mangas du banc ont un anime, moins d'un webtoon sur
dix ; une règle qui sonne surtout pour les mangas aurait une meilleure précision brute sans mieux trier.</p>
<p>Résultats : {lf["all"]["stories"]} histoires, {lf["all"]["adapted"]} adaptées (mangas {lf["Manga"]["adapted"]} sur {lf["Manga"]["stories"]}, webtoons
{lf["Webtoon"]["adapted"]} sur {lf["Webtoon"]["stories"]}, manhua {lf["Manhua"]["adapted"]} sur {lf["Manhua"]["stories"]}).</p>
<table class="small"><tr><th>Règle</th><th class="n">Alertes</th><th class="n">Adaptées vues</th><th class="n">Témoins qui sonnent</th><th class="n">Précision</th><th class="n">Face au hasard</th><th class="n">Écart avec le radar</th><th class="n">Mois par mois</th><th class="n">Avance (mois)</th></tr>{large_rows}</table>
<div class="callout"><b>Ce qu'on en retient.</b> Le radar en ligne repère {L["by_rule"]["live"]["all"]["seen"]} des {L["by_rule"]["live"]["all"]["adapted"]} adaptations,
{x(L["by_rule"]["live"]["all"]["median_lead_months"], 1)} mois avant l'annonce en médiane, mais pour dire laquelle sera adaptée il fait à peine mieux que
le hasard (×{x(L["by_rule"]["live"]["all"]["vs_chance_within_formats"])}). Une seule variante fait mieux à coup sûr sur les deux mesures : une
accélération sur une communauté déjà grande (×{x(L["by_rule"]["big"]["all"]["vs_chance_within_formats"])} ; ×{x(L["by_rule"]["big"]["all"]["monthly_lift_within_formats"])} mois par mois),
qui ne voit que {L["by_rule"]["big"]["all"]["seen"]} adaptations. Décision : la règle reste, et ces alertes prennent l'étoile.</div>
<h3>8.5 Complément : en comptant aussi les séries et films</h3>
<p>Fixé le 2 décembre avant de récupérer ses données. Une série ou un film en prises de vues réelles « tiré de » l'histoire sur
Wikidata compte aussi ; sa date = création de sa fiche Wikidata, ou 6 mois avant sa sortie si c'est plus tôt. Wikidata connaît
{LL["live_action"]["stories_with_items"]} des {universe} histoires ; il y trouve {LL["live_action"]["stories_adapted_in_live_action"]} adaptations en prises de vues réelles,
dont {LL["live_action"]["of_which_without_anime"]} sans anime. {lfl["all"]["stories"]} histoires, {lfl["all"]["adapted"]} adaptées.</p>
<table class="narrow"><tr><th>Règle</th><th class="n">Anime seulement</th><th class="n">Face au hasard</th><th class="n">Avec séries et films</th><th class="n">Face au hasard</th><th class="n">Mois par mois</th></tr>{ll_rows}</table>
<p class="d">Même conclusion. Limite : Wikidata ne connaît pas la moitié du banc, donc des séries coréennes tirées de webtoons
qu'il ignore restent invisibles.</p>
</section>

<section><h2>9. Anime, séries et films : la méthode « remake »</h2>
<p>Même score, mêmes statuts, même fenêtre. Ce qui change : l'audience « chez elle » des séries et films (section 3), la page
anglaise donnée par Wikidata, « Déjà adaptée » = un remake ou une adaptation en prises de vues réelles listé, et le contact
(producteur, studio, diffuseur). <b>Non testé sur le passé</b> : un remake n'a pas de date publique fiable. C'est un repérage, sans
étoile.</p></section>

<section><h2>10. Les limites</h2>
<ul>
<li>Les sources penchent : AniList vers l'action et la fantasy coréennes, Open Library vers une petite communauté anglophone ;
Wikipedia ne mesure qu'une partie du public, et seulement dans 14 langues pour les séries et films.</li>
<li>Le grand banc part des BD les plus suivies aujourd'hui, ce qui favorise celles qui ont grandi ; la date d'une adaptation est
celle de son annonce, pas de l'option (souvent plus tôt).</li>
<li>Les droits ne se lisent pas dans les données : la fiche dit ce que nos sources voient ; le juridique confirme.</li>
<li>TikTok, Letterboxd, Wattpad : pas d'accès ouvert pour ce type de projet ; nous ne récupérons pas leurs pages.</li>
<li>Le classement est relatif : le haut de la liste est le signal le plus fort de la semaine, pas une garantie de succès.</li>
</ul></section>

<section><h2>11. Où trouver quoi</h2>
<table class="small"><tr><th>Quoi</th><th>Fichier</th></tr>
<tr><td>Collecte de la semaine</td><td><code>scripts/run_watchlist.py</code></td></tr>
<tr><td>Score, statuts, étoile</td><td><code>src/radar/watchlist.py</code> (et <code>web/js/scoring.js</code> dans le navigateur)</td></tr>
<tr><td>Séries et films étrangers</td><td><code>src/radar/sources/screen.py</code></td></tr>
<tr><td>Droits, éditeurs, presse</td><td><code>src/radar/enrich.py</code></td></tr>
<tr><td>Jumeaux ; genres à l'écran</td><td><code>scripts/build_twins.py</code> ; <code>scripts/run_genres.py</code></td></tr>
<tr><td>Banc de test ; grand banc et complément</td><td><code>scripts/run_bench.py</code> ; <code>scripts/run_bench_large.py</code></td></tr>
<tr><td>Méthode en anglais (référence)</td><td><code>docs/04_method.md</code></td></tr>
</table></section>
"""
    css = """
@page { size: A4; margin: 14mm 14mm 15mm; }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: "Segoe UI", Calibri, Arial, sans-serif; color: #1F1A2E; font-size: 10pt; line-height: 1.45; margin: 0; }
.cover { background: #1F1A2E; color: #fff; border-radius: 14px; padding: 20px 24px; }
.cover .k { color: #FF5A4E; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; font-size: 8.6pt; }
.cover h1 { font-size: 24pt; margin: 6px 0 6px; }
.cover p { color: #CFC8E0; margin: 0; font-size: 9.6pt; }
.toc { columns: 2; margin: 12px 0 0 18px; padding: 0; color: #5B3F8C; font-weight: 600; font-size: 9.6pt; }
h2 { font-size: 13.5pt; margin: 18px 0 8px; padding-bottom: 4px; border-bottom: 2px solid #FF5A4E; break-after: avoid; }
h3 { font-size: 11pt; margin: 12px 0 4px; color: #5B3F8C; break-after: avoid; }
p { margin: 5px 0; }
table { width: 100%; border-collapse: collapse; margin: 6px 0 8px; }
table.narrow { width: auto; min-width: 60%; }
tr { break-inside: avoid; }
th { text-align: left; background: #F1EEF7; font-size: 8.6pt; padding: 4px 7px; vertical-align: bottom; }
td { padding: 4px 7px; border-bottom: 1px solid #E4E0EC; vertical-align: top; font-size: 9.4pt; }
table.small td { font-size: 8.6pt; padding: 3px 6px; }
table.small td:first-child { width: 27%; }
.n { text-align: right; white-space: nowrap; }
.d { color: #6B6680; font-size: 8.6pt; }
td .d { font-size: 7.8pt; }
tr.hl td { background: #FFF4F2; }
.f, .formula { font-family: Cambria, Georgia, serif; }
.formula { text-align: center; font-size: 11pt; margin: 8px 0; background: #FAF9FC; border-radius: 8px; padding: 7px; break-inside: avoid; }
.callout { border-left: 4px solid #FF5A4E; background: #FFF4F2; border-radius: 0 10px 10px 0; padding: 8px 12px; margin: 8px 0; break-inside: avoid; }
.kpis { display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px; margin: 10px 0; break-inside: avoid; }
.kpis div { background: #F1EEF7; border-radius: 10px; padding: 8px 10px; }
.kpis b { display: block; font-size: 16pt; line-height: 1.1; }
.kpis b.hot { color: #FF5A4E; } .kpis b.gold { color: #C98A1E; }
.kpis span { color: #6B6680; font-size: 8.6pt; }
.pill { display: inline-block; border-radius: 999px; padding: 1px 9px; font-weight: 700; font-size: 8.4pt; white-space: nowrap; }
.act { background: #FF5A4E; color: #fff; } .prio { background: #E9A23B; color: #1F1A2E; }
.prep { background: #5B3F8C; color: #fff; } .watch { background: #DCD6EA; } .done { background: #ECEAF1; color: #6B6680; }
code { font-family: Consolas, monospace; font-size: 8.6pt; background: #F1EEF7; padding: 0 4px; border-radius: 4px; }
ul { margin: 4px 0 0 18px; padding: 0; } li { margin-bottom: 3px; }
section { break-inside: auto; }
"""
    page = (f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Story Radar · méthodes de calcul</title>'
            f"<style>{css}</style></head><body>{body}</body></html>")
    OUT.mkdir(parents=True, exist_ok=True)
    html = OUT / f"{NAME}.html"
    html.write_text(page, encoding="utf-8")
    pdf = OUT / f"{NAME}.pdf"
    browser = next((b for b in BROWSERS if b.exists()), None)
    if browser is None:
        print(f"saved {html} (no Edge or Chrome to print the PDF)")
        return
    profile = Path(tempfile.mkdtemp(prefix="methods-print-"))
    try:
        subprocess.run([str(browser), "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}",
                        "--no-pdf-header-footer", f"--print-to-pdf={pdf}", html.resolve().as_uri()],
                       check=True, timeout=180, capture_output=True)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    print(f"saved {pdf} ({pdf.stat().st_size / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
