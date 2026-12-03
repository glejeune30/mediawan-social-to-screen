// Story Radar — configuration.
// Everything that can be tuned lives here: statuses, default settings, the settings form
// (generated from SETTINGS_SCHEMA), presets and navigation. To add an option, see web/README.md.
// New ideas can also live in their own file: see js/extensions/.
import { EXTENSIONS, extKey } from "./extensions/index.js";

export const PALETTE = {
  ink: "#1F1A2E", plum: "#5B3F8C", plum2: "#8E74C2", coral: "#FF5A4E",
  lilac: "#F1EEF7", line: "#E7E3EF", muted: "#6B6680", soft: "#B7AFCB",
};

export const STATUSES = [
  { id: "Act now", label: "Agir maintenant", color: "#FF5A4E", text: "#FFFFFF",
    help: "Forte croissance alors que le grand public l'ignore encore : contacter l'ayant droit." },
  { id: "Prepare", label: "Préparer", color: "#5B3F8C", text: "#FFFFFF",
    help: "Elle accélère : la lire et vérifier qui détient les droits." },
  { id: "Watch", label: "Surveiller", color: "#B7AFCB", text: "#1F1A2E",
    help: "Premier buzz : la garder sur la liste." },
  { id: "Already adapted", label: "Déjà adaptée", color: "#DAD6E2", text: "#6B6680",
    help: "Une adaptation est déjà listée : les droits sont probablement pris." },
];
export const STATUS = Object.fromEntries(STATUSES.map((s) => [s.id, s]));

export const FORMATS = { Book: "Livre", Webtoon: "Webtoon", Manga: "Manga", Manhua: "Manhua", Novel: "Light novel",
  Anime: "Anime", Series: "Série", Film: "Film" };
// plural used in the reasons ("top 3 % des webtoons suivis") and the setting that shows each format
export const FORMAT_KIND = { Book: "livres", Webtoon: "webtoons", Manga: "mangas", Manhua: "manhua", Novel: "light novels",
  Anime: "anime", Series: "séries", Film: "films" };
// "a big community" (priority alerts): the median AniList fans of the large test bench's stories over
// its last 12 months, as in src/radar/watchlist.py. Light novels and books were not tested.
export const PRIORITY_FANS = { Manga: 11600, Webtoon: 12100, Manhua: 4300 };
export const SHOW_KEY = { Book: "showBooks", Webtoon: "showWebtoons", Manga: "showMangas", Manhua: "showManhua",
  Novel: "showNovels", Anime: "showAnime", Series: "showSeries", Film: "showFilms" };
// works already on screen, watched for their remake rights (src/radar/sources/screen.py). Series and
// films have no fans: their "fans" are their views at home (Wikipedia in their language), added up.
export const SCREEN = new Set(["Anime", "Series", "Film"]);
export const HOME_VIEWS = new Set(["Series", "Film"]);
export const LANG_FR = { ko: "coréen", ja: "japonais", es: "espagnol", it: "italien", de: "allemand", tr: "turc",
  da: "danois", sv: "suédois", no: "norvégien", nl: "néerlandais", pl: "polonais", he: "hébreu",
  pt: "portugais", zh: "chinois" };
/** Label of the comics part of the radar (everything AniList follows but anime), from the formats present. */
export const comicsLabel = (rows) => {
  const f = new Set(rows.map((r) => r.format));
  if (f.has("Novel")) return "BD ET LIGHT NOVELS";
  if (f.has("Manga") || f.has("Manhua")) return "WEBTOONS · MANGAS";
  return "WEBTOONS";
};
/** The radar's sectors, as angles from 12 o'clock, clockwise: comics and novels, works already on
 *  screen, books. Without anime, series or film: the two halves as before. With them, each sector
 *  gets room in proportion to the square root of its number of stories. */
