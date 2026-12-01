// Extension: series potential. A long saga can feed several seasons.
// Data: Wikidata (books that belong to a series, and how many volumes) and MangaUpdates (chapters).
export default {
  id: "prime-sagas",
  label: "Prime aux sagas",
  icon: "layers",
  description: "Des points pour les sagas : livres d'une série de plusieurs tomes, webtoons avec beaucoup de chapitres. De quoi nourrir plusieurs saisons.",
  enabled: false,
  settings: [
    { key: "sagaBooks", type: "select", label: "Livres : série d'au moins", default: 3,
      options: [[2, "2 tomes"], [3, "3 tomes"], [5, "5 tomes"]] },
    { key: "sagaChapters", type: "select", label: "BD et light novels : au moins", default: 100,
      options: [[50, "50 chapitres"], [100, "100 chapitres"], [200, "200 chapitres"]] },
    { key: "sagaPoints", type: "range", min: 0, max: 20, step: 1, unit: " pts", default: 6, label: "Bonus" },
  ],
  points(story, s) {
    const x = story.x || {};
    if (story.format === "Book" && (x.wdSeriesParts || 0) >= s.sagaBooks) {
      return { points: s.sagaPoints, reason: `Série de ${x.wdSeriesParts} tomes${x.wdSeries ? ` (${x.wdSeries})` : ""}` };
    }
    if (story.format !== "Book" && (x.muChapters || 0) >= s.sagaChapters) {
      return { points: s.sagaPoints, reason: `${x.muChapters} chapitres${x.muCompleted ? ", série terminée" : ""}` };
    }
    return null;
  },
};
