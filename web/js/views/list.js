// View: the full watchlist, with filters, as cards or as a table, exportable as a spreadsheet.
import { STATUSES, STATUS, STAGES, RIGHTS, WINDOWS, WINDOW, FORMATS, FORMAT_KIND } from "../config.js";
import { filtered } from "../store.js";
import { esc, icon, pill, cover, coverArt, fmtLabel, scoreBar, rightsBadge, windowBadge } from "../ui.js";
import { confirmed, priorityPill } from "../insights.js";
import { signalShort, mainstreamShort } from "./common.js";

export const title = "Liste";

export function render(el, store, ctx) {
  const { state } = store;
  const f = state.filters;
  const genreCount = {};
  state.scored.forEach((r) => r.genres.forEach((g) => { genreCount[g] = (genreCount[g] || 0) + 1; }));
  const genres = Object.entries(genreCount).sort((a, b) => b[1] - a[1]).slice(0, 14).map(([g]) => g);
  const statuses = STATUSES.filter((s) => s.id !== "Already adapted" || !state.settings.hideAdapted);
  const thisYear = new Date().getFullYear();
  const years = [0, thisYear - 1, thisYear - 2, thisYear - 4, thisYear - 6];
  const present = new Set(state.data.stories.map((r) => r.format));   // one button per format collected

  el.innerHTML = `
  <div class="page-head fade-in"><div>
    <div class="eyebrow">Toutes les histoires suivies</div>
    <h1>La liste</h1>
    <p class="lead">Filtrez, triez, et cliquez sur une histoire pour voir pourquoi elle a ce statut.</p>
  </div>
  <div class="head-actions"><button class="btn" id="f-csv">${icon("download", 16)} Exporter en tableur</button></div></div>
  <div class="toolbar">
    <div class="seg" id="f-format">
      ${[["all", "Tout"], ...Object.keys(FORMATS).filter((fm) => present.has(fm))
        .map((fm) => [fm, FORMAT_KIND[fm].charAt(0).toUpperCase() + FORMAT_KIND[fm].slice(1)])].map(([v, l]) =>
        `<button data-v="${v}" class="${f.format === v ? "on" : ""}">${l}</button>`).join("")}
    </div>
    <div id="f-status" style="display:flex;gap:8px;flex-wrap:wrap">
      ${statuses.map((s) => `<span class="chip ${f.statuses.has(s.id) ? "on" : ""}" data-v="${esc(s.id)}">
        <i style="background:${s.color}"></i>${s.label}</span>`).join("")}
    </div>
    <div class="grow"></div>
    <select id="f-year" aria-label="Année de parution">
      ${years.map((y) => `<option value="${y}" ${f.yearMin === y ? "selected" : ""}>${y ? `Parues depuis ${y}` : "Toutes les années"}</option>`).join("")}
    </select>
    <span class="chip ${f.windowOpen ? "on" : ""}" id="f-window" title="${esc(WINDOW.open.help)}"><i style="background:${WINDOW.open.color}"></i>Fenêtre ouverte</span>
    <span class="chip ${f.confirmedOnly ? "on" : ""}" id="f-confirmed" title="Agir maintenant à deux collectes de suite">${icon("check", 14)} Confirmées</span>
    <span class="chip ${f.followedOnly ? "on" : ""}" id="f-followed">${icon("bookmark", 14)} Suivies</span>
    <select id="f-sort" aria-label="Trier">
      ${[["status", "Trier : statut puis score"], ["score", "Trier : score"], ["accel", "Trier : accélération"], ["title", "Trier : titre"]]
        .map(([v, l]) => `<option value="${v}" ${f.sort === v ? "selected" : ""}>${l}</option>`).join("")}
    </select>
    <div class="seg" id="f-layout">
      <button data-v="cards" class="${f.layout === "cards" ? "on" : ""}" title="Cartes">${icon("grid", 16)}</button>
      <button data-v="table" class="${f.layout === "table" ? "on" : ""}" title="Tableau">${icon("rows", 16)}</button>
    </div>
  </div>
  <div class="genres" id="f-genres">
    ${genres.map((g) => `<span class="chip ${f.genres.has(g) ? "on" : ""}" data-v="${esc(g)}">${esc(g)}</span>`).join("")}
  </div>
  <div id="results"></div>`;

  const results = el.querySelector("#results");
  const draw = () => {
    const rows = filtered(state);
    results.innerHTML = `<div class="count">${rows.length} histoire${rows.length > 1 ? "s" : ""}</div>` + (rows.length
      ? (state.filters.layout === "table" ? table(rows, state.suivi) : cards(rows, state.suivi))
      : `<div class="empty">Aucune histoire ne correspond à ces filtres.</div>`);
    results.querySelectorAll("[data-open]").forEach((n) => { n.onclick = () => ctx.openStory(n.dataset.open); });
  };
  draw();

  el.querySelectorAll("#f-format button").forEach((b) => { b.onclick = () => { store.setFilters({ format: b.dataset.v }); }; });
  el.querySelectorAll("#f-layout button").forEach((b) => { b.onclick = () => { store.setFilters({ layout: b.dataset.v }); }; });
  el.querySelector("#f-sort").onchange = (e) => store.setFilters({ sort: e.target.value });
  el.querySelector("#f-year").onchange = (e) => store.setFilters({ yearMin: Number(e.target.value) });
  el.querySelector("#f-followed").onclick = () => store.setFilters({ followedOnly: !state.filters.followedOnly });
  el.querySelector("#f-window").onclick = () => store.setFilters({ windowOpen: !state.filters.windowOpen });
  el.querySelector("#f-confirmed").onclick = () => store.setFilters({ confirmedOnly: !state.filters.confirmedOnly });
  el.querySelector("#f-csv").onclick = () => exportCsv(filtered(state), state.suivi);
  el.querySelectorAll("#f-status .chip").forEach((c) => { c.onclick = () => {
    const s = new Set(state.filters.statuses);
    s.has(c.dataset.v) ? s.delete(c.dataset.v) : s.add(c.dataset.v);
    store.setFilters({ statuses: s });
  }; });
  el.querySelectorAll("#f-genres .chip").forEach((c) => { c.onclick = () => {
    const s = new Set(state.filters.genres);
    s.has(c.dataset.v) ? s.delete(c.dataset.v) : s.add(c.dataset.v);
    store.setFilters({ genres: s });
  }; });
  return { update: () => render(el, store, ctx), updateResults: draw };
}

