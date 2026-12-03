// Extension: fit with the catalogue Mediawan is building. The team ticks the genres and the format
// it is looking for; matching stories get extra points.
export default {
  id: "adequation-catalogue",
  label: "Adéquation au catalogue",
  icon: "target",
  description: "Des points pour les histoires qui correspondent à ce que Mediawan cherche : les genres cochés, le format visé.",
  enabled: false,
  settings: [
    { key: "fitGenres", type: "chips", label: "Genres recherchés", default: [],
      options: (data) => topGenres(data.stories).map((g) => [g, g]),
      help: "Cochez un ou plusieurs genres. Aucun coché = tous les genres." },
    { key: "fitFormat", type: "select", label: "Format visé", default: "all",
      options: [["all", "Tous les formats"], ["Book", "Livres (série ou film en prises de vues réelles)"],
                ["Webtoon", "Webtoons (animation ou série)"], ["Manga", "Mangas (animation)"],
                ["Manhua", "Manhua (animation)"], ["Novel", "Light novels (animation)"],
                ["Anime", "Anime (remake en prises de vues réelles)"], ["Series", "Séries étrangères (remake)"],
                ["Film", "Films étrangers (remake)"]] },
    { key: "fitPoints", type: "range", min: 0, max: 30, step: 1, unit: " pts", default: 10, label: "Bonus" },
  ],
  points(story, s) {
    if (s.fitFormat !== "all" && story.format !== s.fitFormat) return null;
    const hit = s.fitGenres.length ? story.genres.filter((g) => s.fitGenres.includes(g)) : [];
    if (s.fitGenres.length && !hit.length) return null;
    if (!s.fitGenres.length && s.fitFormat === "all") return null;   // nothing chosen yet
    return { points: s.fitPoints, reason: hit.length ? `Genre recherché : ${hit.join(", ")}` : "Format recherché" };
  },
};

function topGenres(stories) {
  const n = new Map();
  for (const st of stories) for (const g of st.genres) n.set(g, (n.get(g) || 0) + 1);
  return [...n.entries()].sort((a, b) => b[1] - a[1]).slice(0, 18).map(([g]) => g);
}
