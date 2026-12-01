// Extension: points for stories whose genre is still rare on screen (less competition), from the
// count of films and series adapted from books, manga and webtoons (Wikidata, scripts/run_genres.py).
export default {
  id: "genres-rares",
  label: "Genres encore rares à l'écran",
  icon: "chart",
  description: "Des points quand l'histoire appartient à un genre encore peu adapté à l'écran : moins de concurrence pour la même idée.",
  enabled: false,
  settings: [
    { key: "rarePoints", type: "range", min: 0, max: 20, step: 1, unit: " pts", default: 6, label: "Bonus" },
    { key: "rareCrowdedMalus", type: "toggle", label: "Retirer autant de points aux genres très adaptés", default: false },
  ],
  points(story, s) {
    const gs = story._genresScreen;   // the screen trend of the story's genres, set by store.js
    if (!gs) return null;
    const levels = story.genres.map((g) => gs[g]?.level).filter(Boolean);
    if (levels.includes("rare")) return { points: s.rarePoints, reason: "Genre encore rare à l'écran" };
    if (s.rareCrowdedMalus && levels.length && levels.every((l) => l === "crowded")) {
      return { points: -s.rarePoints, reason: "Genre déjà très adapté à l'écran" };
    }
    return null;
  },
};
