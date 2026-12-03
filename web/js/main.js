// Story Radar — start-up: load the data, build the shell, route between views.
import { NAV, PARTNER_LOGOS } from "./config.js";
import { createStore } from "./store.js";
import { icon, fmtDate, toast, hideTip } from "./ui.js";
import { openStory, closeStory } from "./views/drawer.js";
import * as radar from "./views/radar.js";
import * as liste from "./views/list.js";
import * as suivi from "./views/suivi.js";
import * as tests from "./views/tests.js";
import * as methode from "./views/method.js";
import * as reglages from "./views/settings.js";
import * as comparer from "./views/compare.js";
import * as dossier from "./views/dossier.js";
import * as semaine from "./views/semaine.js";

// To add a page: write views/<name>.js with render(el, store, ctx), import it, add it here and in NAV.
// ("comparer" is not in the menu: it opens from the comparison tray.)
const VIEWS = { radar, liste, suivi, semaine, tests, methode, reglages, comparer, dossier };

async function loadData() {
  const res = await fetch("data/radar.json", { cache: "no-store" });
  if (!res.ok) throw new Error(`data/radar.json: ${res.status}`);
  return res.json();
}

/** #/<view>/<param> : the view, and an optional parameter (the story of a dossier). */
function routeParts() {
  const [id, ...rest] = location.hash.replace(/^#\/?/, "").split("?")[0].split("/");
  return { id: id || "radar", param: decodeURIComponent(rest.join("/")) };
}
const route = () => routeParts().id;

async function boot() {
  const store = createStore(await loadData());
  await store.loadSuivi();
  // synopses: a separate file that only exists on the computers that collected the data
  store.state.synopses = await fetch("data/synopses.json", { cache: "no-store" }).then((r) => (r.ok ? r.json() : {})).catch(() => ({}));
  window.__radar = store; // handy in the browser console
  const ctx = { openStory: (id) => openStory(store, id), navigate: (r) => { location.hash = `#/${r}`; } };
  const viewEl = document.getElementById("view");
  let current = null;

  document.getElementById("nav").innerHTML = NAV.map((n) =>
    `<a href="#/${n.id}" data-route="${n.id}">${icon(n.icon, 19)}<span>${n.label}</span></a>`).join("");

  const snap = () => {
    document.getElementById("snapshot").innerHTML = `Données du <b>${fmtDate(store.state.data.meta.snapshot)}</b>`;
  };

  function show() {
    const parts = routeParts();
    const id = VIEWS[parts.id] ? parts.id : "radar";
    ctx.param = parts.param;
    document.querySelectorAll("#nav a").forEach((a) => a.classList.toggle("on", a.dataset.route === id));
    hideTip();
    current = { id, api: VIEWS[id].render(viewEl, store, ctx) || null };
    document.title = `${VIEWS[id].title} · Story Radar`;
    window.scrollTo({ top: 0 });
    comparer.tray(store);
  }

  // theme: "control" (night) or "light"
  const themeBtn = document.getElementById("theme-toggle");
  const applyTheme = () => {
    const t = store.state.settings.theme || "control";
    document.documentElement.dataset.theme = t;
    themeBtn.innerHTML = icon(t === "control" ? "sun" : "moon", 17);
    themeBtn.title = t === "control" ? "Passer au thème clair" : "Passer au thème Salle de contrôle";
  };
  themeBtn.onclick = () => store.setSettings({ theme: store.state.settings.theme === "light" ? "control" : "light" });
  applyTheme();

  store.subscribe((what) => {
    if (!current) return;
    if (what === "settings") applyTheme();
    if (what === "compare") comparer.tray(store);
    if (what === "settings" && current.id === "reglages") { current.api?.update?.(); return; }
    if (what === "filters" && current.id !== "liste") return;
    if (what === "suivi" && !["suivi", "liste", "comparer"].includes(current.id)) return;
    if (what === "compare" && current.id !== "comparer") return;
    current = { id: current.id, api: VIEWS[current.id].render(viewEl, store, ctx) || null };
    if (what === "data") snap();
  });

  // global search -> list view
  const search = document.getElementById("global-search");
  search.addEventListener("input", () => {
    store.setFilters({ q: search.value });
    if (route() !== "liste") location.hash = "#/liste";
  });

  // drawer
  document.querySelector("#drawer .drawer-backdrop").onclick = closeStory;
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeStory();
    if (e.key === "/" && document.activeElement !== search) { e.preventDefault(); search.focus(); }
  });

  window.addEventListener("hashchange", show);
  snap();
  show();
  partnerLogo();
  refreshButton(store);
}

/** Shows the official partner logo if its file is in assets/partners/, otherwise the name. */
async function partnerLogo() {
  const slot = document.getElementById("partner-logo");
  for (const src of PARTNER_LOGOS) {
    const ok = await new Promise((resolve) => {
      const img = new Image(); img.onload = () => resolve(true); img.onerror = () => resolve(false); img.src = src;
    });
    if (ok) { slot.innerHTML = `<img src="${src}" alt="Mediawan">`; return; }
  }
}

/** "Refresh the data" button: only when the local server (server.py) is running. */
async function refreshButton(store) {
  const btn = document.getElementById("refresh");
  let status;
  try { const r = await fetch("api/status", { cache: "no-store" }); if (!r.ok) throw 0; status = await r.json(); }
  catch { btn.hidden = true; return; }
  const idle = () => { btn.classList.remove("busy"); btn.innerHTML = `${icon("refresh", 16)}<span class="btn-label">Rafraîchir les données</span>`; };
  const busy = (step) => { btn.classList.add("busy"); btn.innerHTML = `${icon("refresh", 16)}<span class="btn-label">${step || "Collecte en cours…"}</span>`; };
  async function poll() {
    const s = await (await fetch("api/status", { cache: "no-store" })).json();
    if (s.running) { busy(s.step); setTimeout(poll, 4000); return; }
    idle();
    if (s.ok) { store.setData(await loadData()); toast("Données mises à jour"); }
    else if (s.ok === false) toast("La collecte a échoué : réessayez dans quelques minutes", 6000);
  }
  btn.onclick = async () => {
    if (!confirm("Récupérer les données de la semaine (AniList, Open Library, Wikidata, Wikipedia) ? Cela prend environ 15 minutes.")) return;
    await fetch("api/refresh", { method: "POST" });
    busy(); toast("Collecte lancée : vous pouvez continuer à utiliser le radar", 5000);
    setTimeout(poll, 3000);
  };
  if (status.running) { busy(status.step); poll(); } else idle();
}

boot().catch((err) => {
  console.error(err);
  document.getElementById("view").innerHTML = `<div class="card"><h2>Impossible de charger les données</h2>
    <p class="muted">Lancez l'interface avec <code>lancer_app.bat</code> (ou <code>python server.py</code>), puis ouvrez
    <code>http://localhost:8600</code>. Détail : ${String(err.message || err)}</p></div>`;
});