export function radarSectors(rows) {
  const groups = [
    { id: "comics", label: comicsLabel(rows), test: (f) => f !== "Book" && !SCREEN.has(f) },
    { id: "screen", label: "ANIME · SÉRIES · FILMS", test: (f) => SCREEN.has(f) },
    { id: "books", label: "LIVRES", test: (f) => f === "Book" },
  ].map((g) => ({ ...g, n: rows.filter((r) => g.test(r.format)).length }));
  if (!groups[1].n) {
    return [{ ...groups[0], from: 14, span: 152 }, { ...groups[2], from: 194, span: 152 }];
  }
  const present = groups.filter((g) => g.n > 0);
  const gap = 14, free = 360 - gap * present.length;
  const w = present.map((g) => Math.sqrt(g.n)), total = w.reduce((a, b) => a + b, 0);
  let at = gap / 2;
  return present.map((g, i) => {
    const s = { ...g, from: at, span: (free * w[i]) / total };
    at += s.span + gap;
    return s;
  });
}
/** Angle (degrees from 12 o'clock) of a story on the radar: its sector, at a stable place in it. */
export const radarAngle = (sectors, r, t) => {
  const s = sectors.find((x) => x.test(r.format)) || sectors[0];
  return s.from + t * s.span;
};

// Default settings = the rules presented to the jury (same results as the Python pipeline).
export const CORE_DEFAULTS = {
  wAccel: 60, wUnaware: 25, wSpread: 15,
  accelGrowthShare: 70,
  actNowPct: 90, preparePct: 60,
  unawareMaxViews: 6000,
  actNowNeedsSpread: false,
  // AniList stories (large test bench): flag the "Act now" alerts with a big community as priority;
  // options, off by default: a lasting acceleration, or "Act now" for big communities only
  priorityBig: true, sustainMonths: 0, bigOnly: false,
  spreadGrowthPct: 25, spreadPageAgeMonths: 12,
  showBooks: true, showWebtoons: true, showMangas: true, showManhua: true, showNovels: true,
  showAnime: true, showSeries: true, showFilms: true, hideAdapted: true,
  minFans: 0, minReaders: 0,
  radarSweep: true, theme: "control", radarView: "3d",
  // buying window: above these sizes a story is already well known, its rights likely expensive
  windowFans: 50000, windowReaders: 1000, windowViews: 30000,
};

// The buying window: a landmark for the team, not a prediction (it does not change the score).
export const WINDOWS = [
  { id: "open", label: "Fenêtre ouverte", color: "#2E9E6A", text: "#FFFFFF",
    help: "Elle accélère et le grand public ne la connaît pas encore : le moment où les droits coûtent le moins." },
  { id: "closing", label: "Se referme", color: "#E9A23B", text: "#1F1A2E",
    help: "Elle accélère et commence à se faire connaître : les droits vont devenir plus chers." },
  { id: "check", label: "Contrat signalé ?", color: "#FF5A4E", text: "#FFFFFF",
    help: "La presse professionnelle la cite avec des mots de contrat : vérifier avant d'aller plus loin." },
  { id: "late", label: "Déjà connue", color: "#8E74C2", text: "#FFFFFF",
    help: "Communauté ou notoriété déjà grandes : droits probablement chers, ou déjà discutés." },
  { id: "early", label: "Trop tôt", color: "#DAD6E2", text: "#6B6680",
    help: "Pas encore d'accélération nette : à garder à l'œil." },
  { id: "unchecked", label: "Notoriété à vérifier", color: "#B7AFCB", text: "#1F1A2E",
    help: "Elle accélère, mais Wikipedia n'a pas répondu à nos recherches cette semaine : sa notoriété sera vérifiée à la prochaine collecte." },
  { id: "closed", label: "Fermée", color: "#DAD6E2", text: "#6B6680",
    help: "Une adaptation existe déjà ou est annoncée." },
];
export const WINDOW = Object.fromEntries(WINDOWS.map((w) => [w.id, w]));

// ... plus, for each extension, its on/off switch ("ext_<id>") and the defaults of its own settings.
export const DEFAULT_SETTINGS = {
  ...CORE_DEFAULTS,
  ...Object.fromEntries(EXTENSIONS.flatMap((e) => [
    [extKey(e), Boolean(e.enabled)],
    ...(e.settings || []).map((f) => [f.key, f.default]),
  ])),
};

