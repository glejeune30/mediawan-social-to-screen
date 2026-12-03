// View: the note of the week, the five stories to look at now, ready to print or send as PDF.
// Chosen among the stories not yet adapted: buying window open first, then priority alerts, then
// "Act now", then score.
import { STATUS, WINDOW } from "../config.js";
import { esc, icon, pill, cover, fmtLabel, fmtDate } from "../ui.js";
import { contact, formatAdvice, confirmed, priorityPill } from "../insights.js";

export const title = "La semaine";

const RANK = { open: 0, closing: 1, early: 2, late: 3, check: 4, closed: 5 };

export function pickOfTheWeek(state, n = 5) {
  return state.scored.filter((r) => r.status !== "Already adapted")
    .sort((a, b) => (RANK[a.window] ?? 9) - (RANK[b.window] ?? 9)
      || (b.priority - a.priority)
      || (a.status === "Act now" ? 0 : 1) - (b.status === "Act now" ? 0 : 1) || b.score - a.score)
    .slice(0, n);
}

export function render(el, store, ctx) {
  const { state } = store;
  const d = state.data;
  const picks = pickOfTheWeek(state);
  const live = state.scored.filter((r) => r.status !== "Already adapted");
  const moved = state.scoredAll.filter((r) => { const h = r.history || []; return h.length >= 2 && h[h.length - 1][1] !== h[h.length - 2][1]; });
  const conf = live.filter(confirmed);
  const nAct = live.filter((r) => r.status === "Act now").length;
  const nOpen = live.filter((r) => r.window === "open").length;
  const plural = (n, one, many) => `${n} ${n > 1 ? many : one}`;
  el.innerHTML = `
  <div class="no-print doc-bar">
    <span class="muted">La note se met à jour à chaque collecte.</span>
    <button class="btn btn-dark" id="doc-print">${icon("download", 16)} Imprimer ou enregistrer en PDF</button>
  </div>
  <article class="doc">
    <header class="doc-head">
      <div class="doc-brand"><img src="assets/logo.svg" alt=""> Story Radar · note de la semaine</div>
      <div class="doc-date">Données du ${esc(fmtDate(d.meta.snapshot))}</div>
    </header>
    <h1 style="margin:6px 0 4px">Les ${picks.length} histoires à regarder cette semaine</h1>
    <p class="lead" style="margin:0 0 14px">${plural(nAct, "alerte", "alertes")} « Agir maintenant »
      ${conf.length ? `dont ${plural(conf.length, "confirmée", "confirmées")} par deux collectes de suite`
        : nAct ? "(aucune encore confirmée par deux collectes de suite)" : ""} ·
      ${plural(nOpen, "fenêtre d'achat ouverte", "fenêtres d'achat ouvertes")} ·
      ${moved.length} histoire${moved.length > 1 ? "s ont" : " a"} changé de statut depuis la dernière collecte.</p>
    ${picks.map((r, i) => {
      const c = contact(r); const adv = formatAdvice(r); const t = r.twins?.[0];
      const syn = state.synopses?.[r.id];
      return `<section class="pick">
        <div class="pick-n">${i + 1}</div>
        ${cover(r, "pick-cover")}
        <div class="pick-main">
          <div class="pick-title"><a href="#/dossier/${encodeURIComponent(r.id)}">${esc(r.title)}</a>
            <span class="muted">· ${esc(r.author || "")} · ${fmtLabel(r.format)}${r.year ? ` · ${r.year}` : ""}</span></div>
          <div class="doc-pills">${pill(r.status, true)}${priorityPill(r)}${confirmed(r) ? `<span class="pill pill-sm confirmed">confirmée</span>` : ""}
            ${WINDOW[r.window] ? `<span class="pill pill-sm" style="--pill:${WINDOW[r.window].color};--pill-text:${WINDOW[r.window].text}">${esc(WINDOW[r.window].label)}</span>` : ""}
            <span class="pill pill-sm" style="--pill:var(--lilac);--pill-text:var(--text)">score ${r.score}</span></div>
          ${syn ? `<p class="pick-syn">${esc(syn.length > 260 ? syn.slice(0, 260).replace(/\s\S*$/, "") + "…" : syn)}</p>` : ""}
          <ul class="pick-facts">
            <li><b>Pourquoi :</b> ${esc(r.reasons[0])}</li>
            <li><b>Format conseillé :</b> ${esc(adv.label)} (${esc(adv.why)})</li>
            <li><b>À contacter :</b> ${c.original ? esc(c.original) : c.screen ? "producteur à identifier" : "éditeur à identifier"}${c.foreign ? ` · en anglais : ${esc(c.foreign)}` : ""}</li>
            ${t ? `<li><b>Ressemble à :</b> ${esc(t.title)} (${Math.round(t.sim * 100)} %), acheté ${t.lead > 0 ? `${Math.round(t.lead)} mois après son alerte` : "peu après son alerte"}</li>` : ""}
          </ul>
        </div>
      </section>`;
    }).join("") || `<p class="muted">Aucune histoire avec ces réglages.</p>`}
    <footer class="doc-foot">Story Radar · Business Deep Dive Mediawan × Albert School, Team 21. Sources publiques :
      AniList, Open Library, Wikipedia (en anglais et dans la langue des séries et films), Wikidata, MangaUpdates, presse
      professionnelle. Le radar repère les candidates tôt ;
      le choix se fait à la lecture et après vérification des droits.</footer>
  </article>`;
  el.querySelector("#doc-print").onclick = () => window.print();
  el.querySelectorAll(".pick").forEach((s, i) => { s.querySelector(".pick-cover")?.addEventListener("click", () => ctx.openStory(picks[i].id)); });
}
