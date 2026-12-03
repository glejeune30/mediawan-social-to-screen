// View: the tests. 1) the test bench (scripts/run_bench.py): every rule replayed month by month on
// 19 adapted stories and 21 never-adapted ones; 2) the first tests shown at On the Grill 1.
import { timeline } from "../charts.js";
import { esc, fmtMonths, fmtDate, icon, nf } from "../ui.js";
import { median } from "./common.js";

export const title = "Tests";

/** "73,104 AniList fans" -> "73 104 fans AniList" ; "5,438 want to read" -> "5 438 « à lire »". */
function popularity(txt) {
  const m = /^([\d,]+)\s+(.*)$/.exec(txt || "");
  if (!m) return txt || "—";
  const n = nf.format(Number(m[1].replace(/,/g, "")));
  if (/AniList fans/i.test(m[2])) return `${n} fans AniList`;
  if (/want to read/i.test(m[2])) return `${n} « à lire »`;
  return `${n} ${m[2]}`;
}

const VERDICTS = {
  "False alarm": ["Fausse alerte", "v-false"],
  "No alert": ["Pas d'alerte", "v-none"],
  "Adapted after all: alert before the deal": ["Achetée en fait : alerte avant le contrat", "v-found"],
  "Adapted after all: alert around the deal": ["Achetée en fait : alerte au moment du contrat", "v-found"],
  "Adapted after all: missed": ["Achetée en fait : pas d'alerte", "v-found"],
};

// The rules replayed by the test bench, in plain words.
const RULES = {
  otg1: ["Recherches Google", "Les recherches doublent (3 derniers mois contre les 6 d'avant), deux mois de suite. La règle de l'On the Grill 1."],
  community: ["Communauté, grand public absent", "Les fans AniList ou les recherches Google accélèrent, et le grand public l'ignore encore. Le plus proche du radar en ligne."],
  double: ["Double confirmation", "Deux sources s'allument dans les mêmes 3 mois (fans AniList, recherches Google, page Wikipedia nouvelle ou en hausse), et le grand public l'ignore encore."],
  double_slow: ["Double confirmation + succès lents", "La double confirmation, plus un chemin pour les histoires qui montent lentement (12 mois de hausse)."],
};

const pct = (v) => (v === null || v === undefined ? "—" : `${Math.round(v * 100)} %`);

