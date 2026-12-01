// View: 2 or 3 stories side by side. Stories are added with "Comparer" on their page; the tray at
// the bottom of the screen shows the selection.
import { STAGES, RIGHTS, WINDOW } from "../config.js";
import { esc, icon, pill, cover, fmtLabel, nf, rightsBadge } from "../ui.js";
import { signalShort, mainstreamShort } from "./common.js";
import { contact, formatAdvice } from "../insights.js";

export const title = "Comparer";

export function render(el, store, ctx) {
  const { state } = store;
  const rows = state.compare.map((id) => store.find(id)).filter(Boolean);
  const s = state.settings;
  const sum = Math.max(1, s.wAccel + s.wUnaware + s.wSpread);

  if (!rows.length) {
    el.innerHTML = `
    <div class="page-head fade-in"><div><div class="eyebrow">Côte à côte</div><h1>Comparer</h1>
      <p class="lead">Ouvrez la fiche d'une histoire et cliquez sur <b>Comparer</b>. Jusqu'à trois histoires.</p></div></div>
    <div class="card empty-board fade-in">${icon("columns", 28)}<h2>Rien à comparer pour l'instant</h2>
      <a class="btn btn-dark" href="#/liste">${icon("list", 16)} Aller à la liste</a></div>`;
    return;
  }

  const bar = (v, color) => `<span class="cmp-bar"><i style="width:${Math.round(v * 100)}%;background:${color}"></i></span>`;
  const best = (vals) => { const m = Math.max(...vals); return vals.map((v) => vals.length > 1 && v === m && v > 0); };
  const scoreBest = best(rows.map((r) => r.score));
  const line = (label, cells, cls = "") => `<div class="cmp-row ${cls}"><div class="cmp-label">${label}</div>${cells.map((c) => `<div class="cmp-cell">${c}</div>`).join("")}</div>`;

  const rights = (r) => {
    const x = r.x || {};
    const out = [];
    if (r.adapted) out.push(`<span class="chk-mini warn">Adaptation : ${esc(r.adaptation || "listée")}</span>`);
    if (x.press?.length) out.push(`<span class="chk-mini warn">${x.press.length} article${x.press.length > 1 ? "s" : ""} de presse avec des mots de contrat</span>`);
    if (x.muLicensedEn) out.push(`<span class="chk-mini">Licence anglaise : ${esc(x.muEnPublishers || "oui")}</span>`);
    if (!r.adapted && !x.press?.length) out.push(`<span class="chk-mini ok">Aucune trace de contrat</span>`);
    return out.join("");
  };
  const potential = (r) => {
    const x = r.x || {};
    const out = [];
    if (x.wdSeriesParts > 1) out.push(`${x.wdSeriesParts} tomes${x.wdSeries ? ` (${esc(x.wdSeries)})` : ""}`);
    if (x.muChapters) out.push(`${nf.format(x.muChapters)} chapitres${x.muCompleted ? ", terminée" : ""}`);
    if (x.olLanguages) out.push(`${x.olLanguages} langue${x.olLanguages > 1 ? "s" : ""}`);
    if (x.muForeignPublishers) out.push(`${x.muForeignPublishers} éditeur${x.muForeignPublishers > 1 ? "s" : ""} étranger${x.muForeignPublishers > 1 ? "s" : ""}`);
    return out.join("<br>") || `<span class="muted">—</span>`;
  };
  const follow = (r) => {
    const f = state.suivi[r.id];
    if (!f) return `<span class="muted">Pas suivie</span>`;
    return `<b>${esc(STAGES.find((x) => x.id === f.stage)?.label || "")}</b><br>${rightsBadge(f.rights, RIGHTS)}
      ${f.note ? `<div class="cmp-note">${esc(f.note)}</div>` : ""}`;
  };

  el.innerHTML = `
  <div class="page-head fade-in"><div><div class="eyebrow">Côte à côte</div><h1>Comparer</h1>
    <p class="lead">Les mêmes questions, histoire par histoire. Le meilleur score est en rouge.</p></div>
    <div class="head-actions"><button class="btn" id="cmp-clear">${icon("close", 16)} Vider la comparaison</button></div></div>
  <div class="card cmp fade-in" style="--n:${rows.length}">
    <div class="cmp-row cmp-head"><div class="cmp-label"></div>${rows.map((r) => `<div class="cmp-cell">
      <div class="cmp-top">${cover(r, "cover-sm")}<div style="min-width:0">
        <button class="cmp-title" data-open="${esc(r.id)}">${esc(r.title)}</button>
        <div class="muted" style="font-size:12.5px">${esc(r.author || "")} · ${fmtLabel(r.format)}${r.year ? ` · ${r.year}` : ""}</div></div>
        <button class="cmp-remove" data-remove="${esc(r.id)}" title="Retirer">${icon("close", 14)}</button></div>
      <div class="cmp-pills">${pill(r.status, true)}${WINDOW[r.window] ? `<span class="pill pill-sm" style="--pill:${WINDOW[r.window].color};--pill-text:${WINDOW[r.window].text}">${esc(WINDOW[r.window].label)}</span>` : ""}</div>
    </div>`).join("")}</div>
    ${line("Score", rows.map((r, i) => `<span class="cmp-score ${scoreBest[i] ? "best" : ""}">${r.score}</span>${r.extras.length ? `<span class="muted"> dont ${r.score - r.baseScore >= 0 ? "+" : ""}${r.score - r.baseScore} d'extensions</span>` : ""}`))}
    ${line("Accélération", rows.map((r) => `${bar(r.accel, "#FF5A4E")}<span class="muted">${Math.round(r.accel * 100)}e centile · +${Math.round(100 * r.accel * s.wAccel / sum)}</span>`))}
    ${line("Méconnaissance", rows.map((r) => `${bar(r.unaware, "#5B3F8C")}<span class="muted">+${Math.round(100 * r.unaware * s.wUnaware / sum)}</span>`))}
    ${line("Diffusion", rows.map((r) => `${bar(r.spreading, "#8E74C2")}<span class="muted">+${Math.round(100 * r.spreading * s.wSpread / sum)}</span>`))}
    ${line("Communauté", rows.map((r) => esc(signalShort(r))))}
    ${line("Grand public", rows.map((r) => esc(mainstreamShort(r))))}
    ${line("Droits et contrats", rows.map(rights))}
    ${line("À contacter", rows.map((r) => { const c = contact(r); return c.original ? esc(c.original) + (c.foreign ? `<br><span class="muted">en anglais : ${esc(c.foreign)}</span>` : "") : `<span class="muted">à identifier</span>`; }))}
    ${line("Format conseillé", rows.map((r) => { const a = formatAdvice(r); return `<b>${esc(a.label)}</b><br><span class="muted" style="font-size:12.5px">${esc(a.why)}</span>`; }))}
    ${line("Jumeau", rows.map((r) => r.twins?.[0] ? `<b>${esc(r.twins[0].title)}</b> <span class="muted">${Math.round(r.twins[0].sim * 100)} %</span><br><span style="font-size:12.5px">${esc(r.twins[0].event)}</span>` : `<span class="muted">—</span>`))}
    ${line("Potentiel", rows.map(potential))}
    ${line("Genres", rows.map((r) => `<div class="cmp-tags">${r.genres.slice(0, 4).map((g) => `<span class="tag">${esc(g)}</span>`).join("") || "—"}</div>`))}
    ${line("Suivi de l'équipe", rows.map(follow))}
    ${line("Pourquoi", rows.map((r) => `<span style="font-size:13px">${esc(r.reasons[0])}</span>`))}
  </div>`;

  el.querySelectorAll("[data-open]").forEach((b) => { b.onclick = () => ctx.openStory(b.dataset.open); });
  el.querySelectorAll("[data-remove]").forEach((b) => { b.onclick = () => store.toggleCompare(b.dataset.remove); });
  el.querySelector("#cmp-clear").onclick = () => { [...state.compare].forEach((id) => store.toggleCompare(id)); };
}

/** The tray at the bottom of the screen: the stories selected for comparison. */
export function tray(store) {
  const box = document.getElementById("compare-tray");
  const rows = store.state.compare.map((id) => store.find(id)).filter(Boolean);
  const onPage = location.hash.startsWith("#/comparer");
  box.hidden = !rows.length || onPage;
  if (box.hidden) return;
  box.innerHTML = `<span class="tray-cap">${icon("columns", 16)} Comparaison</span>
    ${rows.map((r) => `<span class="tray-item">${cover(r, "cover-xs")}<span>${esc(r.title)}</span>
      <button data-remove="${esc(r.id)}" title="Retirer">${icon("close", 12)}</button></span>`).join("")}
    <a class="btn btn-dark" href="#/comparer">Comparer ${rows.length > 1 ? `les ${rows.length}` : ""}</a>`;
  box.querySelectorAll("[data-remove]").forEach((b) => { b.onclick = () => store.toggleCompare(b.dataset.remove); });
}
