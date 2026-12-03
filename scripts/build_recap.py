"""The team's recap of the project (French), as a PDF, with this week's numbers.

Run:  python scripts/build_recap.py
Reads the results in data/processed and web/data/radar.json, and the screenshots in exports/recap/
(radar.png, fiche.png, tests.png if present). Writes exports/recap/recap.html, then prints it to
exports/Story_Radar_recap_equipe.pdf with Microsoft Edge (or Chrome). Both stay off GitHub.
"""
from __future__ import annotations

import base64
import io
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "data" / "processed"
DIR = ROOT / "exports" / "recap"
PDF = ROOT / "exports" / "Story_Radar_recap_equipe.pdf"
BROWSERS = [Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")]
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
          "octobre", "novembre", "décembre"]


def load(name: str):
    return json.loads((P / name).read_text(encoding="utf-8"))


NBSP = " "   # keeps "29 %" or "11 600" on one line
GENRES_FR = {"Comedy": "comédie", "Thriller & mystery": "thriller et policier", "Drama": "drame",
             "Horror": "horreur", "Fantasy": "fantasy", "Romance": "romance", "Science fiction": "science-fiction",
             "Adventure": "aventure", "Action": "action", "Young adult": "young adult", "Historical": "historique",
             "Supernatural": "surnaturel", "Slice of Life": "tranche de vie", "Romantasy": "romantasy"}


def pct(v: float) -> str:
    return f"{round(100 * v)}{NBSP}%"


def nb(v: int) -> str:
    return f"{v:,}".replace(",", NBSP)


def x(v: float, d: int = 1) -> str:
    return f"{v:.{d}f}".replace(".", ",")


def day(iso: str) -> str:
    y, m, d = (int(p) for p in iso[:10].split("-"))
    return f"{'1er' if d == 1 else d} {MONTHS[m - 1]} {y}"


def picture(name: str, caption: str) -> str:
    """A screenshot from exports/recap/, shrunk to a light JPEG."""
    path = DIR / name
    if not path.exists():
        return ""
    try:
        from PIL import Image
        im = Image.open(path).convert("RGB")
        im.thumbnail((1400, 1400))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=82, optimize=True)
        data, mime = buf.getvalue(), "image/jpeg"
    except ImportError:
        data, mime = path.read_bytes(), "image/png"
    return (f'<figure><img src="data:{mime};base64,{base64.b64encode(data).decode()}" alt="">'
            f"<figcaption>{caption}</figcaption></figure>")


