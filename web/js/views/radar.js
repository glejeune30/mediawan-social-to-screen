// View: the weekly radar (home page), "control room" style but calm: three gauges, the radar in the
// middle (3D, 2D or map, in tabs), the event log on the right, and the five strongest signals.
import { STATUSES, STATUS, STAGES, WINDOW, WINDOWS } from "../config.js";
import { counts } from "../scoring.js";
import { polarRadar, scatterMap } from "../charts.js";
import { mountRadar3D } from "../radar3d.js";
import { esc, icon, pill, cover, fmtDate, fmtLabel, windowBadge } from "../ui.js";
import { confirmed, priorityPill } from "../insights.js";
import { bindDots } from "./common.js";

export const title = "Radar";

const VIEWS = [["3d", "Radar 3D", "cube"], ["2d", "Plan", "radar"], ["map", "Carte", "map"]];

export function render(el, store, ctx) {
  const { state } = store;
  const rows = state.scored;
  const c = counts(rows);
  const d = state.data;
  const live = rows.filter((r) => r.status !== "Already adapted");
  const open = live.filter((r) => r.window === "open").length;
  const followed = Object.keys(state.suivi).length;
  const top = live.slice(0, 5);
  const view = VIEWS.some(([v]) => v === state.settings.radarView) ? state.settings.radarView : "3d";

  el.innerHTML = `
  <div class="page-head fade-in"><div>
    <div class="eyebrow">Données du ${fmtDate(d.meta.snapshot)}</div>
    <h1>Le radar de la semaine</h1>
    <p class="lead">Les histoires qui accélèrent dans leur communauté alors que le grand public ne les connaît pas encore.</p>
  </div>
  <div class="head-actions"><a class="btn btn-dark" href="#/semaine">${icon("news", 16)} Note de la semaine</a></div></div>

  <div class="ctrl fade-in">
    <div class="gauges">
      ${gauge(c["Act now"], live.length, "Agir maintenant", "à traiter tout de suite", "#FF5A4E", "#/liste")}
      ${gauge(open, live.length, "Fenêtres ouvertes", "droits au plus bas", WINDOW.open.color, "#/liste")}
      ${gauge(followed, Math.max(1, c["Act now"] + c.Prepare), "Suivies", followed ? "par l'équipe" : "ouvrez une fiche › Suivre", "#9B82D6", "#/suivi")}
    </div>

    <section class="card radar-main">
      <div class="card-head"><h2>Le radar</h2>
        <div class="seg view-seg">${VIEWS.map(([v, label, ic]) =>
          `<button data-view="${v}" class="${v === view ? "on" : ""}">${icon(ic, 15)} ${label}</button>`).join("")}</div></div>
      <div class="radar-stage" id="radar-stage"></div>
      <div class="legend">${STATUSES.filter((s) => s.id !== "Already adapted" || !state.settings.hideAdapted)
        .map((s) => `<span><i style="background:${s.color}"></i>${s.label}</span>`).join("")}</div>
    </section>

    <section class="card events">
      <div class="card-head"><h2>Journal</h2><span class="hint">${icon("bell", 14)}</span></div>
      <ol class="evlist">${events(state, store).slice(0, 9).map((e) => `
        <li class="ev ev-${e.kind}" ${e.id ? `data-open="${esc(e.id)}"` : ""}>
          <span class="ev-dot"></span>
          <div><div class="ev-text">${e.html}</div><div class="ev-meta">${esc(e.when)} · ${esc(e.source)}</div></div>
        </li>`).join("") || `<li class="muted">Rien de neuf.</li>`}</ol>
    </section>
  </div>

  <section class="fade-in">
    <div class="strip-head"><h2>Les cinq signaux les plus forts</h2><a href="#/liste" class="link">Toute la liste ${icon("arrow", 16)}</a></div>
    <div class="strip">${top.map((r, i) => `
      <button class="sig" data-open="${esc(r.id)}">
        <span class="sig-rank">${i + 1}</span>
        ${cover(r, "cover-sm")}
        <div class="sig-main"><div class="sig-title">${esc(r.title)}</div>
          <div class="sig-meta">${fmtLabel(r.format)}${r.year ? ` · ${r.year}` : ""}</div>
          <div class="sig-pills">${pill(r.status, true)}${priorityPill(r, true)}${windowBadge(r.window, WINDOWS)}</div></div>
        <b class="sig-score">${r.score}</b>
      </button>`).join("") || `<div class="empty">Aucune histoire avec ces réglages.</div>`}</div>
  </section>`;

  const stage = el.querySelector("#radar-stage");
  const drawView = (v) => {
    stage.className = `radar-stage view-${v}`;
    if (v === "3d") {
      mountRadar3D(stage, rows, { onOpen: ctx.openStory, animate: state.settings.radarSweep });
    } else if (v === "2d") {
      stage.innerHTML = `<div class="polar-wrap">${polarRadar(rows, { sweep: state.settings.radarSweep })}</div>`;
      bindDots(stage, store, ctx);
    } else {
      stage.innerHTML = `<p class="hint" style="margin:0 0 8px">En haut : l'histoire accélère plus que les autres de son format. À gauche : le grand public ne la connaît pas encore.</p>
        <div class="map-wrap">${scatterMap(rows, state.settings)}</div>`;
      bindDots(stage, store, ctx);
    }
  };
  drawView(view);
  el.querySelectorAll("[data-view]").forEach((b) => { b.onclick = () => {
    el.querySelectorAll("[data-view]").forEach((x) => x.classList.toggle("on", x === b));
    state.settings.radarView = b.dataset.view;   // remembered, without re-rendering the page
    localStorage.setItem("storyRadar.settings.v1", JSON.stringify(state.settings));
    drawView(b.dataset.view);
  }; });
  el.querySelectorAll(".strip [data-open], .evlist [data-open]").forEach((b) => { b.onclick = () => ctx.openStory(b.dataset.open); });
}