function benchSection(b) {
  const s = b.summary;
  const rows = Object.entries(s.by_rule).map(([id, r]) => {
    const [name, desc] = RULES[id] || [id, s.rules[id]];
    return `<tr class="${id === s.live_rule ? "row-adopted" : ""}">
      <td><b>${esc(name)}</b>${id === s.live_rule ? ` <span class="pill pill-sm" style="--pill:var(--coral);--pill-text:#fff">radar en ligne</span>` : ""}
        <div class="muted" style="font-size:12.5px">${esc(desc)}</div></td>
      <td class="num">${r.seen}/${r.adapted}</td>
      <td class="num">${r.median_lead_months !== null ? `${fmtMonths(r.median_lead_months)} mois` : "—"}</td>
      <td class="num" style="color:var(--coral)">${r.false_alarms}/${r.controls}</td>
      <td class="num"><b>${pct(r.precision)}</b></td></tr>`;
  }).join("");
  const chance = `<tr class="row-chance"><td><b>Sonner pour tout le monde</b>
      <div class="muted" style="font-size:12.5px">La barre à battre : une règle qui sonnerait pour chaque histoire.</div></td>
    <td class="num">${s.adapted_total}/${s.adapted_total}</td><td class="num">—</td>
    <td class="num" style="color:var(--coral)">${s.controls_total}/${s.controls_total}</td><td class="num"><b>${pct(s.base_rate)}</b></td></tr>`;

  const by = (rule, role) => b.results.filter((r) => r.rule === rule && r.role === role);
  const cell = (r) => !r.alert_month ? `<span class="muted">pas d'alerte</span>`
    : r.role === "adapted" ? `<b style="color:var(--plum)">${fmtMonths(r.lead_months)} mois avant</b>`
      : `<span style="color:var(--coral);font-weight:700">alerte</span>`;
  const table = (role) => by("otg1", role).map((r) => {
    const live = by(s.live_rule, role).find((x) => x.title === r.title);
    return `<tr><td><b>${esc(r.title)}</b>${r.role === "adapted" && r.source_url
      ? ` <a href="${esc(r.source_url)}" target="_blank" rel="noopener" title="${esc(r.announcement_event || "")}">${icon("external", 13)}</a>` : ""}</td>
      <td>${r.format === "Book" ? "Livre" : "Webtoon"}</td>
      <td class="nowrap">${esc(fmtDate(r.role === "adapted" ? r.deal : r.first_published, { month: "short", year: "numeric" }))}</td>
      <td class="nowrap">${cell(r)}</td><td class="nowrap">${live ? cell(live) : "—"}</td></tr>`;
  }).join("");

  return `
  <section class="card fade-in">
    <div class="card-head"><h2>Le banc de test : ${s.adapted_total} adaptations, ${s.controls_total} témoins jamais adaptés</h2>
      <span class="hint">Chaque règle est rejouée mois par mois, avec seulement ce qu'on savait à l'époque.</span></div>
    <div class="table-wrap" style="box-shadow:none;border:1px solid var(--line)"><table class="bench">
      <thead><tr><th>Règle</th><th>Adaptations vues avant le contrat</th><th>Avance médiane</th><th>Témoins qui sonnent aussi</th><th>Précision</th></tr></thead>
      <tbody>${rows}${chance}</tbody></table></div>
    <p class="muted" style="font-size:13px;margin:12px 0 0">Précision = part des alertes suivies d'un vrai contrat.
      Signaux : fans AniList (historique quotidien), recherches Google, création et vues de la page Wikipedia.
      Chaque date de contrat vient de la presse spécialisée (lien sur le titre).</p>
  </section>

  <section class="card fade-in">
    <div class="card-head"><h2>Histoire par histoire</h2>
      <span class="hint">Recherches Google contre la règle la plus proche du radar en ligne.</span></div>
    <div class="two-tables">
      <div><h3>Adaptées (date du contrat)</h3><div class="table-wrap" style="box-shadow:none;border:1px solid var(--line)"><table>
        <thead><tr><th>Histoire</th><th>Format</th><th>Contrat</th><th>Recherches</th><th>Radar en ligne</th></tr></thead>
        <tbody>${table("adapted")}</tbody></table></div></div>
      <div><h3>Jamais adaptées (date de parution)</h3><div class="table-wrap" style="box-shadow:none;border:1px solid var(--line)"><table>
        <thead><tr><th>Histoire</th><th>Format</th><th>Parution</th><th>Recherches</th><th>Radar en ligne</th></tr></thead>
        <tbody>${table("control")}</tbody></table></div></div>
    </div>
  </section>`;
}

