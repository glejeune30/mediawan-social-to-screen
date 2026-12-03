// The story page, opened as a panel on the right.
import { STATUS, STAGES, RIGHTS, WINDOW, SCREEN, HOME_VIEWS, LANG_FR } from "../config.js";
import { lineChart, barChart, scoreRing } from "../charts.js";
import { esc, icon, pill, cover, fmtLabel, fmtDate, nf, toast } from "../ui.js";
import { contact, formatAdvice, genreScreen, LEVELS, confirmed, priorityPill } from "../insights.js";
import { twinChart } from "../charts.js";

const panel = () => document.querySelector("#drawer .drawer-panel");
let current = null;   // id of the story shown

export function openStory(store, id) {
  const r = store.find(id);
  if (!r) return;
  current = id;
  const s = store.state.settings;
  const ser = store.state.data.series[id] || {};
  const st = STATUS[r.status];
  const f = store.state.suivi[id];
  const x = r.x || {};
  const sum = Math.max(1, s.wAccel + s.wUnaware + s.wSpread);
  const parts = [
    ["Accélération", r.accel, s.wAccel / sum, "#FF5A4E", `${Math.round(r.accel * 100)}e centile de son format`],
    ["Méconnaissance", r.unaware, s.wUnaware / sum, "#5B3F8C", r.s.wikiViews == null ? "pas de page Wikipedia" : "selon les vues Wikipedia"],
    ["Diffusion", r.spreading, s.wSpread / sum, "#8E74C2", r.spreading ? "page récente ou vues en hausse" : "pas de hausse visible"],
  ];
  let community = "";
  if (HOME_VIEWS.has(r.format) && ser.fans?.length) {
    const lang = LANG_FR[r.screen?.lang] || "sa langue";
    community = `<div><h3>Audience chez elle : vues de sa page Wikipedia en ${esc(lang)}, cumulées</h3>${lineChart(ser.fans, { label: `Vues cumulées (Wikipedia en ${lang})` })}</div>`;
  } else if (r.format !== "Book" && ser.fans?.length) {
    community = `<div><h3>Fans sur AniList</h3>${lineChart(ser.fans, { label: "Fans sur AniList" })}</div>`;
  } else if (ser.reader_activity?.length) {
    community = `<div><h3>Activité des lecteurs sur Open Library</h3>${barChart(
      ser.reader_activity.map(([l, v]) => [l, v, l.startsWith("Average") ? "Jour moyen (semaine d'avant)" : "Dernières 24 h"]),
      { color: "#B7AFCB", highlightLast: true, label: "Activité des lecteurs" })}</div>`;
  }
  let wiki = SCREEN.has(r.format)
    ? `<div class="callout"><b>Pas encore de page Wikipedia en anglais.</b> Hors de chez elle, le grand public ne la
      connaît pas encore : le moment où ses droits de remake coûtent le moins.</div>`
    : `<div class="callout"><b>Pas encore de page Wikipedia en anglais.</b> Le grand public ne la connaît pas :
    Heartstopper non plus n'en avait pas quand Netflix a commandé la série.</div>`;
  if (ser.wikipedia_views?.length) {
    const pts = ser.wikipedia_views.map(([d, v]) => [d, v, new Date(d).toLocaleDateString("fr-FR", { month: "short", year: "2-digit" })]);
    wiki = `<div><h3>Vues Wikipedia par mois</h3>${barChart(pts, { every: 4, label: "Vues Wikipedia" })}</div>`;
  }

  panel().innerHTML = `
    <div class="d-hero">
      ${r.cover ? `<img class="cover-big" src="${esc(r.cover)}" alt="" referrerpolicy="no-referrer">` : cover(r, "cover-big cover-ph")}
      <div style="min-width:0">
        ${pill(r.status)}${priorityPill(r)}${confirmed(r) ? `<span class="pill pill-sm confirmed">${icon("check", 12)} confirmée</span>` : ""}
        <h2>${esc(r.title)}</h2>
        <div class="d-meta">${SCREEN.has(r.format) && r.screen?.native && r.screen.native !== r.title ? `${esc(r.screen.native)} · ` : ""}${esc(r.author || (SCREEN.has(r.format) ? "Réalisation inconnue" : "Auteur inconnu"))} · ${fmtLabel(r.format)}${r.country ? ` · ${esc(r.country)}` : ""}${r.year ? ` · ${SCREEN.has(r.format) ? "sortie" : "première publication"} ${r.year}` : ""}</div>
        <div class="d-tags">${r.genres.map((g) => `<span class="tag">${esc(g)}</span>`).join("")}</div>
        <div class="d-actions">
          <button class="btn d-follow ${f ? "on" : ""}" id="d-follow">${icon(f ? "check" : "bookmark", 16)}
            ${f ? `Suivie · ${esc(STAGES.find((x) => x.id === f.stage)?.label || "")}` : "Suivre"}</button>
          <button class="btn d-follow ${store.state.compare.includes(id) ? "on-soft" : ""}" id="d-compare">${icon("columns", 16)}
            ${store.state.compare.includes(id) ? "Dans la comparaison" : "Comparer"}</button>
          <a class="btn d-follow" href="#/dossier/${encodeURIComponent(id)}">${icon("download", 16)} Dossier</a>
        </div>
      </div>
      <button class="d-close" aria-label="Fermer">${icon("close", 18)}</button>
    </div>
    <div class="d-body">
      <div class="d-score">${scoreRing(r.score, st.color)}
        <div><div class="muted" style="font-size:13px">Score d'émergence${r.extras.length
          ? ` · dont ${r.score - r.baseScore >= 0 ? "+" : ""}${r.score - r.baseScore} par les extensions` : ""}</div>
        <div class="todo"><b>Que faire :</b> ${esc(st.help)}</div></div></div>
      ${WINDOW[r.window] ? `<div class="d-window" style="--w:${WINDOW[r.window].color}">
        <span class="pill pill-sm" style="--pill:${WINDOW[r.window].color};--pill-text:${WINDOW[r.window].text}">${esc(WINDOW[r.window].label)}</span>
        <span><b>Fenêtre d'achat.</b> ${esc(WINDOW[r.window].help)}</span></div>` : ""}
      ${f ? followBlock(f) : ""}
      ${synopsisBlock(store.state.synopses?.[id])}
      <div><h3>Pourquoi ce statut</h3><ul class="reasons">${r.reasons.map((t) => `<li>${esc(t)}</li>`).join("")}</ul></div>
      <div class="parts"><h3>D'où vient le score</h3>
        ${parts.map(([lab, val, w, col, note]) => `<div class="part"><span>${lab}<div class="muted" style="font-size:11.5px">${esc(note)}</div></span>
          <span class="bar"><i style="width:${Math.round(val * 100)}%;background:${col}"></i></span>
          <span class="pts">+${Math.round(100 * w * val)}</span></div>`).join("")}
        ${r.extras.map((e) => `<div class="part part-ext"><span>${esc(e.label)}<div class="muted" style="font-size:11.5px">${esc(e.reason)}</div></span>
          <span class="ext-badge">${icon("blocks", 14)} extension</span>
          <span class="pts">${e.points > 0 ? "+" : ""}${e.points}</span></div>`).join("")}
      </div>
      ${twinsBlock(r)}
      ${contactBlock(r)}
      ${rightsBlock(r, x)}
      ${potentialBlock(r, x, store.state.data)}
      ${community}
      ${wiki}
      ${historyBlock(r)}
      <div class="d-links">
        <a class="btn" href="${esc(r.src)}" target="_blank" rel="noopener">${icon("external", 16)} ${sourceLabel(r)}</a>
        ${r.wikiUrl ? `<a class="btn" href="${esc(r.wikiUrl)}" target="_blank" rel="noopener">${icon("external", 16)} Wikipedia${HOME_VIEWS.has(r.format) ? " en anglais" : ""}</a>` : ""}
        ${x.muUrl ? `<a class="btn" href="${esc(x.muUrl)}" target="_blank" rel="noopener">${icon("external", 16)} MangaUpdates</a>` : ""}
        <a class="btn" href="https://www.google.com/search?q=${encodeURIComponent(`"${r.title}" ${SCREEN.has(r.format) ? "remake rights" : "adaptation rights"}`)}" target="_blank" rel="noopener">${icon("search", 16)} Chercher les droits</a>
      </div>
    </div>`;
  const drawer = document.getElementById("drawer");
  drawer.classList.add("open");
  drawer.setAttribute("aria-hidden", "false");
  const p = panel();
  p.querySelector(".d-close").onclick = closeStory;
  p.scrollTop = 0;

  // follow-up controls
  p.querySelector("#d-follow").onclick = () => {
    if (!store.state.suivi[id]) store.setSuivi(id, {});
    const top = p.scrollTop; openStory(store, id); panel().scrollTop = top;
    setTimeout(() => panel().querySelector(".follow")?.scrollIntoView({ behavior: "smooth", block: "nearest" }), 50);
  };
  const refresh = () => { const top = p.scrollTop; openStory(store, id); panel().scrollTop = top; };
  p.querySelector("#d-compare").onclick = () => {
    if (!store.toggleCompare(id)) { toast("La comparaison est pleine : 3 histoires au plus"); return; }
    refresh();
  };
  p.querySelectorAll("[data-stage]").forEach((b) => { b.onclick = () => { store.setSuivi(id, { stage: b.dataset.stage, followedStatus: r.status }); refresh(); }; });
  p.querySelector("#d-rights")?.addEventListener("change", (e) => { store.setSuivi(id, { rights: e.target.value, followedStatus: r.status }); refresh(); });
  // text fields: saved half a second after the last key
  let timer = null;
  const later = (patch) => { clearTimeout(timer); timer = setTimeout(() => store.setSuivi(id, patch), 500); };
  p.querySelector("#d-note")?.addEventListener("input", (e) => later({ note: e.target.value }));
  p.querySelector("#d-reason")?.addEventListener("input", (e) => later({ reason: e.target.value }));
  p.querySelector("#d-unfollow")?.addEventListener("click", () => { store.setSuivi(id, null); refresh(); });
}

function followBlock(f) {
  return `<div class="follow">
    <h3>${icon("kanban", 16)} Suivi de l'équipe</h3>
    <div class="seg stage-seg">${STAGES.map((s) => `<button data-stage="${s.id}" class="${f.stage === s.id ? "on" : ""}">${esc(s.label)}</button>`).join("")}</div>
    <div class="follow-row"><label class="field-label" for="d-rights">Droits</label>
      <select id="d-rights">${RIGHTS.map((x) => `<option value="${x.id}" ${f.rights === x.id ? "selected" : ""}>${esc(x.label)}</option>`).join("")}</select></div>
    <textarea id="d-note" rows="3" placeholder="Avis de lecture, ayant droit, prochaine étape…">${esc(f.note || "")}</textarea>
    ${f.stage === "dropped" ? `<input id="d-reason" type="text" placeholder="Raison de l'abandon (droits pris, genre, qualité…)" value="${esc(f.reason || "")}">` : ""}
    <div class="follow-foot"><span class="muted">${f.updated ? `Mis à jour le ${esc(fmtDate(f.updated, { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }))}` : ""}</span>
      <button class="linkbtn" id="d-unfollow">Ne plus suivre</button></div>
  </div>`;
}

/** What our sources say about the rights: adaptations listed, trade press, licences. */
export function rightsBlock(r, x) {
  const items = [];
  const screen = SCREEN.has(r.format);
  if (r.adapted) items.push(["warn", `${screen ? "Remake ou adaptation déjà listé" : "Adaptation déjà listée"} : ${r.adaptation || "voir les sources"}`]);
  // an anime: its other anime are not a remake, only its live-action adaptations count
  const listed = r.format === "Anime" ? x.wdLiveAdaptations : x.wdAdaptations;
  if (listed && !r.adapted) items.push(["warn", `Wikidata : ${listed}`]);
  if (r.format === "Anime" && x.wdAdaptations && !x.wdLiveAdaptations) {
    items.push(["info", `Déjà en animation (Wikidata : ${x.wdAdaptations}) : rien en prises de vues réelles.`]);
  }
  if (x.press?.length) {
    items.push(["warn", `Citée dans la presse professionnelle avec des mots de contrat (option, droits, série…) :`]);
    for (const p of x.press) items.push(["press", `<a href="${esc(p.link)}" target="_blank" rel="noopener">${esc(p.title)}</a>
      <span class="muted"> · ${esc(p.outlet)}${p.date ? `, ${esc(fmtDate(p.date, { day: "numeric", month: "short", year: "numeric" }))}` : ""}</span>`, true]);
  }
  if (r.format !== "Book" && x.muLicensedEn !== null && x.muLicensedEn !== undefined) {
    items.push(["info", x.muLicensedEn
      ? `Licence d'édition en anglais : ${esc(x.muEnPublishers || "oui")}. L'éditeur d'origine vend déjà ses droits à l'étranger : un interlocuteur à contacter.`
      : "Pas encore d'édition anglaise sous licence (MangaUpdates).", true]);
  }
  if (!items.some(([k]) => k === "warn")) {
    items.unshift(["ok", screen
      ? "Aucun remake ni contrat dans nos sources (Wikidata, Wikipedia, presse professionnelle archivée). À confirmer auprès du producteur ou du studio."
      : "Aucune trace de contrat dans nos sources (AniList, Wikipedia, Wikidata, presse professionnelle archivée). À confirmer auprès de l'éditeur."]);
  }
  return `<div class="rights"><h3>${icon("shield", 16)} Droits et contrats</h3>
    <ul class="checks">${items.map(([k, t, html]) => `<li class="chk-${k}">${html ? t : esc(t)}</li>`).join("")}</ul></div>`;
}

/** Series potential and international reach. */
/** The past adaptations this story resembles most (scripts/build_twins.py). */
export function twinsBlock(r) {
  if (!r.twins?.length) return "";
  return `<div><h3>${icon("columns", 16)} Ses jumeaux</h3>
    <p class="muted" style="font-size:12.5px;margin:0 0 8px">Les adaptations passées qui lui ressemblaient le plus au moment
    où le radar les aurait repérées. Un repère pour expliquer l'histoire, pas une prédiction (voir la page Tests).</p>
    <div class="twins">${r.twins.map((t) => `<div class="twin">
      <div class="twin-head"><b>${esc(t.title)}</b><span class="twin-sim">${Math.round(t.sim * 100)} %</span></div>
      <div class="twin-why">${t.why.map((w) => `<span class="tag">${esc(w)}</span>`).join("")}</div>
      <div class="twin-deal">Alerte en ${esc(fmtDate(t.alert, { month: "short", year: "numeric" }))} →
        <a href="${esc(t.source_url)}" target="_blank" rel="noopener">${esc(t.event)}</a>,
        <b>${esc(fmtDate(t.deal, { month: "short", year: "numeric" }))}</b>${t.lead > 0 ? ` (${Math.round(t.lead)} mois plus tard)` : ""}</div>
      ${t.traj ? twinChart(t.traj, r.title, t.title) : ""}
    </div>`).join("")}</div></div>`;
}

/** Who holds the rights and who to call. */
export function contactBlock(r) {
  const c = contact(r);
  const adv = formatAdvice(r);
  if (c.screen) {     // anime, series, film: who made it, what it comes from
    const based = r.format === "Anime" ? null : c.basedOn;
    return `<div class="contact"><h3>${icon("users", 16)} Contact et format</h3>
    <dl class="kv">
      <dt>${esc(c.roleLabel)}</dt><dd>${c.original ? `${esc(c.original)} <span class="muted">(${esc(c.source)})</span>` : `<span class="muted">non trouvé dans nos sources</span>`}</dd>
      ${c.network ? `<dt>Diffuseur</dt><dd>${esc(c.network)}</dd>` : ""}
      ${based ? `<dt>D'après</dt><dd>${esc(based)} <span class="muted">(les droits de l'œuvre d'origine comptent aussi)</span></dd>` : ""}
      <dt>${r.format === "Anime" ? "Auteur" : "Réalisation"}</dt><dd>${esc(c.author || "inconnu")}</dd>
      <dt>Format conseillé</dt><dd><b>${esc(adv.label)}</b> <span class="muted">· ${esc(adv.why)}</span></dd>
    </dl>
    <div class="d-links" style="margin-top:8px">${c.links.map((l) => `<a class="btn" href="${esc(l.url)}" target="_blank" rel="noopener">${icon("search", 14)} Droits de remake chez ${esc(l.who)}</a>`).join("")}</div>
  </div>`;
  }
  return `<div class="contact"><h3>${icon("users", 16)} Contact et format</h3>
    <dl class="kv">
      <dt>Éditeur d'origine</dt><dd>${c.original ? `${esc(c.original)} <span class="muted">(${esc(c.source)})</span>` : `<span class="muted">non trouvé dans nos sources</span>`}</dd>
      ${c.foreign ? `<dt>Éditeurs en anglais</dt><dd>${esc(c.foreign)}</dd>` : ""}
      <dt>Auteur</dt><dd>${esc(c.author || "inconnu")}</dd>
      <dt>Format conseillé</dt><dd><b>${esc(adv.label)}</b> <span class="muted">· ${esc(adv.why)}</span></dd>
    </dl>
    <div class="d-links" style="margin-top:8px">${c.links.map((l) => `<a class="btn" href="${esc(l.url)}" target="_blank" rel="noopener">${icon("search", 14)} Droits chez ${esc(l.who)}</a>`).join("")}</div>
  </div>`;
}

/** Label of the link to the story's source page. */
export function sourceLabel(r) {
  if (HOME_VIEWS.has(r.format)) return `Wikipedia en ${LANG_FR[r.screen?.lang] || "langue d'origine"}`;
  return r.format !== "Book" ? "Page AniList" : "Page Open Library";
}

export function synopsisBlock(text) {
  return text ? `<div><h3>L'histoire</h3><p class="synopsis">${esc(text)}</p></div>` : "";
}