function followed(f) {
  if (!f) return "";
  return `<span class="followed">${icon("bookmark", 12)} ${esc(STAGES.find((s) => s.id === f.stage)?.label || "Suivie")}</span>`;
}

function cards(rows, suivi) {
  return `<div class="cards">${rows.map((r) => `
    <button class="scard fade-in" data-open="${esc(r.id)}">
      <div class="scard-cover">${coverArt(r)}<span class="scard-pills">${pill(r.status, true)}${priorityPill(r, true)}${confirmed(r) ? `<span class="pill pill-sm confirmed">${icon("check", 11)}</span>` : ""}</span><div class="scard-score">${r.score}<small>/100</small></div></div>
      <div class="scard-body">
        <div class="scard-title">${esc(r.title)}</div>
        <div class="scard-meta">${esc(r.author || "Auteur inconnu")} · ${fmtLabel(r.format)}${r.year ? ` · ${r.year}` : ""}</div>
        <div class="scard-why">${esc(r.reasons[0])}</div>
        <div class="scard-tags">${windowBadge(r.window, WINDOWS)}${followed(suivi[r.id])}
          ${r.genres.slice(0, 3).map((g) => `<span class="tag">${esc(g)}</span>`).join("")}</div>
      </div>
    </button>`).join("")}</div>`;
}

function table(rows, suivi) {
  return `<div class="table-wrap"><table>
    <thead><tr><th></th><th>Histoire</th><th>Statut</th><th>Score</th><th>Communauté</th><th>Grand public</th><th>Fenêtre</th><th>Suivi</th></tr></thead>
    <tbody>${rows.map((r) => `<tr class="clickable" data-open="${esc(r.id)}">
      <td style="width:58px">${cover(r, "cover-sm")}</td>
      <td><b>${esc(r.title)}</b><div class="muted" style="font-size:12.5px">${esc(r.author || "Auteur inconnu")} · ${fmtLabel(r.format)}</div></td>
      <td>${pill(r.status, true)}${priorityPill(r, true)}</td>
      <td style="white-space:nowrap">${scoreBar(r.score)}</td>
      <td>${esc(signalShort(r))}</td>
      <td>${esc(mainstreamShort(r))}</td>
      <td>${windowBadge(r.window, WINDOWS)}</td>
      <td>${suivi[r.id] ? `${followed(suivi[r.id])}<br>${rightsBadge(suivi[r.id].rights, RIGHTS)}` : `<span class="muted">—</span>`}</td>
    </tr>`).join("")}</tbody></table></div>`;
}

/** The stories shown, as a CSV file that opens in Excel (semicolons, UTF-8 with BOM). */
function exportCsv(rows, suivi) {
  const head = ["Titre", "Auteur", "Format", "Année", "Statut", "Score", "Fenêtre d'achat", "Pourquoi",
    "Grand public", "Adaptation", "Suivi", "Droits", "Note de l'équipe", "Lien"];
  const cell = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const lines = rows.map((r) => {
    const f = suivi[r.id];
    return [r.title, r.author, fmtLabel(r.format), r.year || "", STATUS[r.status].label, r.score,
      WINDOW[r.window]?.label || "", r.reasons[0], mainstreamShort(r), r.adaptation || "",
      f ? STAGES.find((s) => s.id === f.stage)?.label : "", f ? RIGHTS.find((x) => x.id === f.rights)?.label : "",
      f?.note || "", r.src].map(cell).join(";");
  });
  const blob = new Blob(["﻿" + [head.map(cell).join(";"), ...lines].join("\r\n")], { type: "text/csv;charset=utf-8" });
  const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob),
    download: `story-radar-liste-${new Date().toISOString().slice(0, 10)}.csv` });
  a.click(); URL.revokeObjectURL(a.href);
}