// The settings page is generated from this list. One entry = one control.
// type: "range" | "toggle" | "select" ; group: title of the card it appears in.
export const SETTINGS_SCHEMA = [
  { group: "Pondération du score", key: "wAccel", type: "range", min: 0, max: 100, step: 5, unit: "%",
    label: "Accélération dans la communauté", help: "Le buzz accélère-t-il ?" },
  { group: "Pondération du score", key: "wUnaware", type: "range", min: 0, max: 100, step: 5, unit: "%",
    label: "Méconnaissance du grand public", help: "Le grand public l'ignore-t-il encore ?" },
  { group: "Pondération du score", key: "wSpread", type: "range", min: 0, max: 100, step: 5, unit: "%",
    label: "Diffusion", help: "L'histoire se propage-t-elle ?" },

  { group: "Accélération", key: "accelGrowthShare", type: "range", min: 0, max: 100, step: 5, unit: "%",
    label: "Part de la croissance", help: "Le reste vient du volume d'activité actuel. Webtoons, mangas, manhua et light novels : fans sur 90 jours. Livres : activité des dernières 24 h comparée à la semaine d'avant." },

  { group: "Seuils des statuts", key: "actNowPct", type: "range", min: 50, max: 99, step: 1, unit: "e centile",
    label: "« Agir maintenant » à partir du", help: "90 = les 10 % qui accélèrent le plus dans leur format." },
  { group: "Seuils des statuts", key: "preparePct", type: "range", min: 10, max: 95, step: 1, unit: "e centile",
    label: "« Préparer » à partir du", help: "60 = les 40 % qui accélèrent le plus." },
  { group: "Seuils des statuts", key: "unawareMaxViews", type: "select", label: "Le grand public l'ignore si moins de",
    options: [[1000, "1 000 vues / mois"], [3000, "3 000 vues / mois"], [6000, "6 000 vues / mois"],
              [10000, "10 000 vues / mois"], [30000, "30 000 vues / mois"]],
    help: "Sur Wikipedia en anglais. Pas de page = inconnue du grand public." },
  { group: "Seuils des statuts", key: "actNowNeedsSpread", type: "toggle",
    label: "Double confirmation pour « Agir maintenant »",
    help: "La page Wikipedia doit aussi être nouvelle ou en hausse, sinon l'histoire reste en « Préparer ». Testé sur le banc : fait rater la plupart des adaptations, à garder éteint." },
  { group: "Seuils des statuts", key: "priorityBig", type: "toggle",
    label: "Signaler les alertes prioritaires",
    help: "« Agir maintenant » avec déjà une grande communauté pour son format : plus de fans que la moitié des BD du grand banc (11 600 pour un manga, 12 100 pour un webtoon, 4 300 pour un manhua). Sur ce banc de 467 histoires : 1,4 fois mieux que le hasard dans chaque format, la seule variante sûre de faire mieux. Pas testé sur les livres ni les light novels." },
  { group: "Seuils des statuts", key: "bigOnly", type: "toggle",
    label: "« Agir maintenant » seulement pour les grandes communautés",
    help: "Ne garde que les alertes prioritaires. Sur le grand banc : plus précis, mais voit 25 adaptations sur 113 au lieu de 76, et un peu plus tard (droits plus chers)." },
  { group: "Seuils des statuts", key: "sustainMonths", type: "select",
    label: "BD et light novels : exiger une accélération qui dure",
    options: [[0, "non, le mois en cours suffit (conseillé)"], [2, "au moins 2 mois sur 4"],
              [3, "au moins 3 mois sur 4"], [4, "les 4 derniers mois"]],
    help: "Parmi les 10 % de son format qui gagnent le plus de fans, plusieurs mois sur les 4 derniers. Testé sur le grand banc (3 mois sur 4) : pas de gain net une fois chaque format comparé à son propre hasard." },

  { group: "Diffusion", key: "spreadGrowthPct", type: "range", min: 0, max: 200, step: 5, unit: "%",
    label: "Hausse des vues Wikipedia", help: "Moyenne des 3 derniers mois comparée aux 6 mois d'avant." },
  { group: "Diffusion", key: "spreadPageAgeMonths", type: "range", min: 0, max: 36, step: 1, unit: " mois",
    label: "Ou page Wikipedia créée depuis moins de", help: "Une page récente = l'histoire commence à se faire connaître." },
  { group: "Périmètre", key: "showBooks", type: "toggle", label: "Livres (Open Library)" },
  { group: "Périmètre", key: "showWebtoons", type: "toggle", label: "Webtoons (AniList)" },
  { group: "Périmètre", key: "showMangas", type: "toggle", label: "Mangas (AniList)" },
  { group: "Périmètre", key: "showManhua", type: "toggle", label: "Manhua, BD chinoises (AniList)" },
  { group: "Périmètre", key: "showNovels", type: "toggle", label: "Light novels (AniList)",
    help: "Romans japonais illustrés, souvent l'origine des mangas et des animes. AniList ne liste presque pas de romans web coréens ou chinois." },
  { group: "Périmètre", key: "showAnime", type: "toggle", label: "Anime (AniList)",
    help: "Séries et films d'animation, suivis pour leurs droits de remake en prises de vues réelles." },
  { group: "Périmètre", key: "showSeries", type: "toggle", label: "Séries étrangères (Wikidata, Wikipedia)",
    help: "Séries en prises de vues réelles sorties depuis moins de 2 ans (Corée, Japon, Espagne, Italie, Allemagne, Turquie, pays nordiques…), parmi les pages les plus lues de leur Wikipedia : droits de remake." },
  { group: "Périmètre", key: "showFilms", type: "toggle", label: "Films étrangers (Wikidata, Wikipedia)",
    help: "Même chose pour les films. Leur audience « chez eux » = les vues de leur page Wikipedia dans leur langue." },
  { group: "Périmètre", key: "hideAdapted", type: "toggle", label: "Masquer les histoires déjà adaptées" },
  { group: "Périmètre", key: "minFans", type: "select", label: "Histoires suivies sur AniList : au moins",
    options: [[0, "tous"], [1000, "1 000 fans"], [5000, "5 000 fans"], [20000, "20 000 fans"]] },
  { group: "Périmètre", key: "minReaders", type: "select", label: "Livres : au moins",
    options: [[0, "tous"], [20, "20 lecteurs"], [100, "100 lecteurs"], [500, "500 lecteurs"]] },

  { group: "Fenêtre d'achat", key: "windowFans", type: "select", label: "Histoire AniList déjà connue à partir de",
    options: [[20000, "20 000 fans"], [50000, "50 000 fans"], [100000, "100 000 fans"]],
    help: "Sur AniList. 50 000 = les 10 % les plus suivis cette semaine." },
  { group: "Fenêtre d'achat", key: "windowReaders", type: "select", label: "Livre déjà connu à partir de",
    options: [[500, "500 « à lire »"], [1000, "1 000 « à lire »"], [5000, "5 000 « à lire »"]],
    help: "Sur Open Library. 1 000 = environ les 10 % les plus attendus." },
  { group: "Fenêtre d'achat", key: "windowViews", type: "select", label: "Grand public à partir de",
    options: [[10000, "10 000 vues / mois"], [30000, "30 000 vues / mois"], [100000, "100 000 vues / mois"]],
    help: "Vues Wikipedia en anglais. La fenêtre est un repère pour l'équipe : elle ne change pas le score." },

  { group: "Affichage", key: "theme", type: "select", label: "Thème",
    options: [["control", "Salle de contrôle (sombre)"], ["light", "Clair"]] },
  { group: "Affichage", key: "radarSweep", type: "toggle", label: "Animation du radar",
    help: "Balayage, rotation lente du radar 3D et pulsation des alertes." },
];