// The large bench's rules (scripts/run_bench_large.py), in plain words.
const LARGE_RULES = {
  live: ["Radar en ligne", "Dans les 10 % de son format qui gagnent le plus de fans en 3 mois, et le grand public l'ignore encore."],
  bench: ["Règle du premier banc", "+30 % de fans en 3 mois, deux mois de suite, grand public absent."],
  quality: ["+ bien notée", "Radar en ligne, et une note moyenne des lecteurs d'au moins 75/100."],
  engaged: ["+ lecteurs actifs", "Radar en ligne, et une part de fans en train de la lire au-dessus de la médiane du format."],
  sustained: ["Accélération qui dure", "Dans les 10 % au moins 3 mois sur les 4 derniers, grand public absent."],
  big: ["+ grande communauté", "Radar en ligne, et plus de fans que la moitié des histoires du format."],
  quality_sustained: ["Qui dure et bien notée", "Accélération qui dure, et une note d'au moins 75/100."],
  no_filter: ["Sans le filtre grand public", "Les 10 % qui accélèrent le plus, que le grand public les connaisse ou non."],
};
const FMT_FR = { Manga: "Mangas", Webtoon: "Webtoons", Manhua: "Manhua" };
const pts = (v) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(Math.round(v * 100))}`;
const fx = (v) => (v === null || v === undefined ? "—" : v.toFixed(1).replace(".", ","));
const fx2 = (v) => (v === null || v === undefined ? "—" : v.toFixed(2).replace(".", ","));   // intervals near 1

/** The large bench: ~480 comics chosen automatically, rules fixed before fetching the data. */
function largeBenchSection(L) {
  if (!L) return "";
  const all = L.by_format.all;
  const live = L.by_rule.live.all;
  const rows = Object.entries(L.by_rule).map(([id, r]) => {
    const a = r.all;
    const [name, desc] = LARGE_RULES[id] || [id, L.rules[id]];
    const gain = a.within_formats_gain_vs_live_ci;
    const sure = gain && (gain[0] > 0 ? "up" : gain[1] < 0 ? "down" : "");
    const oe = a.vs_chance_within_formats, oeCi = a.vs_chance_within_formats_ci;
    const mh = a.monthly_lift_within_formats, mhCi = a.monthly_lift_within_formats_ci;
    return `<tr class="${id === "live" ? "row-adopted" : ""}">
      <td><b>${esc(name)}</b>${id === "live" ? ` <span class="pill pill-sm" style="--pill:var(--coral);--pill-text:#fff">aujourd'hui</span>` : ""}
        <div class="muted" style="font-size:12.5px">${esc(desc)}</div></td>
      <td class="num">${a.alerts}</td>
      <td class="num">${a.seen}/${a.adapted}</td>
      <td class="num" style="color:var(--coral)">${a.false_alarms}/${a.controls}</td>
      <td class="num">${pct(a.precision)}</td>
      <td class="num">${oe ? `<b>×${fx(oe)}</b><div class="muted" style="font-size:12px">${fx2(oeCi[0])} à ${fx2(oeCi[1])}</div>` : "—"}</td>
      <td class="num">${gain ? `<span class="${sure === "up" ? "gain-up" : sure === "down" ? "gain-down" : "muted"}">${gain[0] > 0 ? "+" : ""}${fx2(gain[0])} à ${gain[1] > 0 ? "+" : ""}${fx2(gain[1])}</span>` : "—"}</td>
      <td class="num">${mh ? `<b>×${fx(mh)}</b><div class="muted" style="font-size:12px">${fx2(mhCi[0])} à ${fx2(mhCi[1])}</div>` : "—"}</td>
      <td class="num">${a.median_lead_months !== null ? `${fmtMonths(a.median_lead_months)} mois` : "—"}</td></tr>`;
  }).join("");
  const chance = `<tr class="row-chance"><td><b>Sonner pour tout le monde</b>
      <div class="muted" style="font-size:12.5px">La barre à battre : la part d'histoires adaptées dans le banc.</div></td>
    <td class="num">${all.stories}</td><td class="num">${all.adapted}/${all.adapted}</td>
    <td class="num" style="color:var(--coral)">${all.stories - all.adapted}/${all.stories - all.adapted}</td>
    <td class="num">${pct(all.base_rate)}</td><td class="num"><b>×1</b></td><td class="num">—</td><td class="num">×1</td><td class="num">—</td></tr>`;
  const formats = Object.keys(FMT_FR).filter((f) => L.by_format[f]?.stories);
  return `
  <section class="card fade-in">
    <div class="card-head"><h2>Le grand banc : ${all.stories} mangas, webtoons et manhua choisis automatiquement</h2>
      <span class="hint">Règles fixées avant de récupérer les données, rejouées mois par mois sur l'historique d'AniList.</span></div>
    <div class="kpis" style="margin-bottom:14px">
      <div class="kpi"><div class="v">${all.stories}</div><div class="l">Histoires</div><div class="s">parues en 2018–2022, les plus suivies</div></div>
      <div class="kpi"><div class="v">${all.adapted}</div><div class="l">Adaptées en anime</div><div class="s">hasard : ${pct(all.base_rate)}</div></div>
      <div class="kpi hot"><div class="v">×${fx(live.vs_chance_within_formats)}</div><div class="l">Radar face au hasard</div><div class="s">format par format, ${ci(live.vs_chance_within_formats_ci)}</div></div>
      <div class="kpi"><div class="v">${live.median_lead_months !== null ? `${fmtMonths(live.median_lead_months)} mois` : "—"}</div><div class="l">D'avance (médiane)</div><div class="s">${live.seen} adaptations vues à temps</div></div>
    </div>
    <div class="table-wrap" style="box-shadow:none;border:1px solid var(--line)"><table class="bench">
      <thead><tr><th>Règle</th><th>Alertes</th><th>Adaptations vues à temps</th><th>Témoins qui sonnent</th>
        <th>Précision brute</th><th>Face au hasard, format par format</th><th>Écart avec le radar en ligne</th>
        <th>Mois par mois</th><th>Avance médiane</th></tr></thead>
      <tbody>${rows}${chance}</tbody></table></div>
    <div class="fmt-split">${formats.map((f) => {
      const b = L.by_format[f], r = L.by_rule.live[f];
      return `<span><b>${FMT_FR[f]}</b> : ${b.stories} histoires, ${b.adapted} adaptées (hasard ${pct(b.base_rate)}) ·
        radar en ligne ${pct(r.precision)} de précision, ${r.seen}/${r.adapted} vues</span>`;
    }).join("")}</div>
    <p class="muted" style="font-size:13px;margin:12px 0 0">Adaptée = un anime adapté de l'histoire est listé sur AniList ;
      date du contrat = le jour où AniList crée la fiche de l'anime, donc à son annonce (au jour près pour Solo Leveling et
      Viral Hit). Une alerte compte si elle arrive au moins 3 mois avant. Témoins = aucune adaptation sur AniList ni sur
      Wikidata, suivis 46 mois après leur parution.
      <b>Format par format</b> : la moitié des mangas du banc ont eu un anime, moins d'un webtoon sur dix ; une règle qui
      sonne surtout pour les mangas aurait donc une meilleure précision brute sans mieux trier. Chaque règle est comparée
      au hasard à l'intérieur de chaque format (×1 = pas mieux que le hasard), puis les formats sont combinés.
      <b>Mois par mois</b> : combien de fois plus souvent elle sonne pour une future adaptation que pour un témoin ; une
      règle plus rare n'y gagne rien d'office. Fourchettes à 95 % (tirages au sort des histoires) ; écart sûr en vert ou
      en rouge, incertain en gris.</p>
    ${largeLesson(L)}
  </section>`;
}

const ruleName = (id) => `« ${(LARGE_RULES[id] || [id])[0]} »`;
const ci = (c) => `entre ${fx2(c[0])} et ${fx2(c[1])}`;
/** Variants better than chance for sure within each format (95 % interval above 1), best first. */
const sureBetterThanChance = (L) => Object.entries(L.by_rule)
  .filter(([id, r]) => id !== "live" && r.all.vs_chance_within_formats_ci?.[0] > 1 && r.all.monthly_lift_within_formats_ci?.[0] > 1)
  .sort((a, b) => b[1].all.vs_chance_within_formats - a[1].all.vs_chance_within_formats).map(([id]) => id);

/** The large bench's answer to "can the radar choose better?", shown at the top of the page. */
function largeHeadline(L) {
  const li = L?.by_rule?.live?.all;
  if (!li) return "";
  const best = sureBetterThanChance(L)[0];
  const b = best && L.by_rule[best].all;
  const beatsLive = b && b.within_formats_gain_vs_live_ci?.[0] > 0;
  return `<div class="callout lesson fade-in"><b>Ce que le grand banc ajoute.</b> Sur ${L.by_format.all.stories} mangas,
    webtoons et manhua choisis automatiquement, le radar en ligne voit ${li.seen} adaptations sur ${li.adapted},
    ${fmtMonths(li.median_lead_months)} mois avant l'annonce en médiane. Mais pour dire laquelle sera adaptée, il fait à peine
    mieux que le hasard dans chaque format : ×${fx(li.vs_chance_within_formats)} (${ci(li.vs_chance_within_formats_ci)}). ${b
      ? `Une seule variante fait mieux que le hasard à coup sûr : ${ruleName(best)}, ×${fx(b.vs_chance_within_formats)}
         (${ci(b.vs_chance_within_formats_ci)}), avec ${fx(b.monthly_lift_within_formats)} fois plus d'alertes par mois pour une
         future adaptation. Elle voit en revanche ${b.seen} adaptations au lieu de ${li.seen}${beatsLive ? "" : `, et son avance
         sur le radar en ligne n'est pas certaine (${ci(b.within_formats_gain_vs_live_ci)})`}. Le radar garde donc sa règle et
         marque ces alertes comme <b>prioritaires</b>.`
      : "Aucune variante ne fait mieux que le hasard à coup sûr."}</div>`;
}

