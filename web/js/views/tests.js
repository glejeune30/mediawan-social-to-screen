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

  ${benchSection(b)}
  ${twinsSection(d.twinsTest)}` : ""}

  ${firstTests(d)}`;
}