export function potentialBlock(r, x, data) {
  const rows = [];
  for (const g of genreScreen(r, data)) {
    const lv = LEVELS[g.level];
    rows.push([icon("chart", 15), `${esc(g.genre)} : <b>${esc(lv.label)}</b> (${g.recent} films et séries adaptés en
      ${data.genresScreen.recent_years.join("–")}${g.trend ? `, ${g.trend >= 1 ? "+" : ""}${Math.round((g.trend - 1) * 100)} % sur 3 ans` : ""})`]);
  }
  if (x.wdSeries || x.wdSeriesParts > 1) {
    rows.push([icon("layers", 15), `${x.wdSeries ? `Tome d'une série : <b>${esc(x.wdSeries)}</b>` : "Fait partie d'une série"}${
      x.wdSeriesParts ? ` (${x.wdSeriesParts} tome${x.wdSeriesParts > 1 ? "s" : ""} sur Wikidata)` : ""}`]);
  }
  if (x.muChapters) rows.push([icon("layers", 15), `${nf.format(x.muChapters)} chapitres${x.muCompleted ? ", série terminée" : ", en cours"}`]);
  if (x.olLanguages) rows.push([icon("globe", 15), `Éditions en <b>${x.olLanguages}</b> langue${x.olLanguages > 1 ? "s" : ""} (${nf.format(x.olEditions || 0)} éditions sur Open Library)`]);
  if (x.muForeignPublishers) rows.push([icon("globe", 15), `<b>${x.muForeignPublishers}</b> éditeur${x.muForeignPublishers > 1 ? "s" : ""} hors de son pays d'origine`]);
  if (!rows.length) return "";
  return `<div><h3>${icon("target", 16)} Potentiel</h3><ul class="checks">${rows.map(([i, t]) => `<li class="chk-pot">${i}<span>${t}</span></li>`).join("")}</ul></div>`;
}

function historyBlock(r) {
  const h = r.history || [];
  if (!h.length) return "";
  if (h.length === 1) {
    return `<div class="muted" style="font-size:13px">${icon("history", 14)} Historique : un seul relevé
      (${esc(fmtDate(h[0][0], { day: "numeric", month: "long" }))}). Il s'enrichit à chaque collecte.</div>`;
  }
  return `<div><h3>${icon("history", 16)} Historique</h3><div class="hist">${h.map(([d, status, score]) =>
    `<div class="hist-pt"><span class="muted">${esc(fmtDate(d, { day: "numeric", month: "short" }))}</span>${pill(status, true)}<b>${score}</b></div>`).join("")}</div></div>`;
}

export function closeStory() {
  current = null;
  const drawer = document.getElementById("drawer");
  drawer.classList.remove("open");
  drawer.setAttribute("aria-hidden", "true");
}

export const openedStory = () => current;