/** What the large bench says, written from its numbers. */
function largeLesson(L) {
  const sure = sureBetterThanChance(L);
  const better = Object.keys(L.by_rule).filter((id) => id !== "live" && L.by_rule[id].all.within_formats_gain_vs_live_ci?.[0] > 0);
  const worse = Object.keys(L.by_rule).filter((id) => id !== "live" && L.by_rule[id].all.within_formats_gain_vs_live_ci?.[1] < 0);
  const unsure = Object.keys(L.by_rule).filter((id) => id !== "live" && !sure.includes(id) && !better.includes(id) && !worse.includes(id));
  return `<div class="callout" style="margin-top:14px"><b>Ce qu'on en retient.</b>
    ${sure.length ? `Mieux que le hasard à coup sûr, format par format : ${sure.map(ruleName).join(", ")}.` : ""}
    ${better.length ? `Mieux que le radar en ligne à coup sûr : ${better.map(ruleName).join(", ")}.` : "Mieux que le radar en ligne à coup sûr : aucune."}
    ${worse.length ? `Nettement moins bien : ${worse.map(ruleName).join(", ")}.` : ""}
    ${unsure.length ? `Pas de différence nette : ${unsure.map(ruleName).join(", ")}.` : ""}
    Les mangas portent l'essentiel du test (${L.by_format.Manga?.adapted ?? 0} adaptations) ; webtoons
    (${L.by_format.Webtoon?.adapted ?? 0}) et manhua (${L.by_format.Manhua?.adapted ?? 0}) en ont trop peu sur AniList, qui ne
    liste que les animes : leurs adaptations en séries coréennes ou chinoises n'y figurent pas.</div>`;
}