def main() -> None:
    radar = json.loads((ROOT / "web" / "data" / "radar.json").read_text(encoding="utf-8"))
    meta = radar["meta"]
    st = meta["status_counts"]
    stories = radar["stories"]
    prio = [s for s in stories if s["py"].get("priority")]
    L = load("bench_large_summary.json")
    live, big, sus = (L["by_rule"][r]["all"] for r in ("live", "big", "sustained"))
    lf = L["by_format"]
    # the complement with films and series in live action (scripts/run_bench_large.py --live-action)
    LL = load("bench_large_live_action_summary.json") if (P / "bench_large_live_action_summary.json").exists() else None
    complement = ""
    if LL:
        cl, cb, la = LL["by_rule"]["live"]["all"], LL["by_rule"]["big"]["all"], LL["live_action"]
        complement = f"""<tr><td><b>Grand banc, séries et films compris</b></td><td>Complément fixé le 2 décembre : une série
      ou un film en prises de vues réelles tiré de l'histoire (Wikidata) compte aussi comme adaptation ;
      {la["stories_adapted_in_live_action"]} trouvés, dont {la["of_which_without_anime"]} sans anime</td><td>{cl["seen"]} des
      {cl["adapted"]} adaptations vues ; face au hasard : ×{x(cl["vs_chance_within_formats"])} (entre
      {x(cl["vs_chance_within_formats_ci"][0], 2)} et {x(cl["vs_chance_within_formats_ci"][1], 2)}) ; grande communauté :
      ×{x(cb["vs_chance_within_formats"])} (entre {x(cb["vs_chance_within_formats_ci"][0], 2)} et
      {x(cb["vs_chance_within_formats_ci"][1], 2)})</td></tr>"""
    B = load("bench_summary.json")
    otg1, comm = B["by_rule"]["otg1"], B["by_rule"]["community"]
    BT = load("backtest_summary.json")
    T = load("twins.json")["test"]
    G = load("genres_screen.json")
    crowded = [k for k, v in G["genres"].items() if v["level"] == "crowded"]
    rare = [k for k, v in G["genres"].items() if v["level"] == "rare"]
    thr = L.get("big_threshold_last_12_months", {})
    logo = base64.b64encode((ROOT / "web" / "assets" / "logo.svg").read_bytes()).decode()
    n = meta["stories"]
    # works already on screen (since 2 Dec): anime, foreign series and films, for their remake rights
    screen = [(meta.get(k, 0), w) for k, w in (("anime", "anime"), ("series", "séries"), ("films", "films"))]
    screen_counts = (", et, pour leurs droits de remake, " + ", ".join(f"{c} {w}" for c, w in screen if c)
                     + " déjà à l'écran") if any(c for c, _ in screen) else ""

    body = f"""
<header class="cover">
  <div class="brand"><img src="data:image/svg+xml;base64,{logo}" alt=""> Story Radar</div>
  <h1>Le récapitulatif de l'équipe</h1>
  <p class="sub">From Social to Screen · Business Deep Dive Mediawan × Albert School · Team 21<br>
  Christine Durand, Fiona Loison, Gabin Dupre Duval, Gabriel Lejeune</p>
  <p class="date">Point au {day(meta["snapshot"])}</p>
</header>

<section class="tldr">
  <h2>En bref</h2>
  <ul>
    <li><b>La question</b> : quelle histoire (livre, webtoon, manga…) les équipes de Mediawan doivent-elles lire, puis
      optionner, <b>avant que ses droits deviennent chers</b> ?</li>
    <li><b>Le radar</b> suit {n} histoires sur des données publiques. Chaque semaine, il signale celles qui
      accélèrent dans leur communauté alors que le grand public ne les connaît pas encore.</li>
    <li><b>Ce qu'il vaut, testé</b> : il repère tôt le vivier ({live["seen"]} des {live["adapted"]} adaptations en anime du
      grand banc de test, environ {round(live["median_lead_months"])} mois avant l'annonce), mais il ne choisit pas seul :
      à peine mieux que le hasard pour dire laquelle sera adaptée (×{x(live["vs_chance_within_formats"])}).</li>
    <li><b>Ce qui trie mieux</b> : une accélération sur une communauté déjà grande (×{x(big["vs_chance_within_formats"])}).
      Ces alertes sont marquées <b>★ prioritaires</b>.</li>
    <li><b>Ce qui reste humain</b> : lire l'histoire, vérifier qui détient les droits, juger si elle va au catalogue.</li>
  </ul>
  <div class="kpis">
    <div><b>{n}</b><span>histoires suivies</span></div>
    <div><b class="hot">{st.get("Act now", 0)}</b><span>« Agir maintenant »</span></div>
    <div><b>{len(prio)}</b><span>★ prioritaire{"s" if len(prio) > 1 else ""}</span></div>
    <div><b>{round(live["median_lead_months"])} mois</b><span>d'avance médiane</span></div>
  </div>
</section>

<section>
  <h2>1. Le cadrage</h2>
  <p>Le brief demande un radar qui repère, avec des données publiques, ce qui émerge avant que ce soit une tendance
  installée, et qui aide une décision. Nous avons pris l'axe <b>contenus et propriétés intellectuelles</b>, et la
  décision : <b>acheter tôt des droits d'adaptation</b> (option) sur des histoires qui montent.</p>
  <table class="compact">
    <tr><th>Date</th><th>Étape</th></tr>
    <tr><td>Ven. 27 nov., 13 h</td><td>On the Grill 1 : fait</td></tr>
    <tr><td><b>Ven. 4 déc., 11 h</b></td><td><b>On the Grill 2</b> : prototype et ce qu'on a fait des retours</td></tr>
    <tr><td>Jeu. 10 déc., 18 h</td><td>Livrables finaux sur Inside, <b>en anglais</b> : prototype et note de cadrage de 2 à 4 pages</td></tr>
    <tr><td>Ven. 11 déc.</td><td>Finale chez Mediawan (46 avenue de Breteuil) pour les équipes retenues</td></tr>
    <tr><td>Dim. 13 déc., 23 h 59</td><td>Évaluation entre pairs</td></tr>
  </table>
  <p class="note">Rappel du brief : toute publication sur le cas (photos, LinkedIn) doit être validée par Mediawan et ne
  pas contenir de résultats confidentiels.</p>
</section>

<section>
  <h2>2. Comment le radar décide</h2>
  <div class="three">
    <div><h3>1 · Le buzz accélère-t-il&nbsp;?</h3><p>Webtoons, mangas, manhua, light novels : gain de fans AniList sur 90 jours.
      Livres : ajouts de lecteurs Open Library sur 24 h contre la semaine d'avant. Chaque histoire est classée parmi celles
      de son format.</p></div>
    <div><h3>2 · Se propage-t-il&nbsp;?</h3><p>Sa page Wikipedia est récente, ou ses vues montent d'au moins 25 %.</p></div>
    <div><h3>3 · Le grand public <span class="nw">l'ignore-t-il&nbsp;?</span></h3><p>Pas de page Wikipedia en anglais, ou moins de 6 000 vues par
      mois.</p></div>
  </div>
  <p class="formula">Score = 100 × (0,60 × accélération + 0,25 × méconnaissance + 0,15 × diffusion)</p>
  <table>
    <tr><th>Statut</th><th>Règle</th><th>Que faire</th></tr>
    <tr><td><span class="pill act">Agir maintenant</span></td><td>Dans les 10 % qui accélèrent le plus dans son format, et le grand public l'ignore</td><td>Contacter l'ayant droit</td></tr>
    <tr><td><span class="pill prio">★ prioritaire</span></td><td>Agir maintenant, avec déjà une grande communauté : plus de {nb(thr.get("Manga", 11600))} fans pour un manga, {nb(thr.get("Webtoon", 12100))} pour un webtoon, {nb(thr.get("Manhua", 4300))} pour un manhua (la médiane du grand banc)</td><td>À lire en premier</td></tr>
    <tr><td><span class="pill prep">Préparer</span></td><td>Dans les 40 % qui accélèrent le plus</td><td>La lire, vérifier les droits</td></tr>
    <tr><td><span class="pill watch">Surveiller</span></td><td>Les autres</td><td>La garder sur la liste</td></tr>
    <tr><td><span class="pill done">Déjà adaptée</span></td><td>Une adaptation existe ou est annoncée (AniList, Wikipedia, Wikidata)</td><td>Droits probablement pris</td></tr>
  </table>
  <p>Autour du score, la fiche de chaque histoire ajoute ce que le buzz ne dit pas : la <b>fenêtre d'achat</b> (ouverte,
  se referme, déjà connue, contrat signalé ?), les <b>contrats</b> repérés (Wikidata, presse professionnelle), <b>qui
  contacter</b> (éditeur d'origine, éditeurs étrangers), un <b>format conseillé</b>, le <b>potentiel</b> (saga,
  traductions), ses <b>jumeaux</b> (les adaptations passées qui lui ressemblaient) et la place de son <b>genre à
  l'écran</b>.</p>
</section>

<section>
  <h2>3. Les données</h2>
  <p>{n} histoires au {day(meta["snapshot"])} : {meta.get("webtoons", 0)} webtoons, {meta.get("manga", 0)} mangas,
  {meta.get("manhua", 0)} manhua, {meta.get("light_novels", 0)} light novels, {meta.get("books", 0)} livres{screen_counts}.
  Données publiques uniquement, API officielles, aucune donnée personnelle.</p>
  <table>
    <tr><th>Source</th><th>Ce qu'elle mesure</th></tr>
    <tr><td><b>AniList</b></td><td>Fans des webtoons (Corée), mangas (Japon), manhua (Chine), light novels (Japon) et anime, avec leur historique jour par jour</td></tr>
    <tr><td><b>Wikipedia dans leur langue</b></td><td>Séries et films étrangers récents : leur place dans les 1 000 pages les plus lues chez eux, et les vues de leur page (14 langues)</td></tr>
    <tr><td><b>Open Library</b></td><td>Lecteurs de livres : ajouts « à lire » des dernières 24 h</td></tr>
    <tr><td><b>Wikipedia</b></td><td>Le grand public : la page existe-t-elle, combien de vues par mois</td></tr>
    <tr><td><b>Wikidata</b></td><td>Adaptations existantes ou annoncées, séries de livres, éditeurs, genres adaptés à l'écran chaque année</td></tr>
    <tr><td><b>MangaUpdates</b></td><td>Éditeurs d'origine et étrangers, licence anglaise, nombre de chapitres</td></tr>
    <tr><td><b>Open Library, éditions</b></td><td>Langues de traduction et éditeurs des livres</td></tr>
    <tr><td><b>Presse professionnelle</b></td><td>Deadline, Variety, The Hollywood Reporter, Anime News Network : annonces de contrats, archivées</td></tr>
    <tr><td><b>Google Trends</b></td><td>Recherches du grand public, pour les tests sur le passé</td></tr>
    <tr><td><b>Reddit, YouTube</b></td><td>En cours dans l'équipe : le code est prêt, il faut des clés d'API gratuites</td></tr>
  </table>
</section>

<section>
  <h2>4. Ce que disent les tests</h2>
  <p>Chaque règle est fixée à l'avance, puis rejouée mois par mois sur le passé, avec seulement ce qu'on savait à
  l'époque. On compte les adaptations vues avant leur annonce, et les histoires populaires jamais adaptées qui sonnent
  aussi (les fausses alertes).</p>
  <table>
    <tr><th>Test</th><th>Sur quoi</th><th>Résultat</th></tr>
    <tr><td><b>Premier test</b> (On the Grill 1)</td><td>4 adaptations, règle des recherches Google</td><td>{BT["adapted_flagged"]} sur {BT["adapted_total"]} vues, jusqu'à 42 mois avant le contrat (Solo Leveling)</td></tr>
    <tr><td><b>Fausses alertes</b></td><td>16 histoires populaires sans adaptation connue</td><td>{BT["controls_flagged"]} sur {BT["controls_total"]} vraies non-adaptées sonnent aussi (précision {pct(BT["precision"])}) ; {BT["controls_found_adapted"]} « témoins » étaient en fait achetés (la série Twisted, repérée 3 ans avant Netflix)</td></tr>
    <tr><td><b>Banc de test</b></td><td>19 adaptations, 21 histoires jamais adaptées, 4 règles</td><td>{otg1["seen"]} sur {otg1["adapted"]} vues, {round(otg1["median_lead_months"])} mois avant ; mais {otg1["false_alarms"]} témoins sur {otg1["controls"]} sonnent aussi : précision {pct(otg1["precision"])} contre {pct(B["base_rate"])} au hasard</td></tr>
    <tr><td><b>Grand banc</b></td><td>{lf["all"]["stories"]} mangas, webtoons et manhua choisis automatiquement, 8 règles fixées avant de récupérer les données</td><td>Le radar voit {live["seen"]} des {live["adapted"]} adaptations, {round(live["median_lead_months"])} mois avant ; face au hasard dans chaque format : ×{x(live["vs_chance_within_formats"])} (entre {x(live["vs_chance_within_formats_ci"][0], 2)} et {x(live["vs_chance_within_formats_ci"][1], 2)})</td></tr>
    <tr><td><b>Grande communauté</b></td><td>La seule variante qui fait mieux à coup sûr</td><td>×{x(big["vs_chance_within_formats"])} face au hasard (entre {x(big["vs_chance_within_formats_ci"][0], 2)} et {x(big["vs_chance_within_formats_ci"][1], 2)}), {x(big["monthly_lift_within_formats"])} fois plus d'alertes par mois pour une future adaptation ; mais {big["seen"]} adaptations vues au lieu de {live["seen"]}</td></tr>
    {complement}
    <tr><td><b>Autres variantes</b></td><td>Accélération qui dure, note des lecteurs, lecteurs actifs</td><td>Pas de gain net (accélération qui dure : ×{x(sus["vs_chance_within_formats"])}, intervalle qui touche 1)</td></tr>
    <tr><td><b>Jumeaux</b></td><td>Chaque histoire du banc comparée à ses 3 plus proches voisines</td><td>{pct(T["accuracy"])} de bonnes réponses contre {pct(T["majority_rate"])} sans réfléchir : ils expliquent une histoire, ils ne prédisent pas un achat</td></tr>
    <tr><td><b>Genres à l'écran</b></td><td>Films et séries adaptés d'un livre, manga ou webtoon, {G["recent_years"][0]}–{G["recent_years"][1]} (Wikidata)</td><td>Déjà très adaptés : {", ".join(GENRES_FR.get(c, c.lower()) for c in crowded)} ; encore rares : {", ".join(GENRES_FR.get(r, r.lower()) for r in rare)}</td></tr>
  </table>
  <div class="callout"><b>Le message à retenir.</b> Le buzz construit le vivier, environ deux ans et demi avant les
  contrats ; il ne choisit pas l'histoire qui sera achetée. Le radar sert à <b>repérer tôt et trier</b>. Le choix
  repose sur ce que le buzz ne mesure pas : droits encore libres, genre et format adaptés au catalogue, lecture. Pour
  Mediawan, une histoire populaire jamais adaptée n'est pas une erreur du radar : c'est peut-être une opportunité.</div>
  <p class="note">Pourquoi « format par format » : la moitié des mangas du grand banc ont eu un anime, moins d'un webtoon
  sur dix ({lf.get("Manga", {}).get("adapted", 0)} sur {lf.get("Manga", {}).get("stories", 0)} mangas,
  {lf.get("Webtoon", {}).get("adapted", 0)} sur {lf.get("Webtoon", {}).get("stories", 0)} webtoons). Une règle qui sonne
  surtout pour les mangas paraîtrait meilleure sans mieux trier ; chaque règle est donc comparée au hasard dans chaque
  format. Les adaptations des webtoons en séries coréennes n'existent pas sur AniList : sur les webtoons, le grand banc
  dit peu.</p>
</section>

<section>
  <h2>5. L'interface</h2>
  <p>Une application web en français, sans framework. On peut tout régler, et ajouter des idées sous forme
  d'extensions.</p>
  <ul class="cols">
    <li><b>Radar</b> : jauges, radar en 3D (une balise par histoire, haute comme son score), plan, carte, journal,
      les 5 signaux les plus forts.</li>
    <li><b>Liste</b> : filtres par format, statut, genre, année, fenêtre d'achat ; export en tableur.</li>
    <li><b>Fiche</b> d'une histoire : que faire, pourquoi, d'où vient le score, jumeaux, contact et format, droits et
      contrats, potentiel, courbes de fans et de vues.</li>
    <li><b>Suivi</b> : le tableau de l'équipe (repérée, lue, droits vérifiés, proposée, écartée).</li>
    <li><b>La semaine</b> : les 5 histoires à regarder, à imprimer en PDF ; <b>Dossier</b> d'une histoire pour un
      comité ; <b>Comparer</b> jusqu'à 3 histoires.</li>
    <li><b>Tests</b>, <b>Méthode</b> (règles, sources, limites) et <b>Réglages</b> (poids, seuils, périmètre,
      extensions).</li>
  </ul>
  {picture("radar.png", "L'accueil : le radar de la semaine, le journal et les cinq signaux les plus forts.")}
  {picture("fiche.png", "La fiche d'une histoire : statut, pourquoi, et ce qu'il faut vérifier avant d'appeler l'ayant droit.")}
</section>

<section>
  <h2>6. Comment l'utiliser</h2>
  <ul>
    <li><b>Le fichier joint</b> <code>story_radar_interface.html</code> : double-clic, il s'ouvre dans le navigateur sans
      rien installer, avec les données du {day(meta["snapshot"])} (les couvertures s'affichent si l'ordinateur est en
      ligne). Votre suivi est gardé dans votre navigateur. Fichier interne à l'équipe : il contient le logo de Mediawan
      et des résumés d'éditeurs, ne pas le publier.</li>
    <li><b>La version complète</b> (code et méthode sur GitHub : github.com/glejeune30/mediawan-social-to-screen) :
      <code>lancer_app.bat</code>, ou <code>python server.py</code>, puis <code>http://localhost:8600</code>. Le bouton
      « Rafraîchir les données » relance la collecte (environ 25 minutes).</li>
    <li><b>Chaque matin</b> : <code>collecte_quotidienne.bat</code> peut tourner tout seul (tâche Windows, commande
      dans <code>web/README.md</code>). Chaque collecte est archivée : dans quelques semaines on pourra tester les
      alertes confirmées et les livres.</li>
  </ul>
</section>

<section>
  <h2>7. Prochaines étapes</h2>
  <ul>
    <li><b>On the Grill 2 (4 déc.)</b> : montrer le grand banc (règles fixées avant, résultats honnêtes), l'étiquette
      prioritaire, l'interface, et ce qu'on a fait des retours de l'On the Grill 1.</li>
    <li><b>Reddit et YouTube</b> : les brancher, puis les passer au banc de test. Une source n'entre dans le score que si
      elle trie mieux que le hasard.</li>
    <li><b>Livres</b> : Open Library ne garde pas d'historique ; nos collectes quotidiennes en construisent un, pour
      tester les livres comme les BD.</li>
    <li><b>Romans web coréens</b> : AniList n'en liste presque pas, il faudrait une autre source.</li>
    <li><b>Livrables du 10 déc.</b> : prototype et note de cadrage de 2 à 4 pages, en anglais.</li>
  </ul>
</section>

<section>
  <h2>8. Où trouver quoi</h2>
  <table class="compact">
    <tr><td><code>README.md</code></td><td>Le projet en une page, ce qui est fait</td></tr>
    <tr><td><code>docs/04_method.md</code></td><td>La méthode et tous les tests (sections 7 à 10)</td></tr>
    <tr><td><code>web/README.md</code></td><td>L'interface : options, extensions, collecte du matin</td></tr>
    <tr><td><code>scripts/run_watchlist.py</code></td><td>La collecte et le score</td></tr>
    <tr><td><code>scripts/run_bench.py</code>, <code>run_bench_large.py</code></td><td>Les deux bancs de test</td></tr>
    <tr><td><code>presentation/</code></td><td>Le support, le texte et les fiches de l'On the Grill 1</td></tr>
  </table>
</section>
"""
    page = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<title>Story Radar · récapitulatif de l'équipe</title>
