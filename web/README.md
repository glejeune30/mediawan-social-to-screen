# Story Radar : l'interface web

L'interface du radar, en HTML, CSS et JavaScript, sans framework et sans compilation. Elle remplace
le prototype Streamlit (`app/streamlit_app.py`, gardé pour mémoire).

## La lancer

- **Windows** : double-cliquer sur `lancer_app.bat` à la racine du projet. L'interface s'ouvre sur
  http://localhost:8600.
- **À la main** : `python server.py` depuis la racine, puis ouvrir http://localhost:8600.

Le serveur (`server.py`) n'utilise que la bibliothèque standard de Python. Il sert les fichiers de
`web/` et fait tourner la collecte quand on clique sur « Rafraîchir les données » (environ
25 minutes : AniList, Open Library, Wikipedia, enrichissement, puis recalcul de `web/data/radar.json`).

Il faut passer par le serveur : un navigateur refuse d'ouvrir ces fichiers en double-cliquant
sur `index.html`.

**Anime, séries et films** (depuis le 2 décembre) : le radar suit aussi des œuvres déjà à l'écran,
pour leurs droits de remake. Elles ont leur secteur sur le radar (« ANIME · SÉRIES · FILMS »), leurs
cases dans les réglages (Périmètre) et une fiche adaptée : audience chez elles (vues de leur page
Wikipedia dans leur langue, cumulées) pour les séries et films, producteur ou studio à contacter,
œuvre d'origine. `SCREEN` et `HOME_VIEWS` dans `js/config.js` disent quels formats sont concernés.