// A preset changes the core rules only (extensions keep their state). Missing keys = CORE_DEFAULTS.
export const PRESETS = [
  { id: "balanced", label: "Équilibré", icon: "scale",
    desc: "Les réglages présentés au jury.", values: {} },
  { id: "hunter", label: "Chasseur de pépites", icon: "sparkle",
    desc: "Privilégie les histoires que personne ne connaît encore.",
    values: { wAccel: 50, wUnaware: 40, wSpread: 10, actNowPct: 85, unawareMaxViews: 3000,
              actNowNeedsSpread: false } },
  { id: "prudent", label: "Prudent", icon: "shield",
    desc: "Moins d'alertes : seulement les 5 % qui accélèrent le plus dans leur format.",
    values: { wAccel: 55, wUnaware: 20, wSpread: 25, actNowPct: 95, preparePct: 75,
              actNowNeedsSpread: false } },
];

// The team's follow-up board: the stages a story goes through, and what we know of its rights.
export const STAGES = [
  { id: "spotted", label: "Repérée", help: "À lire en priorité." },
  { id: "read", label: "Lue", help: "Lue par l'équipe, avis rédigé." },
  { id: "rights", label: "Droits vérifiés", help: "Ayant droit identifié, disponibilité connue." },
  { id: "proposed", label: "Proposée", help: "Présentée à une équipe de développement." },
  { id: "dropped", label: "Écartée", help: "Avec la raison, pour ne pas y revenir." },
];
export const RIGHTS = [
  { id: "unknown", label: "Droits inconnus", color: "#B7AFCB", text: "#1F1A2E" },
  { id: "free", label: "Droits libres", color: "#2E9E6A", text: "#FFFFFF" },
  { id: "talks", label: "En discussion", color: "#E9A23B", text: "#1F1A2E" },
  { id: "optioned", label: "Déjà optionnés", color: "#FF5A4E", text: "#FFFFFF" },
];

