// Extension: international reach. A story already translated or licensed abroad travels well.
// Data: Open Library (languages of the editions of a book), MangaUpdates (foreign publishers).
export default {
  id: "potentiel-international",
  label: "Potentiel international",
  icon: "globe",
  description: "Des points pour les histoires déjà traduites (livres) ou publiées hors de leur pays d'origine (webtoons).",
  enabled: false,
  settings: [
    { key: "intlLanguages", type: "select", label: "Livres : traduits en au moins", default: 3,
      options: [[2, "2 langues"], [3, "3 langues"], [5, "5 langues"], [10, "10 langues"]] },
    { key: "intlPublishers", type: "select", label: "BD et light novels : au moins", default: 2,
      options: [[1, "1 éditeur étranger"], [2, "2 éditeurs étrangers"], [4, "4 éditeurs étrangers"]] },
    { key: "intlPoints", type: "range", min: 0, max: 20, step: 1, unit: " pts", default: 5, label: "Bonus" },
  ],
  points(story, s) {
    const x = story.x || {};
    if (story.format === "Book" && (x.olLanguages || 0) >= s.intlLanguages) {
      return { points: s.intlPoints, reason: `Éditions en ${x.olLanguages} langues` };
    }
    if (story.format !== "Book" && (x.muForeignPublishers || 0) >= s.intlPublishers) {
      return { points: s.intlPoints, reason: `${x.muForeignPublishers} éditeurs hors du pays d'origine` };
    }
    return null;
  },
};
