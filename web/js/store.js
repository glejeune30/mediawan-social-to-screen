// Story Radar — application state: data, settings (saved in the browser), filters, and the
// team's follow-up board (saved by the local server in data/team/suivi.json, or in the browser).
import { DEFAULT_SETTINGS } from "./config.js";
import { scoreAll, inScope } from "./scoring.js";

const KEY = "storyRadar.settings.v1";
const SUIVI_KEY = "storyRadar.suivi.v1";

function loadSettings() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) || "{}");
    return { ...DEFAULT_SETTINGS, ...saved };
  } catch { return { ...DEFAULT_SETTINGS }; }
}

/** Gives each story the screen trend of its genres (for the extensions that use it). */
function decorate(data) {
  const gs = data.genresScreen?.genres || {};
  const norm = (g) => ({ "Sci-Fi": "Science fiction", Mystery: "Thriller & mystery", Thriller: "Thriller & mystery" }[g] || g);
  for (const st of data.stories) {
    st._genresScreen = Object.fromEntries(st.genres.map((g) => [g, gs[norm(g)]]).filter(([, v]) => v));
  }
  return data;
}

export function createStore(data) {
  decorate(data);
  const listeners = new Set();
  const state = {
    data,
    settings: loadSettings(),
    filters: { q: "", format: "all", statuses: new Set(["Act now", "Prepare", "Watch"]), genres: new Set(),
               sort: "status", layout: "cards", yearMin: 0, followedOnly: false, windowOpen: false, confirmedOnly: false },
    compare: JSON.parse(sessionStorage.getItem("storyRadar.compare") || "[]"),   // up to 3 ids
    scored: [],
    suivi: {},            // story id -> { stage, rights, note, reason, followedStatus, updated }
    suiviMode: "local",   // "server": data/team/suivi.json ; "local": this browser only
  };
  const rescore = () => {
    const all = scoreAll(state.data.stories, state.settings);
    state.scoredAll = all;
    state.scored = all.filter((r) => inScope(r, state.settings)
      && !(state.settings.hideAdapted && r.status === "Already adapted"));
  };
  const emit = (what) => listeners.forEach((fn) => fn(what));
  let saveTimer = null;
  const saveSuivi = () => {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(async () => {
      localStorage.setItem(SUIVI_KEY, JSON.stringify(state.suivi));   // always a local copy
      if (state.suiviMode !== "server") return;
      try {
        await fetch("api/suivi", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify(state.suivi) });
      } catch { /* the local copy stays */ }
    }, 400);
  };
  rescore();
  return {
    state,
    subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn); },
    setSettings(patch) {
      Object.assign(state.settings, patch);
      localStorage.setItem(KEY, JSON.stringify(state.settings));
      rescore(); emit("settings");
    },
    resetSettings() {
      state.settings = { ...DEFAULT_SETTINGS };
      localStorage.removeItem(KEY);
      rescore(); emit("settings");
    },
    setFilters(patch) { Object.assign(state.filters, patch); emit("filters"); },
    setData(d) { state.data = decorate(d); rescore(); emit("data"); },
    find(id) { return state.scoredAll.find((r) => r.id === id); },

    /** Loads the board: from the local server if it runs, otherwise from this browser. */
    async loadSuivi() {
      try {
        const r = await fetch("api/suivi", { cache: "no-store" });
        if (!r.ok) throw new Error(String(r.status));
        state.suivi = await r.json();
        state.suiviMode = "server";
        const local = JSON.parse(localStorage.getItem(SUIVI_KEY) || "{}");
        if (!Object.keys(state.suivi).length && Object.keys(local).length) {   // first run with a server
          state.suivi = local; saveSuivi();
        }
      } catch {
        state.suivi = JSON.parse(localStorage.getItem(SUIVI_KEY) || "{}");
        state.suiviMode = "local";
      }
    },
    /** patch = null stops following the story. */
    setSuivi(id, patch) {
      if (patch === null) delete state.suivi[id];
      else {
        const cur = state.suivi[id] || { stage: "spotted", rights: "unknown", note: "", reason: "",
          followedStatus: this.find(id)?.status || null };
        state.suivi[id] = { ...cur, ...patch, updated: new Date().toISOString() };
      }
      saveSuivi(); emit("suivi");
    },
    replaceSuivi(all) { state.suivi = all; saveSuivi(); emit("suivi"); },
    /** Adds or removes a story from the comparison (3 at most). Returns false when full. */
    toggleCompare(id) {
      const i = state.compare.indexOf(id);
      if (i >= 0) state.compare.splice(i, 1);
      else if (state.compare.length >= 3) return false;
      else state.compare.push(id);
      sessionStorage.setItem("storyRadar.compare", JSON.stringify(state.compare));
      emit("compare");
      return true;
    },
  };
}

/** Stories after the filters of the list view. */
export function filtered(state) {
  const f = state.filters;
  const q = f.q.trim().toLowerCase();
  let rows = state.scored.filter((r) =>
    (f.format === "all" || r.format === f.format)
    && f.statuses.has(r.status)
    && (!f.genres.size || r.genres.some((g) => f.genres.has(g)))
    && (!f.yearMin || (r.year && r.year >= f.yearMin))
    && (!f.followedOnly || state.suivi[r.id])
    && (!f.windowOpen || r.window === "open")
    && (!f.confirmedOnly || (r.status === "Act now" && (r.history || []).length >= 2 && r.history[r.history.length - 2][1] === "Act now"))
    && (!q || r.title.toLowerCase().includes(q) || r.author.toLowerCase().includes(q)));
  if (f.sort === "score") rows = [...rows].sort((a, b) => b.score - a.score);
  if (f.sort === "accel") rows = [...rows].sort((a, b) => b.accel - a.accel);
  if (f.sort === "title") rows = [...rows].sort((a, b) => a.title.localeCompare(b.title, "fr"));
  return rows;
}