**Pour l'envoyer à quelqu'un** : `python scripts/export_web_standalone.py` assemble toute
l'interface, ses données, les résumés et les logos dans un seul fichier,
`exports/story_radar_interface.html`, qui s'ouvre d'un double-clic sans serveur (pas de bouton
« Rafraîchir », suivi gardé dans le navigateur). Il contient le logo de Mediawan et des résumés
d'éditeurs : à partager dans l'équipe, pas à publier (il n'est pas sur GitHub). Le fichier est
écrit tout en ASCII (chaque accent sous forme de code, `&#xE9;` ou `é`) : un envoi par mail
l'avait reconverti en Latin-1 et tous les accents s'affichaient en « � ».

## Comment c'est rangé

```
web/
  index.html              la coquille : barre latérale, barre du haut, zone des pages, fiche
  css/app.css             tout le design (couleurs, cartes, radar, fiche, réglages, téléphone)
  assets/logo.svg         le logo Story Radar
  assets/partners/        le logo officiel de Mediawan (non versionné, voir plus bas)
  data/radar.json         les données de la semaine (fabriqué par scripts/export_web_data.py)
  js/
    config.js             statuts, réglages par défaut, formulaire des réglages, profils, menu
    scoring.js            le calcul du score et du statut (le même qu'en Python)
    store.js              l'état de l'appli : données, réglages (gardés dans le navigateur), filtres
    charts.js             les graphiques en SVG (radar, carte, courbes, frise des tests)
    radar3d.js            le radar en 3D (canvas) : une balise par histoire, on le fait tourner à la souris
    ui.js                 petits outils : icônes, pastilles de statut, couvertures, formats
    main.js               démarrage, menu, navigation entre les pages
    views/                une page = un fichier (radar, list, suivi, tests, method, settings, drawer)
    extensions/           vos idées, une par fichier (voir plus bas)
```

Le navigateur recalcule les scores lui-même : chaque réglage change le résultat tout de suite.
Avec les réglages de référence, il retrouve exactement les résultats du pipeline Python
(`src/radar/watchlist.py`) : mêmes scores et mêmes statuts pour les 231 histoires.

## Ajouter une idée : les extensions

C'est le plus simple. Une extension = un fichier dans `js/extensions/`. Elle apparaît toute seule
dans **Réglages > Extensions**, avec un interrupteur et ses propres réglages.

1. Copier un exemple, par exemple `bonus-genre.js`, sous un nouveau nom.
2. Changer `id` (unique, sans espace), `label`, `description`, et ce qu'elle fait.
3. L'ajouter à la liste dans `js/extensions/index.js`.

```js
// js/extensions/mon-idee.js
export default {
  id: "mon-idee",
  label: "Mon idée",
  icon: "sparkle",                 // une icône de ui.js : sparkle, clock, users, shield, book...
  description: "Ce que fait l'extension, en une phrase.",
  enabled: false,                  // allumée ou éteinte par défaut
  settings: [                      // ses réglages (même format que SETTINGS_SCHEMA, plus `default`)
    { key: "monIdeePoints", type: "range", min: 0, max: 20, step: 1, unit: " pts", default: 5,
      label: "Bonus", help: "Une phrase d'aide sous le réglage." },
  ],
  // Ajouter (ou retirer) des points à une histoire : renvoyer { points, reason } ou null.
  points(story, s) {
    if (story.format !== "Webtoon") return null;
    return { points: s.monIdeePoints, reason: "Les webtoons nous intéressent en priorité" };
  },
  // Masquer une histoire du radar : renvoyer false.
  keep(story, s) {
    return true;
  },
};
```

Les deux fonctions sont facultatives. Les points s'ajoutent au score (qui reste entre 0 et 100)
et s'affichent dans la fiche de l'histoire, avec la raison. Le **statut**, lui, ne change pas :
il dépend des règles du radar (accélération, notoriété). Une extension qui plante est ignorée et
signalée dans la console du navigateur ; elle ne casse pas le radar.

Six extensions sont fournies, éteintes par défaut :

| Fichier | Ce qu'il fait |
|---|---|
| `adequation-catalogue.js` | des points pour les genres cochés et le format que Mediawan cherche |
| `prime-sagas.js` | des points pour les sagas : livres d'une série de plusieurs tomes, webtoons très longs |
| `potentiel-international.js` | des points pour les livres traduits et les webtoons publiés à l'étranger |
| `bonus-genre.js` | des points pour un genre précis |
| `parution-recente.js` | masque les histoires publiées avant une année donnée |
| `base-de-fans.js` | des points aux histoires dont la communauté est déjà large |

Un réglage peut aussi être une liste de choix : `type: "chips"` (voir `adequation-catalogue.js`).

### Ce qu'on sait d'une histoire (`story`)

| Champ | Contenu |
|---|---|
| `title`, `author`, `year`, `genres` | titre, auteur, année de première publication, genres (liste) |
| `format` | `"Book"` ou `"Webtoon"` |
| `adapted`, `adaptation` | déjà adaptée ? et laquelle |
| `s.growth90d`, `s.fansNow` | webtoons : croissance des fans AniList sur 90 jours, fans aujourd'hui |
| `s.last24h`, `s.prevDaysAvg` | livres : ajouts Open Library sur 24 h, moyenne par jour la semaine d'avant |
| `s.readers`, `s.wantToRead` | livres : lecteurs et « à lire » sur Open Library |
| `s.wikiViews`, `s.wikiMomentum`, `s.wikiAgeMonths` | Wikipedia : vues le mois dernier, hausse, âge de la page (vide = pas de page) |
| `accel`, `unaware`, `spreading` | les trois notes du radar, entre 0 et 1 |
| `baseScore`, `status` | le score avant extensions, le statut |
| `x.wdAdaptations` | films, séries ou animes tirés de l'histoire selon Wikidata |
| `x.wdSeries`, `x.wdSeriesParts` | la série dont le livre fait partie, et son nombre de tomes |
| `x.muLicensedEn`, `x.muEnPublishers`, `x.muForeignPublishers` | webtoons : licence en anglais, éditeurs étrangers (MangaUpdates) |
| `x.muChapters`, `x.muCompleted` | webtoons : nombre de chapitres, série terminée |
| `x.olLanguages`, `x.olEditions` | livres : langues et nombre d'éditions (Open Library) |
| `x.press` | articles de la presse professionnelle qui citent l'histoire avec des mots de contrat |
| `history` | statut et score à chaque collecte archivée |

Pour une donnée qui n'existe pas encore (par exemple les vues YouTube), il faut l'ajouter à
l'export : voir « Ajouter une donnée ».

## Choisir et agir : jumeaux, contact, dossier, note de la semaine

- **Jumeaux** (`scripts/build_twins.py`) : pour chaque histoire, les deux adaptations du banc de test qui
  lui ressemblaient le plus au moment où le radar les aurait repérées (format, genres, âge depuis la
  parution, notoriété Wikipedia, courbe de fans AniList sur 2 ans), avec ce qui leur est arrivé et la
  source. Testés comme les règles (page Tests) : à peine mieux que le hasard, donc un moyen d'expliquer
  une histoire, pas une prédiction.
- **Contact et format** (`js/insights.js`) : l'éditeur d'origine (MangaUpdates, Wikidata, Open Library),
  les éditeurs qui ont déjà acheté les droits en anglais, un lien de recherche sur leurs droits, et un
  format d'écran conseillé (règle simple selon le format, les genres et la longueur).
- **Dossier** (`#/dossier/<id>`, bouton « Dossier » de la fiche) : une page à imprimer ou enregistrer en
  PDF pour un comité. **La semaine** (menu) : les 5 histoires à regarder, choisies parmi les fenêtres
  d'achat ouvertes, puis les alertes prioritaires, puis les « Agir maintenant », puis le score.
- **Alertes confirmées** : une histoire « Agir maintenant » qui l'était déjà à la collecte précédente
  (pastille verte, filtre « Confirmées » dans la liste, journal de l'accueil).
- **Genres à l'écran** (`scripts/run_genres.py`, page Méthode) : combien de films et séries adaptés
  d'un livre, d'un manga ou d'un webtoon sont sortis ces 3 dernières années, par genre (Wikidata).
  Extension « Genres encore rares à l'écran ».
- **Grand banc de test** (`scripts/run_bench_large.py`, page Tests) : 467 mangas, webtoons et manhua
  choisis automatiquement, 8 règles fixées avant de récupérer les données. Le radar voit 76 adaptations
  sur 113 environ 30 mois avant l'annonce, mais trie à peine mieux que le hasard dans chaque format ;
  seule une accélération sur une communauté déjà grande fait mieux à coup sûr. D'où l'étiquette
  **★ prioritaire** sur ces alertes (réglage « Signaler les alertes prioritaires »), et deux options
  testées : « Agir maintenant » seulement pour les grandes communautés, accélération qui dure.
- **Mangas, manhua, light novels** : en plus des 100 webtoons et des livres, 60 mangas japonais, 40 manhua
  chinois et 40 light novels japonais en tendance sur AniList (romans illustrés, souvent l'origine des
  mangas et des animes). AniList ne liste presque pas de romans web coréens ou chinois : pour eux, il
  faudrait une autre source.
- Les **résumés** des histoires (AniList, Open Library) restent sur l'ordinateur qui a fait la collecte
  (`web/data/synopses.json`, non envoyé sur GitHub : ce sont des textes d'éditeurs et de fans).

## La collecte chaque matin

`collecte_quotidienne.bat` lance toute la chaîne (collecte, enrichissement, jumeaux, genres,
interface) et écrit un journal dans `%USERPROFILE%\.mediawan-radar\collecte.log`. Pour ménager
Wikipedia, qui refuse les rafales de requêtes, chaque histoire n'y est cherchée qu'une fois par
semaine (`data/raw/wikipedia_matches.csv`) ; si Wikipedia refuse, la dernière réponse connue est gardée. Pour qu'il tourne
tout seul chaque matin, créez une tâche Windows (une seule fois, dans PowerShell) :

```powershell
Register-ScheduledTask -TaskName "Story Radar - collecte" -Action (New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"`"$PWD\collecte_quotidienne.bat`"`"") -Trigger (New-ScheduledTaskTrigger -Daily -At 08:30) -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable)
```

(à lancer depuis le dossier du projet). Pour l'arrêter : `Unregister-ScheduledTask -TaskName "Story Radar - collecte"`.

## Les deux thèmes

« Salle de contrôle » (sombre, par défaut) et « Clair » : le bouton soleil / lune de la barre du
haut, ou Réglages › Affichage. Toutes les couleurs passent par des variables CSS au début de
`css/app.css` : le thème sombre ne fait que les redéfinir (`:root[data-theme="control"]`). Pour
ajouter une couleur, utilisez une variable, pas une valeur en dur.

## Le suivi de l'équipe

La page **Suivi** est un tableau en cinq colonnes : Repérée, Lue, Droits vérifiés, Proposée,
Écartée. Une histoire y entre avec le bouton **Suivre** de sa fiche. Dans la fiche, on règle son
étape, l'état de ses droits (inconnus, libres, en discussion, déjà optionnés), une note, et la
raison si on l'écarte. On peut aussi glisser les cartes d'une colonne à l'autre. Une carte signale
quand le statut du radar a changé depuis la dernière mise à jour.

Le suivi est enregistré par le serveur dans `data/team/suivi.json`, sur l'ordinateur qui le fait
tourner (sans serveur : dans le navigateur). Ce fichier n'est **pas** envoyé sur GitHub : les notes
sur les droits restent privées. Pour partager : **Exporter** sur la page Suivi, puis **Importer**
chez un collègue (pour chaque histoire, la mise à jour la plus récente est gardée).

La liste peut être exportée en tableur (bouton **Exporter en tableur**, s'ouvre dans Excel).

**Comparer** : le bouton de la fiche ajoute l'histoire à une comparaison (3 au plus) ; un bandeau
en bas de l'écran la rappelle, et la page Comparer les met côte à côte (score, accélération,
grand public, droits, potentiel, suivi).

**Fenêtre d'achat** : un repère pour l'équipe, calculé dans `scoring.js` (`buyingWindow`), qui ne
change pas le score. Fermée (déjà adaptée) › Contrat signalé ? (presse) › Déjà connue (grande
communauté ou plus de 30 000 vues Wikipedia par mois) › Trop tôt (pas d'accélération nette) ›
Fenêtre ouverte (elle accélère, le grand public l'ignore) › Se referme (elle commence à se faire
connaître). Les seuils se règlent dans Réglages › Fenêtre d'achat ; la liste peut ne montrer que
les fenêtres ouvertes.

## Les données de droits et de potentiel

`scripts/run_enrich.py` (lancé après chaque collecte) complète chaque histoire avec des sources
publiques, sans clé : Wikidata (adaptations existantes ou annoncées, séries de livres),
MangaUpdates (licences étrangères, chapitres des webtoons), Open Library (langues de traduction),
et les flux RSS de Deadline, Variety, The Hollywood Reporter et Anime News Network. Ces flux ne
gardent que les derniers articles : ils sont archivés à chaque collecte
(`data/raw/press_headlines.csv`), et la base d'annonces grandit au fil des semaines. Une adaptation
trouvée sur Wikidata fait passer l'histoire en « Déjà adaptée ».

## Ajouter un réglage au cœur du radar

1. Dans `js/config.js`, ajouter la valeur par défaut dans `CORE_DEFAULTS` et une ligne dans
   `SETTINGS_SCHEMA` (types : `range`, `toggle`, `select` ; `group` = la carte où il s'affiche).
2. L'utiliser dans `js/scoring.js` (le calcul) ou dans `inScope` (le périmètre).

Le formulaire de la page Réglages se construit tout seul à partir de `SETTINGS_SCHEMA`.

## Ajouter un profil

Dans `PRESETS` (`js/config.js`) : un nom, une icône, une phrase, et les valeurs qui changent
par rapport aux réglages de référence.

## Ajouter une page

1. Créer `js/views/ma-page.js` qui exporte `title` et `render(el, store, ctx)` (`el` = la zone de
   la page, `store.state` = données et réglages, `ctx.openStory(id)` ouvre une fiche).
2. L'importer dans `js/main.js` et l'ajouter à `VIEWS`, puis au menu (`NAV` dans `js/config.js`).

## Ajouter une donnée

Les données viennent de `scripts/export_web_data.py`, qui lit les fichiers du pipeline Python et
écrit `web/data/radar.json`. Pour un nouveau signal : l'ajouter dans la liste des champs de `s`
dans ce script, relancer `python scripts/export_web_data.py`, et il est disponible dans
`story.s` côté navigateur. `scripts/run_watchlist.py` relance l'export à chaque collecte.

## Le logo de Mediawan

L'interface affiche le logo officiel s'il se trouve dans `web/assets/partners/` (`mediawan.svg`
ou `mediawan.png`), sinon le nom en toutes lettres. Ce dossier n'est pas envoyé sur GitHub : le
dépôt est public, et un logo de marque n'a rien à y faire sans l'accord de Mediawan.

## Vérifier que le calcul suit toujours le Python

Dans la console du navigateur (F12), sur l'interface :

```js
const { scoreAll } = await import("/js/scoring.js");
const { DEFAULT_SETTINGS } = await import("/js/config.js");
const all = scoreAll(__radar.state.data.stories, { ...DEFAULT_SETTINGS, hideAdapted: false });
all.filter((r) => r.status !== r.py.status || r.score !== r.py.score).length   // doit afficher 0
```