<style>
@page {{ size: A4; margin: 15mm 15mm 16mm; }}
* {{ box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ font-family: "Segoe UI", Calibri, Arial, sans-serif; color: #1F1A2E; font-size: 10.5pt; line-height: 1.45; margin: 0; }}
h1, h2, h3 {{ font-family: "Segoe UI Semibold", "Segoe UI", Arial, sans-serif; }}
.cover {{ background: #1F1A2E; color: #fff; border-radius: 14px; padding: 22px 26px; position: relative; overflow: hidden; }}
.cover::after {{ content: ""; position: absolute; right: -60px; top: -80px; width: 240px; height: 240px; border-radius: 50%;
  border: 1.5px solid rgba(155,125,210,.5); box-shadow: 0 0 0 38px rgba(155,125,210,.08), 0 0 0 76px rgba(155,125,210,.05); }}
.brand {{ display: flex; align-items: center; gap: 10px; font-weight: 700; color: #FF5A4E; letter-spacing: .06em;
  text-transform: uppercase; font-size: 9.5pt; }}
.brand img {{ width: 30px; height: 30px; }}
.cover h1 {{ font-size: 25pt; margin: 10px 0 6px; line-height: 1.1; }}
.cover .sub {{ color: #CFC8E0; margin: 0; }}
.cover .date {{ color: #fff; margin: 10px 0 0; font-weight: 600; }}
h2 {{ font-size: 14.5pt; margin: 20px 0 8px; padding-bottom: 4px; border-bottom: 2px solid #FF5A4E; break-after: avoid; }}
h3 {{ font-size: 10.5pt; margin: 0 0 4px; color: #5B3F8C; }}
section {{ break-inside: auto; }}
.tldr ul {{ margin: 0 0 10px 18px; padding: 0; }}
.tldr li {{ margin-bottom: 4px; }}
.kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; break-inside: avoid; }}
.kpis div {{ background: #F1EEF7; border-radius: 10px; padding: 9px 12px; }}
.kpis b {{ display: block; font-size: 17pt; line-height: 1.1; }}
.kpis b.hot {{ color: #FF5A4E; }}
.kpis span {{ color: #6B6680; font-size: 9pt; }}
table {{ width: 100%; border-collapse: collapse; margin: 6px 0 8px; break-inside: auto; }}
tr {{ break-inside: avoid; }}
th {{ text-align: left; background: #F1EEF7; font-size: 9pt; padding: 5px 7px; }}
td {{ padding: 5px 7px; border-bottom: 1px solid #E4E0EC; vertical-align: top; font-size: 9.5pt; }}
table.compact td, table.compact th {{ padding: 3px 7px; }}
.three {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; break-inside: avoid; }}
.three div {{ background: #F1EEF7; border-radius: 10px; padding: 9px 11px; }}
.three p {{ margin: 0; font-size: 9.5pt; }}
.nw {{ white-space: nowrap; }}
.formula {{ font-family: Cambria, Georgia, serif; font-size: 12pt; text-align: center; margin: 10px 0; }}
.pill {{ display: inline-block; border-radius: 999px; padding: 1px 9px; font-weight: 700; font-size: 8.5pt; white-space: nowrap; }}
.act {{ background: #FF5A4E; color: #fff; }} .prio {{ background: #E9A23B; color: #1F1A2E; }}
.prep {{ background: #5B3F8C; color: #fff; }} .watch {{ background: #DCD6EA; }} .done {{ background: #ECEAF1; color: #6B6680; }}
.callout {{ border-left: 4px solid #FF5A4E; background: #FFF4F2; border-radius: 0 10px 10px 0; padding: 9px 13px; margin: 10px 0; break-inside: avoid; }}
.note {{ color: #6B6680; font-size: 9pt; }}
ul.cols {{ columns: 2; column-gap: 18px; margin: 4px 0 8px 18px; padding: 0; }}
ul.cols li {{ break-inside: avoid; margin-bottom: 4px; }}
figure {{ margin: 10px 0; break-inside: avoid; }}
figure img {{ width: 100%; border-radius: 8px; border: 1px solid #E4E0EC; }}
figcaption {{ color: #6B6680; font-size: 8.5pt; margin-top: 3px; }}
code {{ font-family: Consolas, monospace; font-size: 9pt; background: #F1EEF7; padding: 0 4px; border-radius: 4px; }}
</style></head><body>{body}</body></html>"""
    DIR.mkdir(parents=True, exist_ok=True)
    out_html = DIR / "recap.html"
    out_html.write_text(page, encoding="utf-8")
    browser = next((b for b in BROWSERS if b.exists()), None)
    if browser is None:
        print(f"saved {out_html} (no Edge or Chrome found to print the PDF)")
        return
    profile = Path(tempfile.mkdtemp(prefix="recap-print-"))
    try:
        subprocess.run([str(browser), "--headless=new", "--disable-gpu", "--no-first-run",
                        f"--user-data-dir={profile}", "--no-pdf-header-footer",
                        f"--print-to-pdf={PDF}", out_html.resolve().as_uri()],
                       check=True, timeout=180, capture_output=True)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    print(f"saved {PDF} ({PDF.stat().st_size / 1e6:.1f} MB) from {out_html}")


if __name__ == "__main__":
    main()
