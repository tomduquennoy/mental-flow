# Mental Flow

Journal d'humeur personnel, en Python.

- **Phase 1** : importer le tableur, calculer les chiffres du jour, produire un rapport avec graphiques, exporter.
- **Phase 2** : une appli (Streamlit) pour écrire tes notes au moment où tu le décides, les relire, les modifier,
  voir les graphiques, remplir le WHO-5 et choisir ce que tu suis. Elle s'utilise à la souris comme au doigt.
- **Phase 3** : la même appli en ligne, pour toi seul : appli privée, base Postgres chez Supabase (à Paris),
  sauvegarde chiffrée chaque nuit, tests automatiques sur GitHub. Voir [Mettre en ligne](#mettre-en-ligne-phase-3).

> **Mental Flow ne remplace pas un suivi par un professionnel.** Urgence : **15** ou **112**
> (**114** par SMS pour les personnes sourdes ou malentendantes). Idées suicidaires, pour soi ou un proche :
> **3114**, 24 h/24, gratuit. Besoin de parler : SOS Amitié **09 72 39 40 50**.
> Ces numéros s'affichent sur chaque écran de l'appli (bouton « Besoin d'aide ? » toujours visible, y compris sur
> l'écran du mot de passe et sur celui qui s'affiche si la base ne répond pas), dans chaque rapport et après chaque
> commande (`settings/helplines.yaml`).

## Installer

Avec [uv](https://docs.astral.sh/uv/) (Python 3.11 ou plus) :

```bash
uv sync                  # crée .venv et installe les dépendances (versions figées dans uv.lock)
cp .env.example .env     # adresse de la base sur cet ordinateur (un fichier dans data/ par défaut)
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
| `mentalflow copier-base --vers en-ligne` | Copie toute la base de cet ordinateur dans la base en ligne. Refuse d'écraser une base qui a déjà servi, sauf avec `--remplacer`. |
| `mentalflow sauvegarder [--depuis en-ligne] [--chiffrer]` | Sauvegarde datée dans `data/sauvegardes/` : un fichier SQLite complet, chiffré avec une phrase de passe si tu le demandes. |
| `mentalflow restaurer FICHIER [--vers ...]` | Déchiffre une sauvegarde (le fichier `.db` est écrit à côté), ou la remet dans une base avec `--vers`. |
| `mentalflow aide` | Numéros d'aide. |

Avec uv, préfixer par `uv run` (par exemple `uv run mentalflow rapport --ouvrir`).
Pour essayer sans tes données : `mentalflow simuler`, puis `mentalflow rapport --simulation --ouvrir`.
Les notes fictives ne se mélangent jamais aux tiennes.

`--vers` et `--depuis` acceptent `en-ligne` (l'adresse de la base gardée dans `.streamlit/secrets.toml` sur ton
ordinateur, voir l'étape 7 plus bas), un fichier `.db` ou une adresse `postgresql://...`. Sans eux, c'est la base de
ton `.env`.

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
| Réglages | Niveau de suivi, blocs de la saisie, critères du jour (et critères personnels), mode démo, où sont tes notes. |
| Besoin d'aide ? | Les numéros (touchables sur téléphone), à qui parler, ce que l'appli est et n'est pas. |

- **Messages sobres.** Juste après une note de bonheur de 2 ou moins, l'appli affiche un message calme avec les
  numéros d'aide (jamais d'alerte rouge, personne n'est prévenu). Le tableau de bord reprend les trois messages
  de la phase 1. Le texte de tes notes n'est jamais analysé.
- **Critères du jour.** Une valeur par jour : la dernière saisie compte. Les valeurs déjà notées ce jour-là sont
  pré-remplies, et une nouvelle note n'enregistre que celles que tu changes.
- **Mode démo.** Les données fictives vont dans le compte « simulation » ; tes notes ne sont ni montrées ni
  modifiées, et l'import est désactivé tant que le mode démo est actif.
- **Où tourne l'appli.** Sur ton ordinateur (`mentalflow appli`, adresse `localhost`, sans mot de passe), ou en
  ligne (phase 3, ci-dessous). Les écrans sont prévus pour un téléphone (vérifiés à 390 px de large) : le menu des
  pages s'ouvre alors avec le bouton en haut à gauche.
- **Limites connues.** Quelques libellés fournis par Streamlit restent en anglais (bouton « Upload » de l'import,
  noms des mois dans le calendrier). Les durées des niveaux de suivi sont des estimations, à vérifier à l'usage.

## Mettre en ligne (phase 3)

```
ton téléphone, ton ordinateur
        │  https
        ▼
Streamlit Community Cloud ── l'appli (serveurs aux États-Unis), privée, mot de passe en plus
        │  connexion chiffrée (SSL exigé)
        ▼
Supabase ── la base Postgres, à Paris
        ▲
GitHub ── chaque nuit : sauvegarde chiffrée de la base ; à chaque envoi : tests sur SQLite et sur Postgres
```

Les trois services ont un plan gratuit qui suffit pour une personne. Le code ne change pas entre ton ordinateur et
la version en ligne : seule l'adresse de la base change (`.env` sur ton ordinateur, secrets de l'appli en ligne).

**Deux verrous.** L'appli est privée : Streamlit ne l'ouvre qu'à ton adresse e-mail (connexion avec Google, ou lien
à usage unique reçu par e-mail). Le mot de passe de l'appli est un second verrou, demandé à chaque nouvelle session :
si l'appli redevenait publique par erreur, personne ne lirait tes notes sans lui.

