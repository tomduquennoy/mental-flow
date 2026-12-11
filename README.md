<<<<<<< HEAD
# Mental Flow

Journal d'humeur personnel, en Python.

- **Phase 1** : importer le tableur, calculer les chiffres du jour, produire un rapport avec graphiques, exporter.
- **Phase 2** : une appli (Streamlit) pour écrire tes notes au moment où tu le décides, les relire, les modifier,
  voir les graphiques, remplir le WHO-5 et choisir ce que tu suis. Elle s'utilise à la souris comme au doigt.

> **Mental Flow ne remplace pas un suivi par un professionnel.** Urgence : **15** ou **112**
> (**114** par SMS pour les personnes sourdes ou malentendantes). Idées suicidaires, pour soi ou un proche :
> **3114**, 24 h/24, gratuit. Besoin de parler : SOS Amitié **09 72 39 40 50**.
> Ces numéros s'affichent sur chaque écran de l'appli (bouton « Besoin d'aide ? » toujours visible), dans chaque
> rapport et après chaque commande (`settings/helplines.yaml`).

## Installer

Avec [uv](https://docs.astral.sh/uv/) (Python 3.11 ou plus) :

```bash
uv sync                  # crée .venv et installe les dépendances (versions figées dans uv.lock)
uv run mentalflow appli  # ouvre l'appli dans ton navigateur (Ctrl+C dans le terminal pour l'arrêter)
```

Sans uv : `python -m venv .venv`, activer l'environnement, puis `pip install -e .`.

## Utiliser

| Commande | Ce qu'elle fait |
|---|---|
| `mentalflow appli [--port 8501] [--sans-navigateur]` | Lance l'appli sur cet ordinateur (http://localhost:8501). |
| `mentalflow init` | Crée la base, rappelle ce que l'appli est et n'est pas, affiche les numéros d'aide. |
| `mentalflow importer mon-tableur.xlsx` | Importe l'onglet Saisies (une ligne par note) et l'onglet WHO-5. |
| `mentalflow rapport [--debut AAAA-MM-JJ] [--fin ...] [--ouvrir]` | Écrit `data/rapport.html` : graphiques, tableau des jours, numéros d'aide. |
| `mentalflow resume [--jours 14]` | Affiche les derniers jours dans le terminal. |
| `mentalflow exporter [--dossier data/export]` | CSV des notes (mêmes colonnes que le tableur), des jours et des WHO-5. |
| `mentalflow simuler [--jours 120] [--graine 42]` | Données fictives dans un compte à part « simulation ». |
| `mentalflow aide` | Numéros d'aide. |

Avec uv, préfixer par `uv run` (par exemple `uv run mentalflow rapport --ouvrir`).
Pour essayer sans tes données : `mentalflow simuler`, puis `mentalflow rapport --simulation --ouvrir`.
Les notes fictives ne se mélangent jamais aux tiennes.

Le rapport est une page autonome : il s'ouvre sans internet, sur ordinateur comme sur téléphone
(sur téléphone, la frise s'ouvre sur le dernier mois et les numéros d'aide sont des liens d'appel).

## L'appli (phase 2)

`uv run mentalflow appli` ouvre l'appli dans ton navigateur. Au premier lancement, un écran rappelle ce que
Mental Flow est, et n'est pas, montre les numéros d'aide et te fait choisir un niveau de suivi (Léger, Standard,
Approfondi). Tu peux aussi explorer d'abord avec des données fictives.

| Écran | Ce qu'il fait |
|---|---|
| Nouvelle note | Bonheur et énergie (de 0 à 10, aucun chiffre choisi à l'avance), tension, une phrase, jusqu'à 3 mots d'émotion avec leur intensité, la fiche TCC d'un gros changement d'humeur, les critères du jour. L'heure est celle de l'enregistrement ; « Maintenant » désactivé, tu décris un moment passé (marqué « écrite après coup » au-delà d'une heure). |
| Mes notes | Les notes jour par jour, à modifier ou supprimer (avec confirmation, et « Annuler la suppression »). |
| Tableau de bord | Les graphiques du rapport sur 30 jours, 3 mois, 6 mois ou tout, le tableau des jours, le rapport HTML à télécharger. |
| WHO-5 | Le questionnaire de l'OMS toutes les deux semaines, le score, l'écart avec le précédent, l'historique. |
| Importer, exporter | Import du tableur avec un aperçu avant de remplacer quoi que ce soit ; CSV (zip) et rapport à télécharger. |
| Réglages | Niveau de suivi, blocs de la saisie, critères du jour (et critères personnels), mode démo. |
| Besoin d'aide ? | Les numéros (touchables sur téléphone), à qui parler, ce que l'appli est et n'est pas. |

- **Messages sobres.** Juste après une note de bonheur de 2 ou moins, l'appli affiche un message calme avec les
  numéros d'aide (jamais d'alerte rouge, personne n'est prévenu). Le tableau de bord reprend les trois messages
  de la phase 1. Le texte de tes notes n'est jamais analysé.
- **Critères du jour.** Une valeur par jour : la dernière saisie compte. Les valeurs déjà notées ce jour-là sont
  pré-remplies, et une nouvelle note n'enregistre que celles que tu changes.
- **Mode démo.** Les données fictives vont dans le compte « simulation » ; tes notes ne sont ni montrées ni
  modifiées, et l'import est désactivé tant que le mode démo est actif.
- **Où tourne l'appli.** Sur ton ordinateur seulement (adresse `localhost`, aucun mot de passe). Pour l'ouvrir sur
  ton téléphone, il faudra l'héberger : c'est la phase 3. Les écrans sont déjà prévus pour un téléphone
  (vérifiés à 390 px de large) : le menu des pages s'ouvre alors avec le bouton en haut à gauche.
- **Limites connues.** Quelques libellés fournis par Streamlit restent en anglais (bouton « Upload » de l'import,
  noms des mois dans le calendrier). Les durées des niveaux de suivi sont des estimations, à vérifier à l'usage.

## Le tableur

`templates/mental-flow-modele-saisie-v2.xlsx` reste utilisable à côté de l'appli (par exemple pour reprendre ton
historique), et le bouton « Télécharger le modèle de tableur vide » de l'appli le fournit.
Une ligne par note, au moment où tu choisis de l'écrire : plusieurs dans la journée, une seule, ou aucune.
Les 33 noms de colonnes de l'onglet Saisies forment le contrat d'import : ne les renomme pas.

- Colonnes obligatoires : `date`, `heure`, `bonheur`, `energie`. Une ligne incomplète est ignorée et signalée.
- Une note écrite entre minuit et 4 h compte pour la veille (réglable : `day_cutoff_hour`).
- Une colonne ajoutée à droite devient un critère personnel (nombre, oui/non ou texte, deviné à l'import).
- Le tableur reste la source de vérité pour ses notes : un nouvel import remplace les notes du tableur importées
  la fois précédente. Les notes écrites dans l'appli ne sont jamais touchées par un import. Les notes du tableur
  ne se modifient pas dans l'appli (le prochain import effacerait la modification) : modifie le tableur.
  Un fichier sans aucune note valide ne modifie rien.
- `tools/build_template.py` régénère le modèle.

## Architecture

Même découpage que le projet naimrod : chaque module métier sépare son contrat (`domain/interfaces`),
ses modèles (`domain/models`), sa logique pure (`domain/engine`) et ses implémentations (`server_side`).

```
src/mentalflow/
├── shared/
│   ├── config/                 Config de base (YAML, JSON, dict) et AppConfig
│   └── domain/
│       ├── models/
│       │   ├── mood_model.py       ← classes métier : Entry, Criterion, EmotionTag, DaySummary, Who5Score...
│       │   └── columns_model.py    ← noms de colonnes : tableur (33 colonnes), WHO-5, exports CSV
│       └── engine/
│           ├── day_clock.py        jour concerné par une note (bascule à 4 h), fuseau horaire
│           ├── criterion_values.py valeurs des critères du jour : même codage dans l'appli et le tableur
│           └── criteria_keys.py    clé stable d'un critère personnel
├── storage/        stockage SQLAlchemy (SQLite ; Postgres/Supabase en phase 3)
├── importers/      import du tableur .xlsx, lecture tolérante des cellules
├── analysis/       chiffres du jour, critères du jour, WHO-5, moyenne glissante, repère personnel
├── prevention/     numéros d'aide, fraîcheur des numéros, messages sobres
├── plots/          graphiques Plotly et rapport HTML
├── exporters/      exports CSV (analyse par LLM en phase 6)
├── simulation/     données fictives AR(1), reproductibles
├── journal/        service applicatif : le seul point d'entrée des interfaces
├── user_side/
│   ├── cli.py          ligne de commande (typer), dont `mentalflow appli`
│   └── web/            appli Streamlit (phase 2)
│       ├── app.py          navigation, aide toujours visible, bandeau du mode démo, rappel en bas de page
│       ├── session.py      contexte de l'appli (construit une fois), compte affiché, mode démo
│       ├── components.py   éléments communs : échelles 0 à 10, numéros d'aide, messages, dates en français
│       ├── note_form.py    formulaire d'une note (création et modification)
│       └── views/          un fichier par écran (nouvelle_note, mes_notes, tableau_de_bord, who5, ...)
├── initializer.py      point de composition (AppContext, singleton) : seul endroit qui choisit les implémentations
└── main.py             point d'entrée de la commande mentalflow
```

Réglages : `settings/settings.yaml` (seuils, fuseau, simulation), `settings/helplines.yaml` (numéros, à revérifier
tous les 6 mois), `.env` pour l'adresse de la base (`MENTALFLOW_DATABASE_URL`, voir `.env.example`),
`.streamlit/config.toml` pour l'appli (thème, aucune statistique d'usage envoyée à Streamlit).
Les écrans n'appellent que `JournalService` : les réglages de chaque compte (niveau, blocs, critères) sont dans
la base (tables `user_settings`, `user_modules`, `user_criteria`, ajoutées sans toucher aux tables existantes).
Les seuils des calculs sont tous dans les réglages, jamais cachés dans le code.

## Ce que les chiffres disent, et ne disent pas

- **Notes au moment présent.** Noter son état sur le moment limite le biais de rappel des jugements
  rétrospectifs (Shiffman, Stone et Hufford, 2008). Un jugement global sur une journée suit surtout le pic et
  la fin, et néglige la durée (Fredrickson et Kahneman, 1993 ; méta-analyse d'Alaybek et coll., 2022, r = 0,58).
  D'où l'absence de bilan du soir.
- **Limite : les notes choisies surreprésentent les moments marquants.** Les chiffres du jour décrivent les
  moments notés, pas toute la journée ; le rapport le rappelle sous les chiffres.
- **Jours sans note = données manquantes.** Rien n'est interpolé : les courbes ont des trous et le tableau
  affiche « aucune note ».
- **WHO-5.** Score sur 100 ; sous 50, l'OMS invite à en parler à un professionnel, et un écart de 10 points est
  considéré comme notable (Topp et coll., 2015 ; INRS, fiche FRPS 43). Ce n'est pas un diagnostic.
- **Messages.** Trois messages sobres, jamais alarmistes : une note de bonheur de 2 ou moins dans les 7 derniers
  jours, une moyenne sur 7 jours sous ton propre 10e centile (après 28 jours notés), un WHO-5 récent sous 50.
  C'est une heuristique de confort, pas un outil de détection. **Les textes libres ne sont jamais analysés** et
  personne n'est alerté.
- **Aucune valeur choisie à l'avance.** Les échelles de 0 à 10 sont des boutons sans réponse présélectionnée.
  Une valeur par défaut attire les réponses sur une échelle de 101 points, mais Liu et Conrad (2019, *Social
  Science Computer Review*, 37, 248-269) ne trouvent pas d'effet constant sur des échelles de 21 et 7 points :
  pour une échelle de 0 à 10, la raison principale est de ne jamais enregistrer un chiffre que tu n'as pas
  choisi. Limite : leur étude porte sur des questionnaires en ligne, pas sur un journal d'humeur.
- **Texte du WHO-5.** Version française de 1999 du centre collaborateur de l'OMS, citée par l'INSPQ ; mêmes
  réponses, même calcul (somme × 4) et mêmes repères dans la fiche INRS FRPS 43 (2019). Le PDF officiel
  (psykiatri-regionh.dk) n'était pas joignable lors de la vérification, le 10 décembre 2026.
- **Choix de conception, sans étude derrière** : le seuil d'une heure pour « écrite après coup », le
  pré-remplissage des critères du jour, les durées des niveaux de suivi (estimations).
- **Corrélations.** Sur des séries quotidiennes, des tests de corrélation naïfs donnent environ 9 % de faux
  positifs au lieu de 5 % (script de simulation du projet). Les modèles de la phase 5 seront d'abord validés sur
  des données simulées.

## Tests

```bash
uv run pytest           # 148 tests : contrat de colonnes, import, calculs, stockage, prévention, rapport, CLI,
                        # service de la phase 2 et 34 tests des écrans (Streamlit AppTest, sans navigateur)
uv run ruff check src tests
```

## Suite

- **Phase 3** : hébergement gratuit et base Supabase : seule la ligne du stockage change dans `initializer.py`.
  Streamlit Community Cloud déploie depuis un dépôt GitHub : il faudra d'abord en créer un (privé).
  L'appli devra alors être protégée (accès restreint) avant d'y mettre de vraies notes.
- **Phase 4** : comptes (le modèle porte déjà `user_id` partout).

## Confidentialité

Tout reste sur ta machine : `data/` (base, rapports, exports) est exclu de git par `.gitignore`.
Les exports CSV contiennent tes notes personnelles : partage-les en connaissance de cause.
=======
# mental-flow
>>>>>>> 0ce3da607c6d6b8d92f31d52610752dcf5ca1432