/** The large bench's complement: films and series in live action count as adaptations too (fixed on
 *  2 Dec before fetching their data). Reference and complement side by side, for each rule. */
function liveActionSection(LL, L) {
  if (!LL || !L) return "";
  const la = LL.live_action || {};
  const cell = (a) => `<td class="num">${a.seen}/${a.adapted}</td>
    <td class="num">${a.vs_chance_within_formats ? `<b>×${fx(a.vs_chance_within_formats)}</b><div class="muted" style="font-size:12px">${fx2(a.vs_chance_within_formats_ci[0])} à ${fx2(a.vs_chance_within_formats_ci[1])}</div>` : "—"}</td>
    <td class="num">${a.monthly_lift_within_formats ? `<b>×${fx(a.monthly_lift_within_formats)}</b><div class="muted" style="font-size:12px">${fx2(a.monthly_lift_within_formats_ci[0])} à ${fx2(a.monthly_lift_within_formats_ci[1])}</div>` : "—"}</td>`;
  const rows = ["live", "big", "sustained", "no_filter"].filter((id) => LL.by_rule[id] && L.by_rule[id]).map((id) => `<tr class="${id === "live" ? "row-adopted" : ""}">
      <td><b>${esc((LARGE_RULES[id] || [id])[0])}</b></td>${cell(L.by_rule[id].all)}${cell(LL.by_rule[id].all)}</tr>`).join("");
  const w = (f) => LL.by_format[f] ? `${LL.by_format[f].adapted} sur ${LL.by_format[f].stories}` : "—";
  return `
  <section class="card fade-in">
    <div class="card-head"><h2>Et en comptant aussi les séries et films ?</h2>
      <span class="hint">Complément fixé le 2 décembre avant de récupérer ses données ; le résultat de référence reste celui du dessus.</span></div>
    <p class="muted" style="font-size:13px;margin:0 0 12px">AniList ne liste que les anime : un webtoon adapté en série coréenne y
      passe pour « jamais adapté ». Ici, une série ou un film en prises de vues réelles « tiré de » l'histoire sur Wikidata
      compte aussi ; sa date est le jour où sa fiche Wikidata est créée, ou 6 mois avant sa sortie si c'est plus tôt.
      Wikidata connaît ${la.stories_with_items ?? "?"} des ${L.by_format.all.stories + Object.values(L.excluded || {}).reduce((t, v) => t + v, 0)} histoires
      du banc ; il y trouve ${la.stories_adapted_in_live_action ?? "?"} adaptations en prises de vues réelles, dont
      ${la.of_which_without_anime ?? "?"} sans anime.</p>
    <div class="table-wrap" style="box-shadow:none;border:1px solid var(--line)"><table class="bench">
      <thead><tr><th rowspan="2">Règle</th><th colspan="3">Anime seulement (référence)</th><th colspan="3">Anime, séries et films</th></tr>
        <tr><th>Vues à temps</th><th>Face au hasard</th><th>Mois par mois</th><th>Vues à temps</th><th>Face au hasard</th><th>Mois par mois</th></tr></thead>
      <tbody>${rows}</tbody></table></div>
    <div class="fmt-split"><span><b>Adaptées, anime, séries et films</b> : mangas ${w("Manga")}, webtoons ${w("Webtoon")},
      manhua ${w("Manhua")}</span></div>
  </section>`;
}

