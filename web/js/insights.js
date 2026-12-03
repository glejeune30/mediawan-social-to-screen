// Story Radar — what the team needs to decide: who holds the rights, which screen format suits the
// story, how crowded its genre is on screen, and whether an alert is confirmed week after week.
// Used by the story page, the dossier, the weekly note and the comparison.

const norm = (g) => ({ "Sci-Fi": "Science fiction", Mystery: "Thriller & mystery", Thriller: "Thriller & mystery",
  Psychological: "Thriller & mystery" }[g] || g);

const SCREEN_FORMATS = new Set(["Anime", "Series", "Film"]);
// what an anime is adapted from (AniList), in French
const SOURCE_FR = { Manga: "manga", "Light novel": "light novel", "Web novel": "roman web", Novel: "roman",
  "Video game": "jeu vidéo", Game: "jeu", Webtoon: "webtoon", "Visual novel": "visual novel", Comic: "BD",
  "Picture book": "livre illustré", "Multimedia project": "projet multimédia", "Live action": "film ou série", Other: "autre" };

/** Who to contact: the original publisher first, then those who already bought foreign rights.
 *  Works already on screen: the producer or the studio (remake rights), and the work they come from. */
export function contact(r) {
  const x = r.x || {};
  if (SCREEN_FORMATS.has(r.format)) {
    const sc = r.screen || {};
    const maker = sc.studio || null;
    const search = (who) => `https://www.google.com/search?q=${encodeURIComponent(`${who} remake rights "${r.title}"`)}`;
    return {
      screen: true, original: maker, foreign: null,
      source: maker ? (r.format === "Anime" ? "AniList" : "Wikidata") : null,
      roleLabel: r.format === "Anime" ? "Studio" : "Production",
      basedOn: sc.basedOn || null, network: sc.network || null, native: sc.native || null,
      links: maker ? [{ who: maker.split(",")[0].trim(), url: search(maker.split(",")[0].trim()) }] : [],
      author: r.author || null,
    };
  }
  const original = x.muOriginalPublishers || x.wdPublishers || x.olPublishers || null;
  const foreign = r.format !== "Book" ? x.muEnPublishers : null;
  const search = (who) => `https://www.google.com/search?q=${encodeURIComponent(`${who} film TV rights licensing "${r.title}"`)}`;
  return {
    original, foreign,
    source: x.muOriginalPublishers ? "MangaUpdates" : x.wdPublishers ? "Wikidata" : x.olPublishers ? "Open Library" : null,
    links: [original, foreign].filter(Boolean).map((who) => ({ who: who.split(",")[0].trim(), url: search(who.split(",")[0].trim()) })),
    author: r.author || null,
  };
}

/** Suggested screen format: a rule of thumb from the format, the genres and the length. */
export function formatAdvice(r) {
  const g = new Set(r.genres.map(norm));
  const x = r.x || {};
  const has = (...l) => l.some((k) => g.has(k));
  const from = r.screen?.basedOn;
  if (r.format === "Anime") {
    const source = SOURCE_FR[from] || (from || "").toLowerCase();
    return from && from !== "Original"
      ? { label: "Série en prises de vues réelles", why: `anime adapté d'une œuvre existante (${source}) : les droits passent par l'éditeur de l'œuvre d'origine, pas seulement par le studio` }
      : { label: "Série en prises de vues réelles", why: "anime original : les droits de remake sont chez le studio et son comité de production" };
  }
  if (r.format === "Series") {
    return { label: "Remake en série", why: from
      ? `série tirée de « ${from} » : vérifier qui détient les droits de l'œuvre d'origine avant ceux du format`
      : "adapter le format (personnages, intrigue) au public français, comme les remakes de séries coréennes ou israéliennes" };
  }
  if (r.format === "Film") {
    return { label: "Remake en film ou mini-série", why: from
      ? `film tiré de « ${from} » : les droits de l'œuvre d'origine comptent autant que ceux du film`
      : "un film étranger qui marche chez lui : le remake local est un chemin connu (Perfetti sconosciuti, refait en France sous le titre Le Jeu et dans une vingtaine d'autres pays)" };
  }
  if (r.format === "Manga") return { label: "Série d'animation", why: "manga : l'anime est le débouché naturel, avec des droits souvent gérés par l'éditeur japonais" };
  if (r.format === "Manhua") return { label: "Série d'animation", why: "manhua : la Chine l'adapte surtout en animation (donghua) ; droits souvent tenus par la plateforme de publication" };
  if (r.format === "Novel") {
    if (r.country === "JP") return { label: "Série d'animation", why: "light novel : le chemin habituel passe par un manga puis un anime" };
    return { label: "Webtoon, puis série", why: "roman web : souvent adapté d'abord en webtoon, qui sert de pilote visuel (Solo Leveling, Omniscient Reader)" };
  }
  if (r.format === "Webtoon") {
    if (has("Romance", "Drama", "Slice of Life", "Comedy") && !has("Action"))
      return { label: "Série en prises de vues réelles", why: "romance ou drame : le format des séries coréennes adaptées de webtoons" };
    if (has("Horror", "Thriller & mystery", "Psychological"))
      return { label: "Série courte en prises de vues réelles", why: "horreur ou thriller : des saisons courtes et tendues (Sweet Home)" };
    return { label: "Série d'animation", why: "action et fantasy : des combats et des mondes plus simples à produire en animation (Solo Leveling)" };
  }
  if ((x.wdSeriesParts || 0) >= 3) return { label: "Série en plusieurs saisons", why: `une saga de ${x.wdSeriesParts} tomes nourrit plusieurs saisons` };
  if (has("Romantasy", "Fantasy", "Science fiction")) return { label: "Série", why: "un univers riche à développer sur plusieurs épisodes" };
  if (has("Thriller & mystery")) return { label: "Mini-série ou film", why: "une intrigue fermée, en un film ou une saison" };
  if (has("Romance")) return { label: "Film ou mini-série", why: "une histoire d'amour qui tient en un film (It Ends with Us)" };
  return { label: "Série ou film", why: "à décider à la lecture" };
}

/** How crowded each of the story's genres is on screen (Wikidata, scripts/run_genres.py). */
export function genreScreen(r, data) {
  const gs = data.genresScreen?.genres || {};
  const out = [];
  for (const g of new Set(r.genres.map(norm))) {
    const v = gs[g];
    if (v) out.push({ genre: g, ...v });
  }
  return out;
}
export const LEVELS = {
  crowded: { label: "très adapté à l'écran", tone: "warn" },
  common: { label: "courant à l'écran", tone: "info" },
  rare: { label: "encore rare à l'écran", tone: "ok" },
};

/** A priority alert: "Act now", with a community already in the bigger half of its format. */
export const PRIORITY_HELP = "« Agir maintenant », avec déjà une grande communauté pour son format (plus de fans que la moitié des BD du grand banc de test : 11 600 pour un manga, 12 100 pour un webtoon, 4 300 pour un manhua). Sur ce banc, la seule variante qui trie mieux que le hasard.";
export function priorityPill(r, short = false) {
  return r.priority ? `<span class="pill pill-sm priority" title="${PRIORITY_HELP}">${short ? "★" : "★ prioritaire"}</span>` : "";
}

/** An "Act now" alert is confirmed when the story was already "Act now" at the previous collection. */
export function confirmed(r) {
  const h = r.history || [];
  return r.status === "Act now" && h.length >= 2 && h[h.length - 2][1] === "Act now";
}