/** A ring gauge, like the "load" rings of a control panel. */
function gauge(value, total, label, sub, color, href) {
  const R = 38, C = 2 * Math.PI * R, p = Math.max(0, Math.min(1, value / Math.max(1, total)));
  return `<a class="card gauge" href="${href}">
    <svg viewBox="0 0 100 100" class="gauge-ring" aria-hidden="true">
      <circle cx="50" cy="50" r="${R}" class="gauge-track"/>
      <circle cx="50" cy="50" r="${R}" class="gauge-val" style="stroke:${color};stroke-dasharray:${(C * p).toFixed(1)} ${C.toFixed(1)}"/>
    </svg>
    <div class="gauge-txt"><div class="gauge-v" style="color:${color}">${value}</div>
      <div class="gauge-l">${esc(label)}</div><div class="gauge-s">${esc(sub)}</div></div>
  </a>`;
}

/** The event log: what changed, newest first. */
function events(state, store) {
  const out = [];
  const snap = state.data.meta.snapshot;
  const day = (iso) => fmtDate(iso, { day: "numeric", month: "short" });
  for (const r of state.scoredAll) {
    const h = r.history || [];
    if (h.length >= 2 && h[h.length - 1][1] !== h[h.length - 2][1]) {   // status changed since last week
      out.push({ date: h[h.length - 1][0], kind: r.status === "Act now" ? "hot" : "info", id: r.id, source: "radar",
        html: `<b>${esc(r.title)}</b> : ${esc(STATUS[h[h.length - 2][1]]?.label || "")} → ${esc(STATUS[r.status].label)}`, prio: 1 });
    }
    for (const p of r.x?.press || []) {
      out.push({ date: p.date || snap, kind: "warn", id: r.id, source: p.outlet,
        html: `Presse : <b>${esc(r.title)}</b> citée avec des mots de contrat`, prio: 0 });
    }
    if (r.x?.wdAdaptations && r.adapted) {
      out.push({ date: snap, kind: "muted", id: r.id, source: "Wikidata",
        html: `Adaptation listée : <b>${esc(r.title)}</b> (${esc(r.x.wdAdaptations.split(" | ")[0])})`, prio: 3 });
    }
  }
  for (const [id, f] of Object.entries(state.suivi)) {
    const r = store.find(id);
    if (!r || !f.updated) continue;
    out.push({ date: f.updated.slice(0, 10), kind: "team", id, source: "équipe",
      html: `<b>${esc(r.title)}</b> : ${esc(STAGES.find((s) => s.id === f.stage)?.label || "suivie")}`, prio: 0, at: f.updated });
  }
  for (const r of state.scored.filter((x) => x.status === "Act now").slice(0, 6)) {
    out.push({ date: snap, kind: "hot", id: r.id, source: "radar",
      html: `${r.priority ? "Alerte prioritaire" : confirmed(r) ? "Alerte confirmée" : "Alerte"} : <b>${esc(r.title)}</b>, score ${r.score}`,
      prio: r.priority || confirmed(r) ? 1 : 2 });
  }
  return out.sort((a, b) => (b.at || b.date).localeCompare(a.at || a.date) || a.prio - b.prio)
    .map((e) => ({ ...e, when: day(e.date) }));
}