/** The twins, tested like the rules: leave one story out, look at its 3 nearest bench stories. */
function twinsSection(t) {
  if (!t) return "";
  const fmt = (k) => t.by_format?.[k] ? `${t.by_format[k].right}/${t.by_format[k].stories}` : "—";
  return `
  <section class="card fade-in">
    <div class="card-head"><h2>Les jumeaux trient-ils mieux ?</h2>
      <span class="hint">Chaque histoire du banc, cachée à tour de rôle, comparée à ses 3 plus proches voisines.</span></div>
    <div class="kpis" style="margin-bottom:12px">
      <div class="kpi"><div class="v">${pct(t.accuracy)}</div><div class="l">Bonnes réponses</div><div class="s">sur ${t.stories} histoires repérées</div></div>
      <div class="kpi"><div class="v">${pct(t.majority_rate)}</div><div class="l">Sans réfléchir</div><div class="s">en répondant toujours la réponse la plus fréquente</div></div>
      <div class="kpi"><div class="v">${fmt("Book")}</div><div class="l">Livres</div><div class="s">bonnes réponses</div></div>
      <div class="kpi"><div class="v">${fmt("Webtoon")}</div><div class="l">Webtoons</div><div class="s">bonnes réponses</div></div>
    </div>
    <div class="callout"><b>Ce qu'on en retient.</b> Comparer une histoire aux adaptations passées (format, genres, âge,
      notoriété, courbe de fans) fait à peine mieux que le hasard : un peu sur les livres, moins bien sur les webtoons,
      dont les témoins sont presque tous de l'action-fantasy. Les jumeaux servent donc à <b>expliquer</b> une histoire
      (« elle ressemble à… et voici ce qui lui est arrivé »), pas à prédire un achat.</div>
  </section>`;
}