export const NAV = [
  { id: "radar", label: "Radar", icon: "radar" },
  { id: "liste", label: "Liste", icon: "list" },
  { id: "suivi", label: "Suivi", icon: "kanban" },
  { id: "semaine", label: "La semaine", icon: "news" },
  { id: "tests", label: "Tests", icon: "chart" },
  { id: "methode", label: "Méthode", icon: "book" },
  { id: "reglages", label: "Réglages", icon: "sliders" },
];

export const SOURCES = [
  ["AniList", "Fans de webtoons, mangas, manhua, light novels et anime (communauté)", "API publique, sans clé", "live"],
  ["Open Library", "Lecteurs de livres (communauté)", "API publique, sans clé", "live"],
  ["Wikipedia", "Notoriété auprès du grand public", "API officielle, sans clé", "live"],
  ["Wikipedia dans la langue d'origine", "Audience des séries et films étrangers chez eux (coréen, japonais, espagnol, italien…) et leur place dans les 1 000 pages les plus lues", "API officielle, sans clé", "live"],
  ["Google Trends", "Recherches du grand public (test sur le passé)", "Client non officiel", "live"],
  ["Wikidata", "Films et séries tirés d'une histoire ou refaits (remakes), séries et films étrangers récents, séries de livres, éditeurs, genres adaptés chaque année", "API officielle, sans clé", "live"],
  ["MangaUpdates", "Éditeurs d'origine et étrangers, chapitres, série terminée (webtoons, mangas, manhua, light novels)", "API officielle, sans clé", "live"],
  ["Open Library (éditions)", "Langues de traduction (livres)", "API publique, sans clé", "live"],
  ["Presse professionnelle", "Annonces de contrats : Deadline, Variety, Hollywood Reporter, Anime News Network", "Flux RSS publics, archivés à chaque collecte", "live"],
  ["TMDB", "Genres qui marchent à l'écran, adaptations existantes", "API officielle, clé gratuite", "planned"],
  ["YouTube", "BookTube et critiques de webtoons", "API officielle, clé gratuite", "ready"],
  ["Reddit", "Communautés de fans", "API officielle, clé gratuite", "ready"],
  ["NYT Best Sellers", "Vérité terrain pour les livres", "API officielle, clé gratuite", "ready"],
  ["Classements Webtoon et Wattpad", "Nouvelles entrées, fortes progressions", "Classements publics", "planned"],
];

// Partner logo shown in the sidebar: first file found is used, otherwise the name in letters.
// The folder is not in the public repository (see web/README.md).
export const PARTNER_LOGOS = ["assets/partners/mediawan.png", "assets/partners/mediawan.svg"];