### Les étapes, une seule fois (compter 30 à 45 minutes)

Il te faut un gestionnaire de mots de passe pour trois secrets : le mot de passe de la base, celui de l'appli et la
phrase de passe des sauvegardes. Aucun d'eux ne va dans le code ni dans un fichier envoyé sur GitHub.

**1. Fusionner la branche `phase-3` dans `main`.** Streamlit déploie une branche, et GitHub ne lance la sauvegarde de
nuit (et son bouton « Run workflow ») que si le fichier de la tâche est sur la branche par défaut. Sur GitHub : pull
request de `phase-3` vers `main`, attendre que les tests passent au vert, puis fusionner.

**2. Rendre le dépôt privé (recommandé).** Settings → General → Danger Zone → Change visibility. Trois raisons :

- l'appli d'un dépôt public est publique par défaut ; celle d'un dépôt privé est privée par défaut ;
- sur un dépôt public, toute personne connectée à GitHub peut télécharger les sauvegardes. Elles sont chiffrées,
  mais autant ne pas les exposer ;
- sur un dépôt public, GitHub désactive les tâches planifiées après 60 jours sans activité dans le dépôt : la
  sauvegarde de nuit s'arrêterait sans prévenir (bouton « Enable workflow » pour la relancer).

Ce que ça coûte : rien. GitHub Free inclut 2 000 minutes de tâches par mois et 500 Mo de stockage ; les tests
(quelques minutes par envoi) et la sauvegarde de nuit (une à deux minutes) en utilisent une petite partie.
Si le dépôt devient privé, Streamlit et Claude devront avoir accès aux dépôts privés de ton compte GitHub.

**3. Créer la base Supabase, à Paris.** Sur [supabase.com](https://supabase.com), connecte-toi (avec GitHub, c'est le
plus simple), puis « New project » :