function firstTests(d) {
  const bt = d.backtest;
  const s = d.summary || {};
  return `
  <h2 class="section-title fade-in">Les premiers tests, présentés à l'On the Grill 1</h2>
  <section class="card fade-in">
    <div class="card-head"><h2>Quatre adaptations, la règle des recherches Google</h2>
      <span class="hint">Les recherches sur 3 mois au moins doublées par rapport aux 6 mois d'avant, deux mois de suite.</span></div>
    ${timeline(bt)}
    <div class="legend" style="justify-content:flex-start">
      <span><i style="background:var(--coral)"></i>Alerte du radar</span>
      <span><i style="background:#fff;border:2.5px solid var(--plum);width:12px;height:12px"></i>Première page Wikipedia</span>
      <span><i style="background:var(--text)"></i>Contrat d'adaptation annoncé</span>
    </div>
  </section>
  <section class="card fade-in">
    <div class="card-head"><h2>Le test des fausses alertes</h2>
      <span class="hint">16 histoires populaires sans adaptation connue, choisies avant de regarder leurs courbes.</span></div>
    <div class="callout" style="margin-bottom:16px">${s.controls_found_adapted ?? 4} « témoins » avaient en fait été achetés,
      dont la série Twisted, repérée environ trois ans avant le contrat Netflix : ils sont passés dans les adaptations du banc.</div>
    <div class="table-wrap" style="box-shadow:none;border:1px solid var(--line)"><table>
      <thead><tr><th>Histoire</th><th>Format</th><th>Popularité</th><th>Alerte</th><th>Verdict</th><th>Contrat trouvé</th></tr></thead>
      <tbody>${d.controls.map((r) => {
        const [lab, cls] = VERDICTS[r.verdict] || [r.verdict, ""];
        return `<tr><td><b>${esc(r.title)}</b></td><td>${r.format === "Book" ? "Livre" : "Webtoon"}</td>
          <td class="muted nowrap">${esc(popularity(r.popularity))}</td>
          <td class="nowrap">${r.radar_alert ? esc(fmtDate(r.radar_alert, { month: "short", year: "numeric" })) : "—"}</td>
          <td class="verdict ${cls}">${esc(lab)}</td>
          <td>${r.deal ? `${esc(r.deal)} ${r.source_url ? `<a href="${esc(r.source_url)}" target="_blank" rel="noopener">${icon("external", 14)}</a>` : ""}` : ""}</td></tr>`;
      }).join("")}</tbody></table></div>
  </section>`;
}

export function render(el, store) {
  const d = store.state.data;
  const b = d.bench;
  const g = b?.summary.by_rule.otg1;
  const leads = b ? b.results.filter((r) => r.rule === "otg1" && r.role === "adapted" && r.lead_months !== null)
    .map((r) => r.lead_months) : [];
  el.innerHTML = `
  <div class="page-head fade-in"><div>
    <div class="eyebrow">Est-ce que ça marche ?</div>
    <h1>Les tests</h1>
    <p class="lead">Des règles fixées à l'avance, rejouées sur de vraies adaptations, puis sur des histoires
    populaires jamais adaptées pour compter les fausses alertes.</p>
  </div></div>

  ${b ? `
  <div class="kpis fade-in">
    <div class="kpi hot"><div class="v">${g.seen}/${g.adapted}</div><div class="l">Adaptations repérées</div><div class="s">avant l'annonce du contrat</div></div>
    <div class="kpi"><div class="v">${fmtMonths(g.median_lead_months)} mois</div><div class="l">D'avance (médiane)</div><div class="s">de ${fmtMonths(Math.min(...leads))} à ${fmtMonths(Math.max(...leads))} mois</div></div>
    <div class="kpi"><div class="v" style="color:var(--coral)">${g.false_alarms}/${g.controls}</div><div class="l">Témoins qui sonnent aussi</div><div class="s">populaires, jamais adaptés</div></div>
    <div class="kpi"><div class="v">${pct(g.precision)}</div><div class="l">Précision</div><div class="s">hasard : ${pct(b.summary.base_rate)}</div></div>
  </div>

  <div class="callout lesson fade-in"><b>Ce que le banc nous apprend.</b> Le buzz trouve le vivier tôt : ${g.seen} adaptations
    sur ${g.adapted} y étaient, environ ${Math.round(g.median_lead_months / 12)} ans avant le contrat. Mais il ne dit pas laquelle
    sera achetée : il sonne aussi pour presque toutes les histoires populaires jamais adaptées, et aucune règle testée ne fait
    mieux que le hasard. La double confirmation par Wikipedia fait même rater la plupart des adaptations : la page arrive
    souvent après le contrat. Le radar sert donc à <b>repérer tôt les candidates</b> ; le choix se fait ensuite sur des
    critères que le buzz ne mesure pas : droits encore libres, genre et format adaptés au catalogue de Mediawan, lecture.
    Et pour Mediawan, une histoire populaire jamais adaptée n'est pas une erreur : c'est peut-être une opportunité.</div>
  ${largeHeadline(d.benchLarge)}

  ${largeBenchSection(d.benchLarge)}
  ${liveActionSection(d.benchLargeLive, d.benchLarge)}
  ${benchSection(b)}
  ${twinsSection(d.twinsTest)}` : ""}

  ${firstTests(d)}`;
}
