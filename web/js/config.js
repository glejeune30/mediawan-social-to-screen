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

export const FORMATS = { Book: "Livre", Webtoon: "Webtoon", Manga: "Manga" };

// Default settings = the rules presented to the jury (same results as the Python pipeline).
export const CORE_DEFAULTS = {
  wAccel: 60, wUnaware: 25, wSpread: 15,
  accelGrowthShare: 70,
  actNowPct: 90, preparePct: 60,
  unawareMaxViews: 6000,
  actNowNeedsSpread: false,
  spreadGrowthPct: 25, spreadPageAgeMonths: 12,
  showBooks: true, showWebtoons: true, showMangas: true, hideAdapted: true,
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
    label: "Part de la croissance", help: "Le reste vient du volume d'activité actuel. Webtoons et mangas : fans sur 90 jours. Livres : activité des dernières 24 h comparée à la semaine d'avant." },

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

  { group: "Diffusion", key: "spreadGrowthPct", type: "range", min: 0, max: 200, step: 5, unit: "%",
    label: "Hausse des vues Wikipedia", help: "Moyenne des 3 derniers mois comparée aux 6 mois d'avant." },
  { group: "Diffusion", key: "spreadPageAgeMonths", type: "range", min: 0, max: 36, step: 1, unit: " mois",
    label: "Ou page Wikipedia créée depuis moins de", help: "Une page récente = l'histoire commence à se faire connaître." },
  { group: "Périmètre", key: "showBooks", type: "toggle", label: "Livres (Open Library)" },
  { group: "Périmètre", key: "showWebtoons", type: "toggle", label: "Webtoons (AniList)" },
  { group: "Périmètre", key: "showMangas", type: "toggle", label: "Mangas (AniList)" },
  { group: "Périmètre", key: "hideAdapted", type: "toggle", label: "Masquer les histoires déjà adaptées" },
  { group: "Périmètre", key: "minFans", type: "select", label: "Webtoons et mangas : au moins",
    options: [[0, "tous"], [1000, "1 000 fans"], [5000, "5 000 fans"], [20000, "20 000 fans"]] },
  { group: "Périmètre", key: "minReaders", type: "select", label: "Livres : au moins",
    options: [[0, "tous"], [20, "20 lecteurs"], [100, "100 lecteurs"], [500, "500 lecteurs"]] },

  { group: "Fenêtre d'achat", key: "windowFans", type: "select", label: "Webtoon déjà connu à partir de",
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
  ["AniList", "Fans de webtoons et de mangas (communauté)", "API publique, sans clé", "live"],
  ["Open Library", "Lecteurs de livres (communauté)", "API publique, sans clé", "live"],
  ["Wikipedia", "Notoriété auprès du grand public", "API officielle, sans clé", "live"],
  ["Google Trends", "Recherches du grand public (test sur le passé)", "Client non officiel", "live"],
  ["Wikidata", "Films et séries tirés d'une histoire, séries de livres, éditeurs, genres adaptés chaque année", "API officielle, sans clé", "live"],
  ["MangaUpdates", "Éditeurs d'origine et étrangers, chapitres, série terminée (webtoons, mangas)", "API officielle, sans clé", "live"],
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
