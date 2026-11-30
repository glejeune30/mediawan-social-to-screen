// View: the team's follow-up board. A story enters with "Suivre" on its page, then moves from
// column to column (drag and drop, or the buttons on its page). Saved by the local server in
// data/team/suivi.json (or in this browser), exportable to share with the team.
import { STAGES, RIGHTS, STATUS } from "../config.js";
import { esc, icon, pill, cover, rightsBadge, fmtDate, toast } from "../ui.js";

export const title = "Suivi";

export function render(el, store, ctx) {
  const { state } = store;
  const ids = Object.keys(state.suivi);
  const byStage = Object.fromEntries(STAGES.map((s) => [s.id, []]));
  for (const id of ids) {
    const r = store.find(id);
    const f = state.suivi[id];
    (byStage[f.stage] || byStage.spotted).push({ r, f, id });
  }
  for (const list of Object.values(byStage)) list.sort((a, b) => (b.f.updated || "").localeCompare(a.f.updated || ""));
  const changed = ids.filter((id) => { const r = store.find(id); return r && state.suivi[id].followedStatus && r.status !== state.suivi[id].followedStatus; });

  el.innerHTML = `
  <div class="page-head fade-in"><div>
    <div class="eyebrow">Équipe</div>
    <h1>Le suivi</h1>
    <p class="lead">Les histoires que l'équipe suit, de la première alerte à la proposition. Glissez une carte
    d'une colonne à l'autre ; ouvrez-la pour noter les droits et votre avis.</p>
  </div>
  <div class="head-actions">
    <button class="btn" id="sv-export">${icon("download", 16)} Exporter</button>
    <label class="btn">${icon("upload", 16)} Importer<input type="file" id="sv-import" accept="application/json" hidden></label>
  </div></div>

  <div class="sv-info fade-in">
    <span>${icon("bookmark", 16)} <b>${ids.length}</b> histoire${ids.length > 1 ? "s" : ""} suivie${ids.length > 1 ? "s" : ""}</span>
    ${changed.length ? `<span class="sv-changed">${icon("refresh", 15)} ${changed.length} ont changé de statut depuis leur dernière mise à jour</span>` : ""}
    <span class="muted">${state.suiviMode === "server" ? "Enregistré sur cet ordinateur (data/team/suivi.json)" : "Enregistré dans ce navigateur"} ·
      exportez pour partager avec l'équipe</span>
  </div>

  ${ids.length ? "" : `<div class="card empty-board fade-in">${icon("bookmark", 28)}<h2>Aucune histoire suivie pour l'instant</h2>
    <p class="muted">Ouvrez la fiche d'une histoire (depuis le radar ou la liste) et cliquez sur <b>Suivre</b>.</p>
    <a class="btn btn-dark" href="#/radar">${icon("radar", 16)} Aller au radar</a></div>`}

  <div class="board fade-in">${STAGES.map((s) => `
    <section class="col" data-stage="${s.id}">
      <div class="col-head"><b>${esc(s.label)}</b><span class="col-count">${byStage[s.id].length}</span></div>
      <div class="col-help">${esc(s.help)}</div>
      <div class="col-body">${byStage[s.id].map(({ r, f, id }) => card(r, f, id)).join("")}</div>
    </section>`).join("")}</div>`;

  // drag and drop between columns
  el.querySelectorAll(".bcard").forEach((c) => {
    c.addEventListener("dragstart", (e) => { e.dataTransfer.setData("text/plain", c.dataset.id); c.classList.add("dragging"); });
    c.addEventListener("dragend", () => c.classList.remove("dragging"));
    c.addEventListener("click", () => ctx.openStory(c.dataset.id));
  });
  el.querySelectorAll(".col").forEach((col) => {
    col.addEventListener("dragover", (e) => { e.preventDefault(); col.classList.add("over"); });
    col.addEventListener("dragleave", () => col.classList.remove("over"));
    col.addEventListener("drop", (e) => {
      e.preventDefault(); col.classList.remove("over");
      const id = e.dataTransfer.getData("text/plain");
      if (id && state.suivi[id] && state.suivi[id].stage !== col.dataset.stage) {
        store.setSuivi(id, { stage: col.dataset.stage, followedStatus: store.find(id)?.status || null });
      }
    });
  });
  el.querySelector("#sv-export").onclick = () => {
    const blob = new Blob([JSON.stringify(state.suivi, null, 1)], { type: "application/json" });
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: `story-radar-suivi-${new Date().toISOString().slice(0, 10)}.json` });
    a.click(); URL.revokeObjectURL(a.href);
  };
  el.querySelector("#sv-import").onchange = async (e) => {
    try {
      const incoming = JSON.parse(await e.target.files[0].text());
      if (typeof incoming !== "object" || Array.isArray(incoming)) throw new Error();
      // merge: for each story, keep the most recent update
      const merged = { ...state.suivi };
      for (const [id, f] of Object.entries(incoming)) {
        if (!merged[id] || (f.updated || "") > (merged[id].updated || "")) merged[id] = f;
      }
      store.replaceSuivi(merged);
      toast(`Suivi importé : ${Object.keys(incoming).length} histoires`);
    } catch { toast("Ce fichier n'est pas un export du suivi"); }
  };
}

function card(r, f, id) {
  if (!r) {
    return `<div class="bcard gone" draggable="true" data-id="${esc(id)}"><b>${esc(id)}</b>
      <div class="muted">Plus dans le radar cette semaine</div></div>`;
  }
  const moved = f.followedStatus && r.status !== f.followedStatus;
  return `<div class="bcard" draggable="true" data-id="${esc(id)}">
    <div class="bcard-top">${cover(r, "cover-xs")}
      <div style="min-width:0"><div class="bcard-title">${esc(r.title)}</div>
        <div class="bcard-meta">${esc(r.author || "")}</div></div></div>
    <div class="bcard-badges">${pill(r.status, true)}${rightsBadge(f.rights, RIGHTS)}
      ${r.x?.press?.length ? `<span class="pill pill-sm" style="--pill:#FFF1D6;--pill-text:#8A5A00">${icon("news", 12)} presse</span>` : ""}</div>
    ${moved ? `<div class="bcard-moved">${icon("refresh", 13)} ${esc(STATUS[f.followedStatus]?.label || f.followedStatus)} → <b>${esc(STATUS[r.status].label)}</b></div>` : ""}
    ${f.note ? `<div class="bcard-note">${esc(f.note)}</div>` : ""}
    ${f.stage === "dropped" && f.reason ? `<div class="bcard-note"><b>Raison :</b> ${esc(f.reason)}</div>` : ""}
    <div class="bcard-date">${f.updated ? `Mis à jour le ${esc(fmtDate(f.updated, { day: "numeric", month: "short" }))}` : ""}</div>
  </div>`;
}
