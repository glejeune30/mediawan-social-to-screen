// View: the dossier of one story, a page ready to print or save as PDF for a development committee.
// Address: #/dossier/<story id>. Opened from the "Dossier" button of a story page.
import { STATUS, STAGES, RIGHTS, WINDOW } from "../config.js";
import { esc, icon, pill, cover, fmtLabel, fmtDate, rightsBadge } from "../ui.js";
import { rightsBlock, twinsBlock, contactBlock, potentialBlock, synopsisBlock } from "./drawer.js";
import { confirmed, priorityPill } from "../insights.js";

export const title = "Dossier";

export function render(el, store, ctx) {
  const r = store.find(ctx.param);
  if (!r) {
    el.innerHTML = `<div class="card empty-board">${icon("book", 28)}<h2>Histoire introuvable</h2>
      <a class="btn btn-dark" href="#/liste">Aller à la liste</a></div>`;
    return;
  }
  const d = store.state.data;
  const f = store.state.suivi[r.id];
  const w = WINDOW[r.window];
  el.innerHTML = `
  <div class="no-print doc-bar">
    <a class="btn" href="javascript:history.back()">${icon("arrow", 16)} Retour</a>
    <button class="btn btn-dark" id="doc-print">${icon("download", 16)} Imprimer ou enregistrer en PDF</button>
  </div>
  <article class="doc">
    <header class="doc-head">
      <div class="doc-brand"><img src="assets/logo.svg" alt=""> Story Radar · dossier</div>
      <div class="doc-date">Données du ${esc(fmtDate(d.meta.snapshot))}</div>
    </header>
    <section class="doc-hero">
      ${r.cover ? `<img class="doc-cover" src="${esc(r.cover)}" alt="" referrerpolicy="no-referrer">` : cover(r, "doc-cover cover-ph")}
      <div>
        <div class="doc-pills">${pill(r.status)}${priorityPill(r)}${confirmed(r) ? `<span class="pill pill-sm confirmed">${icon("check", 12)} confirmée</span>` : ""}
          ${w ? `<span class="pill" style="--pill:${w.color};--pill-text:${w.text}">${esc(w.label)}</span>` : ""}</div>
        <h1>${esc(r.title)}</h1>
        <div class="doc-meta">${esc(r.author || "Auteur inconnu")} · ${fmtLabel(r.format)}${r.year ? ` · ${r.year}` : ""}
          · ${r.genres.map(esc).join(", ")}</div>
        <div class="doc-score"><b>${r.score}</b>/100 · ${esc(STATUS[r.status].help)}</div>
      </div>
    </section>
    ${synopsisBlock(store.state.synopses?.[r.id])}
    <div><h3>Pourquoi maintenant</h3><ul class="reasons">${r.reasons.map((t) => `<li>${esc(t)}</li>`).join("")}</ul>
      ${w ? `<p class="muted" style="margin:6px 0 0;font-size:13px"><b>Fenêtre d'achat :</b> ${esc(w.help)}</p>` : ""}</div>
    ${contactBlock(r)}
    ${rightsBlock(r, r.x || {})}
    ${twinsBlock(r)}
    ${potentialBlock(r, r.x || {}, d)}
    ${f ? `<div><h3>Suivi de l'équipe</h3><p style="margin:0"><b>${esc(STAGES.find((s) => s.id === f.stage)?.label || "")}</b>
      · ${rightsBadge(f.rights, RIGHTS)}</p>${f.note ? `<p class="synopsis" style="margin-top:6px">${esc(f.note)}</p>` : ""}</div>` : ""}
    <footer class="doc-foot">Sources : ${r.format === "Series" || r.format === "Film" ? "Wikipedia dans sa langue"
      : r.format !== "Book" ? "AniList" : "Open Library"}, Wikipedia, Wikidata${r.x?.muUrl ? ", MangaUpdates" : ""}.
      Fiche : <a href="${esc(r.src)}">${esc(r.src)}</a>. Généré par Story Radar le ${esc(fmtDate(new Date().toISOString()))}.
      Les jumeaux et la fenêtre d'achat sont des repères, pas des prédictions.</footer>
  </article>`;
  el.querySelector("#doc-print").onclick = () => window.print();
}