- nom : `mental-flow` ; plan : Free ; région : **West EU (Paris)**. Elle ne se change plus ensuite ;
- mot de passe de la base : long (20 caractères ou plus), **lettres et chiffres seulement** (un caractère spécial
  devrait être encodé dans l'adresse). Range-le dans ton gestionnaire de mots de passe ;
- quand le projet est prêt : bouton **Connect** en haut de la page du projet, partie **Session pooler** (port
  5432). Copie l'adresse **complète**, sans rien retaper : Supabase y a déjà mis la référence du projet et le nom
  du serveur (en `pooler.supabase.com`). Remplace seulement `[YOUR-PASSWORD]`, crochets compris, par le mot de
  passe de la base. Le « Session pooler » fonctionne en IPv4 ; la connexion directe passe par IPv6, que tous les
  réseaux ne joignent pas.

Rien d'autre à régler dans Supabase : au premier lancement, l'appli crée ses tables et active sur chacune la
sécurité par ligne (RLS). Sans règle d'accès, l'API web publique de Supabase n'y lit rien ; l'appli, elle, se
connecte directement à Postgres avec ton mot de passe.

**4. Déployer l'appli.** Sur [share.streamlit.io](https://share.streamlit.io), connecte-toi avec GitHub, puis
**Create app** (en haut à droite) → **Yup, I have an app** :

- Repository : `tomduquennoy/mental-flow` ; Branch : `main` ;
  Main file path : `src/mentalflow/user_side/web/app.py` ;
- App URL : un nom qui ne dit pas ce que contient l'appli (par exemple `mf-` suivi de quelques lettres) ;
- **Advanced settings** : Python version **3.13** (celle des tests ; la page de Streamlit indique 3.12 par
  défaut). Dans **Secrets**, colle le contenu de `.streamlit/secrets.toml.example`, rempli :

  ```toml
  MENTALFLOW_DATABASE_URL = "l'adresse complète copiée à l'étape 3, avec le mot de passe de la base"
  MENTALFLOW_APP_PASSWORD = "un mot de passe que tu choisis pour ouvrir ton journal"
  ```

  Mets le mot de passe de l'appli dès maintenant : tant que l'appli n'est pas privée (étape 5), c'est lui qui
  protège tes notes. Si l'adresse est mal recopiée, l'appli le dit sur son écran d'aide : corrige le secret, puis
  « Reboot app » (à faire après toute modification des secrets).
- **Save**. Le déploiement prend quelques minutes. Les versions des dépendances viennent de `uv.lock`, comme sur ton
  ordinateur.

Si l'appli en ligne n'a pas d'adresse de base (secret oublié ou mal nommé), elle affiche en haut de chaque page que
tes notes ne seraient pas gardées : sans base en ligne, elle écrirait sur le disque du serveur, effacé à chaque
redémarrage.

**5. Rendre l'appli privée, tout de suite.** Dans les réglages de l'appli (Settings) → **Sharing** →
« Who can view this app » → **Only specific people can view this app**. Puis **Share** (en haut à droite de
l'appli) → ton adresse e-mail → **Invite**. Streamlit n'autorise qu'une appli privée à la fois : ce sera celle-ci.
Avec un dépôt privé, l'appli est déjà privée : vérifie quand même ce réglage.

**6. Activer la sauvegarde de nuit.** Sur GitHub : Settings → Secrets and variables → Actions →
**New repository secret**, deux fois :

- `MENTALFLOW_DATABASE_URL` : la même adresse qu'à l'étape 4 ;
- `MENTALFLOW_BACKUP_PASSPHRASE` : une phrase de passe d'au moins 12 caractères (par exemple cinq ou six mots tirés
  au hasard). **Sans elle, les sauvegardes sont illisibles, pour toi aussi** : range-la dans ton gestionnaire de mots
  de passe.

Puis onglet **Actions** → « Sauvegarde chiffrée » → **Run workflow** pour un premier essai. La tâche se termine en
une ou deux minutes avec un artefact `sauvegarde-AAAA-MM-JJ`. Ensuite elle tourne seule chaque nuit, à 3 h 17 UTC
(4 h 17 à Paris en hiver, 5 h 17 en été ; GitHub peut la retarder aux heures chargées). Chaque sauvegarde est gardée
14 jours, celle du 1er du mois 90 jours. Le journal de la tâche n'affiche ni l'adresse de la base, ni le nombre de
notes. Tant que ces deux secrets manquent, la tâche s'arrête avec un simple avertissement.

**7. Reprendre tes notes actuelles.** Fais-le de préférence avant d'écrire ta première note en ligne. Deux façons :

- **depuis ton ordinateur** (notes écrites dans l'appli locale, réglages, WHO-5) : copie
  `.streamlit/secrets.toml.example` en `.streamlit/secrets.toml` (ignoré par git), remplis l'adresse de la base,
  puis :

  ```bash
  uv run mentalflow copier-base --vers en-ligne
  ```

  Si tu as déjà ouvert l'appli en ligne, elle y a créé ton compte : la commande refuse et l'explique. Ajoute
  `--remplacer` : tant que la base en ligne ne contient aucune note, rien n'est perdu. Ensuite, « Reboot app »
  dans le menu de l'appli sur share.streamlit.io, pour qu'elle relise tout de suite (sinon, au plus tard 5 minutes) ;
- **depuis ton tableur** : dans l'appli en ligne, écran « Importer, exporter ».

**8. Vérifier.** Sur ton téléphone, ouvre l'adresse de l'appli, connecte-toi, entre le mot de passe, écris une note
d'essai (tu pourras la supprimer). Dans Réglages, partie « Heure et données », l'appli doit dire que tes notes sont
enregistrées en ligne, dans ta base Postgres sur un serveur `pooler.supabase.com`. Pour l'ouvrir comme une appli,
ajoute la page à l'écran d'accueil du téléphone (Safari : bouton Partager ; Chrome : menu ⋮).

### Récupérer une sauvegarde

1. Sur GitHub : Actions → « Sauvegarde chiffrée » → la nuit voulue → Artifacts → `sauvegarde-AAAA-MM-JJ`.
   Décompresse le zip : il contient `mentalflow-AAAA-MM-JJ-HHMMSS.db.chiffre`.
2. Remets-la dans une base de ton ordinateur (la commande demande la phrase de passe) :

   ```bash
   uv run mentalflow restaurer ~/Téléchargements/mentalflow-2026-12-12-031702.db.chiffre --vers data/restauration.db
   ```

   Pour la consulter, mets `MENTALFLOW_DATABASE_URL=sqlite:///data/restauration.db` dans ton `.env`, lance
   `uv run mentalflow appli`, puis remets ta ligne habituelle.
3. Pour remettre en ligne une base perdue : `uv run mentalflow restaurer FICHIER --vers en-ligne --remplacer`,
   puis « Reboot app ».

Une sauvegarde de plus, sur ton ordinateur, quand tu veux : `uv run mentalflow sauvegarder --depuis en-ligne --chiffrer`.

### Au quotidien : ce qu'il faut savoir

- **Veille de l'appli.** Sans visite pendant 12 heures, Streamlit met l'appli en veille. À l'ouverture suivante,
  le bouton « Yes, get this app back up! » la réveille ; il faut alors attendre qu'elle redémarre.
- **Vitesse.** L'appli tourne aux États-Unis et la base est à Paris : chaque échange traverse l'Atlantique
  (environ 150 ms, estimation). Les lectures restent 5 minutes en mémoire : changer d'écran et cliquer sont
  immédiats, enregistrer une note prend environ une seconde et demie (mesuré avec une latence simulée de 150 ms :
  13 requêtes par clic avant ce réglage, aucune après).
- **Pause de Supabase.** Un projet gratuit peu actif pendant 7 jours est mis en pause, avec un e-mail
  d'avertissement environ une semaine avant. La sauvegarde de nuit lit la base chaque jour, ce qui devrait
  l'éviter : Supabase ne publie pas de seuil exact, mais indique que quelques requêtes par jour suffisent en
  général. Si la pause arrive quand même, l'appli l'explique : tableau de bord Supabase → ton projet →
  **Resume project** (possible pendant un an après la pause).
- **Modifications faites hors de l'appli** (copie, restauration) : l'appli en ligne les voit au plus tard 5 minutes
  après, ou tout de suite après « Reboot app ».
- **Si un secret a fuité** : change le mot de passe de la base dans les réglages de Supabase, puis mets la nouvelle
  adresse dans les secrets de Streamlit et de GitHub. Entre-temps, l'appli affiche que la base refuse la connexion.
- **Ton ordinateur** : `uv run mentalflow appli` utilise toujours la base de ton `.env` (un fichier dans `data/` par
  défaut), jamais la base en ligne, sauf si tu y mets son adresse.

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
├── storage/        stockage SQLAlchemy : fichier SQLite (ordinateur) ou Postgres (Supabase, en ligne)
│   └── server_side/
│       ├── sqlalchemy_engine.py            adresse de la base (SSL exigé en ligne), messages clairs si elle ne répond pas
│       ├── sqlalchemy_entry_repository.py  lectures et écritures groupées (peu d'allers-retours), RLS sur Postgres
│       └── cached_entry_repository.py      lectures gardées 5 min en mémoire pour une base en ligne
├── backup/         copie entre bases, sauvegarde datée et chiffrée (AES-256-GCM, clé tirée de la phrase par scrypt), restauration
├── importers/      import du tableur .xlsx, lecture tolérante des cellules
├── analysis/       chiffres du jour, critères du jour, WHO-5, moyenne glissante, repère personnel
├── prevention/     numéros d'aide, fraîcheur des numéros, messages sobres
├── plots/          graphiques Plotly et rapport HTML
├── exporters/      exports CSV (analyse par LLM en phase 6)
├── simulation/     données fictives AR(1), reproductibles
├── journal/        service applicatif : le seul point d'entrée des interfaces
├── user_side/
│   ├── cli.py          ligne de commande (typer), dont `mentalflow appli` et les sauvegardes
│   └── web/            appli Streamlit
│       ├── app.py          navigation, aide toujours visible, bandeau du mode démo, rappel en bas de page
│       ├── access.py       secrets (.env ou Streamlit), mot de passe facultatif, appli hébergée sans base en ligne
│       ├── session.py      contexte de l'appli (construit une fois), compte affiché, mode démo
│       ├── components.py   éléments communs : échelles 0 à 10, numéros d'aide, messages, dates en français
│       ├── note_form.py    formulaire d'une note (création et modification)
│       └── views/          un fichier par écran (nouvelle_note, mes_notes, tableau_de_bord, who5, ...)
├── initializer.py      point de composition (AppContext, singleton) : seul endroit qui choisit les implémentations
└── main.py             point d'entrée de la commande mentalflow

.github/workflows/
├── tests.yml           à chaque envoi : style (ruff), tests sur SQLite, tests sur une vraie base Postgres 17
└── sauvegarde.yml      chaque nuit : sauvegarde chiffrée de la base en ligne, gardée comme artefact
```

Réglages : `settings/settings.yaml` (seuils, fuseau, simulation, stockage, sauvegardes), `settings/helplines.yaml`
(numéros, à revérifier tous les 6 mois), `.env` pour l'adresse de la base sur ton ordinateur (voir `.env.example`),
`.streamlit/secrets.toml` pour la version en ligne (voir `.streamlit/secrets.toml.example`), `.streamlit/config.toml`
pour l'appli (thème, aucune statistique d'usage envoyée à Streamlit). Sur ton ordinateur, le `.env` l'emporte
toujours sur les secrets.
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
  pré-remplissage des critères du jour, les durées des niveaux de suivi (estimations), la durée de 5 minutes des
  lectures gardées en mémoire, l'heure et la durée de conservation des sauvegardes.
- **Corrélations.** Sur des séries quotidiennes, des tests de corrélation naïfs donnent environ 9 % de faux
  positifs au lieu de 5 % (script de simulation du projet). Les modèles de la phase 5 seront d'abord validés sur
  des données simulées.

## Sécurité et confidentialité

- **Aucun secret dans le dépôt.** `.env`, `.streamlit/secrets.toml`, `data/` (base, rapports, exports, sauvegardes)
  et `sauvegardes/` sont exclus par `.gitignore`. En ligne, les secrets sont dans les réglages de Streamlit et de
  GitHub.
- **Accès.** Appli privée (ton adresse e-mail seulement) et mot de passe de l'appli, comparé en temps constant, avec
  une attente d'une seconde et demie après une erreur. Les numéros d'aide restent visibles avant le mot de passe.
- **Base.** Connexion chiffrée (SSL exigé pour toute base qui n'est pas sur cet ordinateur), sécurité par ligne (RLS)
  active sur toutes les tables, mot de passe jamais affiché : les messages et les réglages ne montrent que le nom
  du serveur.
- **Sauvegardes.** Chiffrées avant de quitter la machine de GitHub (AES-256-GCM, clé tirée de ta phrase de passe
  par scrypt) : sans la phrase de passe, elles sont illisibles.
- **Ce que ça ne protège pas.** Tes notes sont stockées à Paris, mais l'appli qui les affiche tourne aux
  États-Unis : elles passent par les serveurs de Streamlit, chiffrées pendant le transport, en clair dans la
  mémoire de l'appli. Supabase et Streamlit hébergent tes données selon leurs propres conditions.
- **Exports.** Les exports CSV et les sauvegardes déchiffrées contiennent tes notes personnelles : partage-les en
  connaissance de cause.

## Tests

```bash
uv run pytest           # 184 tests : contrat de colonnes, import, calculs, stockage, prévention, rapport, CLI,
                        # écrans (Streamlit AppTest, sans navigateur), mise en ligne, sauvegardes
uv run ruff check src tests && uv run ruff format --check src tests
```

Deux de ces tests sont propres à Postgres : ils sont sautés tant que tu ne donnes pas l'adresse d'une base de test
(vidée à chaque test). Avec elle, toute la suite tourne sur Postgres :
`MENTALFLOW_TEST_POSTGRES_URL=postgresql://... uv run pytest`.
Sur GitHub, les deux versions tournent à chaque envoi (`.github/workflows/tests.yml`, Postgres 17).

## Sources de la phase 3

Pages officielles ouvertes le 11 décembre 2026. Les services gratuits changent leurs conditions : à revérifier en
cas de doute.

| Source | Ce qu'on en tire | Limite |
|---|---|---|
| [Streamlit, App dependencies](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies) | `uv.lock` est lu en premier : mêmes versions qu'en local. | |
| [Streamlit, File organization](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization) | Le dossier de travail est la racine du dépôt ; `.streamlit/config.toml` doit y rester. | |
| [Streamlit, Deploy your app](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) | Étapes du déploiement, réglages avancés (Python, secrets). | Python 3.12 par défaut : choisir 3.13. |
| [Streamlit, Share your app](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app) | Appli publique par défaut si le dépôt est public ; « Only specific people can view this app » ; connexion Google ou lien par e-mail. | Une seule appli privée à la fois. |
| [Streamlit, Manage your app](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app) | Veille après 12 heures sans visite. | |
| [Streamlit, Status and limitations](https://docs.streamlit.io/deploy/streamlit-community-cloud/status) | Toutes les applis sont hébergées aux États-Unis. | Pas de choix de région : d'où la mémoire de 5 minutes. |
| [Streamlit, Secrets management](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management) | Secrets collés au déploiement, modifiables ensuite. | |
| [Supabase, Project pausing](https://supabase.com/docs/guides/platform/free-project-pausing) | Pause après 7 jours peu actifs, e-mail une semaine avant, reprise possible pendant un an. | Le seuil d'activité n'est pas publié. |
| [Supabase, Connect to your database](https://supabase.com/docs/guides/database/connecting-to-postgres) | « Session pooler » en IPv4, port 5432, utilisateur `postgres.REFERENCE`. | |
| [Supabase, Available regions](https://supabase.com/docs/guides/platform/regions) | West EU (Paris), `eu-west-3`. | Non modifiable après la création. |
| [Supabase, Database backups](https://supabase.com/docs/guides/platform/backups) | Pas de sauvegarde quotidienne sur le plan gratuit : exporter soi-même. | D'où la sauvegarde de nuit. |
| [GitHub, Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) | Tâches planifiées lancées depuis la branche par défaut, parfois retardées ; désactivées après 60 jours sans activité sur un dépôt public. | |
| [GitHub, Downloading workflow artifacts](https://docs.github.com/en/actions/managing-workflow-runs/downloading-workflow-artifacts) | Toute personne connectée avec un accès en lecture peut télécharger les artefacts. | D'où le chiffrement. |
| [GitHub, Product usage included](https://docs.github.com/en/billing/reference/product-usage-included) | GitHub Free : 2 000 minutes de tâches par mois, 500 Mo de stockage. | |

Mesures du projet, pas des sources : les temps de réponse ci-dessus viennent d'une base Postgres locale avec une
latence ajoutée de 150 ms ; la distance réelle entre les serveurs de Streamlit et Paris n'a pas été mesurée.

## Suite

- **Avant la phase 4** : 4 à 8 semaines d'usage seul, et l'avis de ta psychologue.
- **Phase 4** : comptes, si d'autres personnes utilisent l'appli (le modèle porte déjà `user_id` partout ; Supabase
  Auth et des règles RLS par compte).
- **Phase 5** : prédiction, d'abord validée sur des données simulées. **Phase 6** : analyse par un LLM à partir
  d'un export CSV.
