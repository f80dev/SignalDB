# SignalDB — Application de gestion signalétique

> Gestion de projets signalétiques multi-affaires, import de plans PDF haute résolution,
> catalogue d'éléments de signalétique enrichi par IA, implantation interactive sur plan
> et exports Excel / SVG.

[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Angular](https://img.shields.io/badge/Frontend-Angular%2022-DD0031?logo=angular&logoColor=white)](https://angular.dev/)
[![PostgreSQL](https://img.shields.io/badge/DB-PostgreSQL%2017-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

---

## Table des matières

1. [Présentation](#1-présentation)
2. [Fonctionnalités clés](#2-fonctionnalités-clés)
3. [Stack technique](#3-stack-technique)
4. [Architecture du dépôt](#4-architecture-du-dépôt)
5. [Installation](#5-installation)
   - [5.1 Prérequis](#51-prérequis)
   - [5.2 Base de données](#52-base-de-données)
   - [5.3 Backend](#53-backend)
   - [5.4 Frontend](#54-frontend)
   - [5.5 Démarrage complet](#55-démarrage-complet)
6. [Configuration](#6-configuration)
   - [6.1 Variables d'environnement](#61-variables-denvironnement)
   - [6.2 Configuration IA persistée](#62-configuration-ia-persistée)
   - [6.3 Préférences du navigateur](#63-préférences-du-navigateur)
7. [Guide d'utilisation](#7-guide-dutilisation)
   - [7.1 Projets](#71-projets)
   - [7.2 Plans (import PDF)](#72-plans-import-pdf)
   - [7.3 Catalogue](#73-catalogue)
   - [7.4 Éditeur d'implantation](#74-éditeur-dimplantation)
   - [7.5 Paramètres](#75-paramètres)
   - [7.6 Administration](#76-administration)
8. [Architecture technique](#8-architecture-technique)
   - [8.1 Backend](#81-backend)
   - [8.2 Frontend](#82-frontend)
   - [8.3 Modèle de données](#83-modèle-de-données)
   - [8.4 Flux IA](#84-flux-ia)
   - [8.5 Stockage des fichiers](#85-stockage-des-fichiers)
9. [Référence de l'API REST](#9-référence-de-lapi-rest)
10. [Tests](#10-tests)
11. [Dépannage](#11-dépannage)
12. [Sécurité](#12-sécurité)
13. [Règles de contribution](#13-règles-de-contribution)

---

## 1. Présentation

SignalDB est une application web full-stack destinée aux bureaux d'études et aux
fabricants de signalétique. Elle couvre la chaîne complète d'un dossier
signalétique :

1. **Contexte projet** — chaque affaire est un dossier identifié par sa
   `reference_affaire`, avec client, maîtrise d'œuvre, type de bâtiment et charte
   graphique (nuancier polices / couleurs / pictogrammes).
2. **Plans** — un PDF de plans est déposé et automatiquement découpé en une page
    = un plan, rendu en PNG haute résolution (300 DPI par défaut), tracé sur le
   plan.
3. **Catalogue** — le catalogue d'éléments de signalétique (panneaux, plaques,
   totems, signalétique de sécurité…) est importable depuis un YAML fournisseur
   ou depuis un document PDF, et enrichi automatiquement par IA.
4. **Implantation** — les éléments du catalogue sont posés interactivement sur le
   plan (zoom, panoramique, drag & drop), avec position, orientation, quantité
   et statut par implantation.
5. **Exports** — synthèse Excel (3 onglets) et export SVG annoté d'un plan.

Le cahier des charges technique d'origine est conservé dans
[`cahier_des_charges_application_de_gestion_signal_tique.md`](cahier_des_charges_application_de_gestion_signal_tique.md).

---

## 2. Fonctionnalités clés

### Projets

- Création, édition, suppression, sélection du **projet actif** (persisté dans le
  `localStorage` sous la clé `signaldb.activeProject`).
- Charte graphique par projet : nuancier de polices, couleurs et pictogrammes.
- Contrainte d'unicité sur `reference_affaire`.

### Plans

- Dépôt d'un PDF par **drag & drop** ou sélection de fichier.
- Découpage automatique : **une page PDF = une ligne en base** (`plans`), avec :
  - rendu PNG à la résolution demandée (`dpi`, borné entre 72 et 600),
  - code plan auto-généré (`PLAN-P01`, `PLAN-P02`, …) à partir du préfixe saisi,
  - niveau déduit du texte de la page (`RDJ`, `RDC`, `R+1`, `N2`, `EXT`, `SSR`…) ou
    du niveau par défaut saisi, sinon `NIVEAU_{page}`,
  - emprise du plan stockée en JSONB (`width`, `height`, `dpi`).
- **Miniatures JPEG** générées automatiquement (480 px de large, qualité 72) :
  la galerie ne charge plus les PNG plusieurs Mo. Endpoint dédié
  `GET /api/plans/{id}/thumbnail` avec cache HTTP long.
- Édition rapide des métadonnées (`code_plan`, `niveau`, `batiment_zone`,
  `intitule`).

### Catalogue

- Tableau paginé, filtrable (catégorie, `code_support`, environnement), avec
  recherche plein texte.
- Import **YAML** (format `bons_a_tirer`, ex. `db/elements_signaletique_hopital.yaml`)
  : parsing déterministe + enrichissement IA optionnel, puis `UPSERT` sur
  `code_element` (création / mise à jour rapportées ligne par ligne).
- Import depuis **document PDF** (fiche produit, bon à tirer…) : le PDF est envoyé
  à l'IA en **pièce jointe** (jamais dans le prompt), la réponse pré-remplit la
  fiche élément. Chez DeepSeek, le document est déposé sur la Files API
  (`purpose=rich_layout_recognition`) puis référencé par son `file_id`.
- Analyse d'une **photo** d'élément par un modèle de vision.
- **Duplication avec variation** : clone un élément et ses variantes en série
  (ex. « Chambre 101 » … « Chambre 120 »), avec lien de parenté
  (`parent_element_id`).
- **Vue 3D** : génération d'un maillage OBJ à partir d'une maquette de primitives
  décrite par l'IA, visualisable en Three.js.

### Implantation interactive

- Visionneuse du plan haute résolution avec **zoom** et **panoramique**.
- Panneau catalogue filtrable (recherche + catégorie) ; un élément est
  sélectionnable, déplaçable en drag & drop, ou « placé au centre ».
- Panneau de propriétés : code, quantité, zone, localisation, angle (0-360°),
  hauteur réelle, statut, texte d'étiquette.
- Statuts gérés : `BROUILLON`, `BAT_VALIDE`, `VALIDE_MOA`, `POSE`, `MODIFIE`.
- Génération d'implantations par IA à partir du plan et du catalogue.

### Exports & administration

- **Excel** : classeur `.xlsx` en 3 onglets (Détail Implantations, Synthèse
  Quantitative, Synthèse par Plan) alimentés par les vues SQL.
- **SVG** : plan annoté (marqueurs, cartouches, échelle), exportable sans fond.
- **Administration** : informations de connexion à la base, nombre de lignes par
  table, sauvegarde/restauration complète au format ZIP.

---

## 3. Stack technique

| Couche | Technologie | Version |
| :--- | :--- | :--- |
| Frontend | Angular + Angular Material | 22.x |
| Backend | FastAPI + Uvicorn | 0.115+ / 0.30+ |
| ORM | SQLAlchemy | 2.0 |
| Validation | Pydantic | 2.7+ |
| Base de données | PostgreSQL | 17 |
| Rendu PDF | PyMuPDF | 1.24+ |
| Exports Excel | openpyxl | 3.1+ |
| IA (texte) | SDK `openai` (API DeepSeek) et `anthropic` | 1.40+ / 0.34+ |
| Tests | pytest (backend), Vitest (frontend) | 8+ / 4+ |

> Python testé en **3.13**, Node **24**.

---

## 4. Architecture du dépôt

```text
.
├── README.md                       # Ce document
├── cahier_des_charges_...md        # Cahier des charges technique d'origine
├── db/                             # Base de données
│   ├── init.sql                    # Schéma complet (tables, index, vues)
│   ├── initdb/01-init-role-db.sql  # Rôle applicatif PostgreSQL
│   ├── docker-compose.yml          # PostgreSQL 17
│   ├── elements_signaletique_hopital.yaml
│   └── migrations/                 # Scripts SQL de mise à jour ponctuels
├── server/                         # Backend FastAPI
│   ├── requirements.txt
│   ├── .env.example                # Gabarit de configuration
│   ├── app/
│   │   ├── main.py                 # Application, CORS, montage /static
│   │   ├── config.py               # Settings (pydantic-settings)
│   │   ├── database.py             # Engine, SessionLocal, get_db
│   │   ├── models/                 # SQLAlchemy (projets, plans, elements, implantations)
│   │   ├── schemas/                # Pydantic v2 (contrats d'API)
│   │   ├── routers/                # Endpoints REST
│   │   ├── services/               # Logique métier (pdf, ia, excel, svg, backup…)
│   │   ├── analyse_element.md      # Prompt IA — analyse de document
│   │   ├── add_elements.md         # Prompt IA — génération d'implantations
│   │   └── gen_3d.md               # Prompt IA — maquette 3D
│   ├── scripts/check_db.py         # Vérification tables / vues
│   └── tests/                      # pytest
├── client/                         # Frontend Angular 22
│   ├── angular.json, proxy.conf.json
│   └── src/app/
│       ├── core/                   # Services API, modèles TS, guards, intercepteurs
│       ├── features/               # projets, plans, catalogue, implantation, settings, admin, shell
│       └── shared/                 # Composants réutilisables (dialogs, loaders…)
└── storage/                        # Données applicatives (hors dépôt Git)
    ├── pdfs/{projet_id}/           # PDF originaux déposés
    ├── plans/{projet_id}/          # Plans PNG haute résolution
    ├── thumbs/{projet_id}/         # Miniatures JPEG des plans
    └── ai_settings.json            # Configuration IA persistée
```

---

## 5. Installation

### 5.1 Prérequis

| Outil | Version | Vérification |
| :--- | :--- | :--- |
| Python | 3.12+ (3.13 testé) | `python --version` |
| Node.js | 20+ (24 testé) | `node --version` |
| npm | 10+ | `npm --version` |
| PostgreSQL | 17 | `psql --version` |
| Docker (optionnel) | — | `docker --version` |

### 5.2 Base de données

Le projet s'appuie sur PostgreSQL 17. Deux entrées possibles.

**Option A — Docker (recommandé)**

```bash
cd db
# Créez db/.env avec les variables attendues par docker-compose.yml :
#   POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB
docker compose up -d
```

Le script `db/initdb/01-init-role-db.sql` est joué **au premier démarrage
seulement** (volume vide) : il crée le rôle applicatif. Pour rejouer le schéma
sur une base existante :

```bash
psql "postgresql://<user>:<password>@localhost:5432/signaldb" -f db/init.sql
```

**Option B — PostgreSQL installé localement**

```bash
createuser signaldb_app --pwprompt
createdb signaldb --owner signaldb_app
psql -d signaldb -f db/init.sql
```

Vérification :

```bash
cd server
python scripts/check_db.py
```

Le script contrôle la présence des 4 tables (`projets`, `plans`,
`elements_signaletique`, `implantations`) et des 3 vues
(`v_implantations_detail`, `v_synthese_quantitatif_projet`,
`v_synthese_par_plan`).

### 5.3 Backend

```bash
cd server
python -m venv .venv
# Windows
.\.venv\Scripts\Activate.ps1
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
```

Créez ensuite le fichier de configuration :

```bash
cp .env.example .env      # Windows : Copy-Item .env.example .env
```

Puis lancez l'API :

```bash
uvicorn app.main:app --reload --port 8000
```

- API : <http://localhost:8000>
- Documentation interactive : <http://localhost:8000/docs>
- Santé : <http://localhost:8000/api/health>

### 5.4 Frontend

```bash
cd client
npm install
npm start
```

- Application : <http://localhost:4200>

Le proxy de développement (`client/proxy.conf.json`) relaie `/api` et `/static`
vers `http://localhost:8000` : aucune URL absolue n'est codée en dur côté
front.

### 5.5 Démarrage complet

```bash
# Terminal 1 — base de données
cd db && docker compose up -d

# Terminal 2 — API
cd server && uvicorn app.main:app --reload --port 8000

# Terminal 3 — front
cd client && npm start
```

Puis, dans l'interface : **Projets → Nouveau projet**, puis selectionner le
projet actif pour débloquer les écrans *Plans*, *Catalogue* et *Implantation*.

---

## 6. Configuration

### 6.1 Variables d'environnement

Toutes les variables sont lues depuis `server/.env` (fichier **non versionné**).
Le gabarit complet est fourni dans [`server/.env.example`](server/.env.example).

| Variable | Défaut | Rôle |
| :--- | :--- | :--- |
| `DATABASE_URL` | `postgresql+psycopg://user@host:5432/signaldb` | Connexion PostgreSQL |
| `TEST_DATABASE_URL` | *(vide)* | Base utilisée par les tests d'intégration |
| `STORAGE_DIR` | `../storage` | Racine des fichiers générés (PDF, plans, miniatures) |
| `API_BASE_URL` | `http://localhost:8000` | URL affichée dans la page Administration |
| `AI_PROVIDER` | `deepseek` | `deepseek` \| `claude` \| `manual` |
| `DEEPSEEK_API_KEY` | *(vide)* | Clé API DeepSeek |
| `DEEPSEEK_MODEL` | `deepseek-chat` | Modèle DeepSeek |
| `ANTHROPIC_API_KEY` | *(vide)* | Clé API Anthropic |
| `ANTHROPIC_MODEL` | `claude-3-5-sonnet-latest` | Modèle Anthropic |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Modèle Gemini (mode manuel / vision) |
| `MANUAL_AI_PROVIDER` | `deepseek` | Moteur proposé en mode copier / coller |
| `PDF_RENDER_DPI` | `300` | Résolution de rendu des plans |
| `CORS_ORIGINS` | `http://localhost:4200` | Origines autorisées (liste séparée par `,`) |
| `MAX_PDF_MB` | `100` | Taille maximale d'un PDF déposé |
| `MAX_PDF_PAGES` | `200` | Nombre maximal de pages par PDF |
| `MAX_YAML_MB` | `5` | Taille maximale d'un YAML importé |
| `VISION_PROVIDER` | *(vide)* | `claude` \| `openai` \| `gemini` — analyse d'image |
| `VISION_API_KEY` | *(vide)* | Clé du fournisseur de vision |
| `VISION_MODEL` | *(vide)* | Modèle de vision |
| `VISION_BASE_URL` | *(vide)* | Base URL pour toute API compatible OpenAI |
| `MAX_IMAGE_MB` | `8` | Taille maximale d'une image analysée |

Exemples de configuration de la vision :

```env
# Claude
VISION_PROVIDER=claude
VISION_MODEL=claude-sonnet-4-5      # VISION_API_KEY vide => réutilise ANTHROPIC_API_KEY

# API compatible OpenAI (xAI, DashScope/Qwen-VL, vLLM, Ollama…)
VISION_PROVIDER=openai
VISION_BASE_URL=https://api.openai.com/v1
VISION_MODEL=gpt-4o-mini

# Gemini
VISION_PROVIDER=gemini
VISION_MODEL=gemini-2.5-flash
```

### 6.2 Configuration IA persistée

La page **Paramètres → Assistant IA** écrit `storage/ai_settings.json`. Ce
fichier **prime sur les variables d'environnement** uniquement pour les champs
explicitement enregistrés ; le reste retombe sur `.env`. Aucun compromis
n'est fait sur le schéma de base de données (pas de migration nécessaire).

> Les clés API ne transitent jamais par le navigateur : elles sont stockées
> côté serveur et ne sont renvoyées qu'à l'écran de paramètres.

### 6.3 Préférences du navigateur

Stockées en cookies (un an) et donc propres à chaque poste :

| Cookie | Effet |
| :--- | :--- |
| `signaldb_confirm_delete` | Confirmation avant suppression |
| `signaldb_dark_theme` | Thème sombre |
| `signaldb_manual_ai_provider` | Moteur IA proposé en mode copier / coller |

Le projet actif est, lui, mémorisé en `localStorage`
(`signaldb.activeProject`).

---

## 7. Guide d'utilisation

### 7.1 Projets

1. Menu latéral → **Projets** → *Nouveau projet*.
2. Renseigner au minimum la `reference_affaire` (unique) et le `nom`.
3. Compléter client, adresse, maîtrise d'œuvre, type de bâtiment et la charte
   graphique (onglets polices / couleurs / pictogrammes).
4. *Sélectionner* le projet pour le rendre **actif** : la barre d'outils
   affiche le sélecteur de projet actif, exigé par l'écran Plans.

### 7.2 Plans (import PDF)

1. Menu **Plans** (accessible une fois un projet actif sélectionné).
2. Déposer le PDF dans la zone de dépôt (ou cliquer pour le sélectionner).
3. Régler le préfixe de code (`PLAN-P`), le niveau par défaut et le DPI.
4. Suivre la barre de progression : l'upload puis le découpage haute résolution
   sont distingués.
5. La galerie affiche les **miniatures** de chaque page ; chaque carte permet
   d'éditer les métadonnées ou d'ouvrir l'éditeur d'implantation.

### 7.3 Catalogue

- **Import YAML** : *Importer un fichier YAML*, avec option « enrichissement
  IA ». Un rapport indique le nombre d'éléments créés, mis à jour, les erreurs
  et l'usage effectif de l'IA.
- **Import PDF** : *Importer un document* — le PDF est transmis à l'IA en pièce
  jointe et la fiche élément est pré-remplie.
- **Analyse d'image** : une photo d'élément peut être analysée pour pré-remplir
  la fiche.
- **Duplication avec variation** : bouton *Dupliquer avec variation* sur une
  ligne ; saisie d'un nouveau code, de variations unitaires et/ou d'une série.
- **3D** : *Générer le modèle 3D* (IA), visualisation dans une visionneuse
  Three.js, import/export d'un maillage OBJ.

### 7.4 Éditeur d'implantation

Accessible via **Ouvrir l'éditeur** sur une carte de plan (route
`/implantation/:planId`).

| Zone | Contenu |
| :--- | :--- |
| Gauche | Catalogue filtrable ; cases à cocher pour l'IA ; glisser-déposer |
| Centre | Visionneuse du plan (zoom molette, pan clic-glisser), marqueurs |
| Droite | Propriétés de l'implantation sélectionnée |

Raccourcis usuels : molette pour zoomer, glisser le fond pour se déplacer,
clic sur un marqueur pour le sélectionner, `Suppr` pour retirer l'implantation.

### 7.5 Paramètres

- Thème clair / sombre.
- Confirmation avant suppression.
- Choix du fournisseur IA (DeepSeek / Claude / Copier-coller manuellement),
  clés API et modèles.
- Moteur IA proposé pour le mode copier / coller.

### 7.6 Administration

- Informations de connexion (moteur, hôte, base, utilisateur — mot de passe
  masqué), URL de l'API, état du endpoint de santé.
- Nombre de lignes par table.
- **Sauvegarde** : export d'une archive ZIP (`dump.json` + `manifest.json`).
- **Restauration** : réimport d'une archive ZIP ; la base est vidée puis
  rechargée, les séquences sont réalignées.

---

## 8. Architecture technique

### 8.1 Backend

```
app/
├── main.py            app FastAPI, CORS, montage /static → storage, /api/health
├── config.py          Settings (pydantic-settings), chemins de stockage
├── database.py        create_engine(pool_pre_ping), SessionLocal, get_db
├── models/            modèles SQLAlchemy alignés sur db/init.sql
├── schemas/           schémas Pydantic v2 (BaseModel, ConfigDict(from_attributes))
├── routers/           un module par domaine + exports + settings + admin
└── services/          logique métier, testée unitairement
```

Principes appliqués :

- **SQLAlchemy paramétré** partout (pas de concaténation SQL).
- **Schémas de réponse stricts** : `response_model` sur chaque route.
- **Découpage métier** : les routes orchestrent, les services portent la
  logique (PDF, IA, YAML, Excel, SVG, backup, duplication).
- **Résilience IA** : un échec d'appel LLM n'interrompt jamais un import ; le
  fallback déterministe prend le relais et un avertissement est retourné.
- **Fichiers statiques** servis par `StaticFiles` avec
  `Cache-Control: public, max-age=86400`.

### 8.2 Frontend

Architecture par *features*, avec un noyau `core` et des composants `shared`.

| Dossier | Rôle |
| :--- | :--- |
| `core/models` | Interfaces TypeScript + unions (`Environnement`, `ModePose`…) |
| `core/services` | Clients HTTP typés (`HttpClient` + `Observable`) |
| `core/guards` | `projectActiveGuard` : redirige vers `/projets` si aucun projet actif |
| `core/interceptors` | `errorInterceptor` : toute erreur HTTP devient une `MatSnackBar` |
| `core/utils` | Fonctions pures (normalisation des messages d'erreur) |
| `features/*` | Écrans, un dossier par module, templates HTML séparés |
| `shared` | `LoadingComponent`, `EmptyStateComponent`, `ConfirmDialogComponent`, `PromptClipboardDialogComponent` |

Conventions Angular 22 appliquées :

- **Standalone components** uniquement, `ChangeDetectionStrategy.OnPush`.
- **Signals** pour l'état (`signal`, `computed`, `effect`), `inject()` pour
  l'injection de dépendances.
- Nouveau control flow : `@if`, `@for`, `@switch`.
- Chargement paresseux : chaque route utilise `loadComponent`.
- Material 3 (thème M3).

### 8.3 Modèle de données

```text
projets ──┬──< plans ──┬──< implantations >── elements_signaletique
          │            │
          └──< implantations (projet_id)      (catalogue global ou rattaché)
```

**`projets`** — `reference_affaire` (unique), `nom`, `objet`, `adresse`,
`client_groupe`, `client_entite`, `maitrise_oeuvre`, `type_batiment`,
`fabricant` (JSONB), `nuancier_charte` (JSONB), `metadonnees_dossier` (JSONB).

**`plans`** — `projet_id` (FK), `code_plan`, `indice`, `niveau`,
`batiment_zone`, `intitule`, `fichier_source`, `format_fichier`, `url_fichier`,
`emprise_cad_svg` (JSONB), `est_actif`.
Contraintes : `UNIQUE (projet_id, code_plan, indice)` et `UNIQUE (id, projet_id)`.

**`elements_signaletique`** — `code_element` (unique), `code_support`,
`categorie`, `titre`, matériaux, `dimensions_mm` (JSONB), `typographie_standard`,
`fixation_standard`, `description_support`, `couleurs_ref` (JSONB — ensemble de
couleurs associées : `{nom, hex, reference}`), `images_ref` (JSONB — ensemble
d'images associées : `{nom, chemin, format, variante}`),
`environnement` (`INTERIEUR`/`EXTERIEUR`/`MIXTE`),
`mode_pose` (9 valeurs), `nombre_faces`, `poids_kg`, accessibilité PMR
(`hauteur_pose_pmr_mm`, `distance_visibilite_m`, `distance_lisibilite_m`,
`hauteur_caractere_min_mm`, `contraste_min_pct`, `braille_obligatoire`…),
feu (`classement_feu`, `indice_ip`, `indice_ik`), électricité
(`type_eclairage`, `specs_electriques`), `est_modulable`,
`systeme_actualisation`, `prix_unitaire_ref_ht`, `eco_conception`,
`ifc_class`, `famille_bim_ref`, modèle 3D (`modele_3d_obj`,
`modele_3d_palette`, `modele_3d_meta`), `parent_element_id` (auto-FK pour les
variantes), `projet_id` (FK, `NULL` = catalogue global).

**`implantations`** — `projet_id` (FK), `element_id` (FK), `plan_id`,
`code_implantation` (unique par projet), `niveau`, `zone`, `localisation`,
`quantite` (≥ 0), `couleurs_appliquees` (JSONB), `contenu_specifique` (JSONB),
`cartouche_bat` (JSONB), `hauteur_pose_reelle_mm`, `coord_x` / `coord_y` /
`coord_z` (`NUMERIC(12,3)`), `angle_deg`, `statut`.
Contrainte clé : FK composite `(plan_id, projet_id) → plans(id, projet_id)` —
une implantation ne peut jamais pointer vers un plan d'un autre projet.

**Vues SQL** exploitées par l'export Excel et les synthèses :

- `v_implantations_detail`
- `v_synthese_quantitatif_projet`
- `v_synthese_par_plan`

### 8.4 Flux IA

Quatre scénarios, tous pilotables en mode **copier / coller** (aucun appel
serveur : le prompt est affiché, l'utilisateur colle la réponse) :

| Scénario | Prompt | Sortie attendue |
| :--- | :--- | :--- |
| Enrichissement d'un import YAML | `SYSTEM_PROMPT` (JSON strict) | 4 champs normalisés par élément |
| Analyse d'un document PDF | `app/analyse_element.md` | JSON de fiche élément |
| Génération d'implantations | `app/add_elements.md` | YAML (référence, objectif, x, y, hauteur, angle, justification) |
| Maquette 3D | `app/gen_3d.md` | JSON de primitives (1 à 24 boîtes) |

Fournisseurs d'IA textuels : **DeepSeek** (API compatible OpenAI) et **Claude**
(Anthropic), via `app/services/ai_client.py`. Fournisseurs de **vision** :
Claude, toute API compatible OpenAI (`VISION_BASE_URL`) et Gemini.

### 8.5 Stockage des fichiers

| Dossier | Contenu |
| :--- | :--- |
| `storage/pdfs/{projet_id}/` | PDF originaux (uuid) |
| `storage/plans/{projet_id}/` | Plans PNG haute résolution (`{uuid}_page_{n}.png`) |
| `storage/thumbs/{projet_id}/` | Miniatures JPEG (`{uuid}_page_{n}.jpg`) |
| `storage/ai_settings.json` | Configuration IA persistée |

Les URL servies sont relatives (`/static/plans/…`) et le montage `StaticFiles`
gère le cache. La suppression d'un projet n'efface pas les fichiers sur disque :
c'est un point d'attention connu (voir *Perspectives* du cahier des charges).

---

## 9. Référence de l'API REST

Toutes les routes sont préfixées par `/api`.

### Projets

| Méthode | Route | Description |
| :--- | :--- | :--- |
| `GET` | `/api/projets` | Liste des projets |
| `GET` | `/api/projets/{id}` | Détail d'un projet |
| `POST` | `/api/projets` | Création |
| `PUT` | `/api/projets/{id}` | Mise à jour |
| `DELETE` | `/api/projets/{id}` | Suppression (`204`) |

### Plans

| Méthode | Route | Description |
| :--- | :--- | :--- |
| `GET` | `/api/projets/{projet_id}/plans` | Plans du projet |
| `GET` | `/api/plans/{id}` | Détail d'un plan |
| `POST` | `/api/projets/{projet_id}/plans/upload-pdf` | Import PDF (`multipart` : `file`, `prefixe_code`, `niveau_defaut`, `dpi`) |
| `PATCH` | `/api/plans/{id}` | Métadonnées (`code_plan`, `niveau`, `batiment_zone`, `intitule`) |
| `GET` | `/api/plans/{id}/thumbnail` | Miniature JPEG (générée à la demande si absente) |

### Catalogue

| Méthode | Route | Description |
| :--- | :--- | :--- |
| `GET` | `/api/elements` | Liste paginée (`page`, `page_size`, `categorie`, `code_support`, `environnement`, `search`, `projet_id`) |
| `GET` | `/api/elements/categories` | Catégories disponibles |
| `GET` | `/api/elements/{id}` | Détail d'un élément |
| `POST` | `/api/elements` | Création manuelle |
| `PATCH` | `/api/elements/{id}` | Mise à jour |
| `DELETE` | `/api/elements/{id}` | Suppression (cascade sur les implantations) |
| `POST` | `/api/elements/import-yaml` | Import YAML (`file`, `use_ai_enrichment`) |
| `POST` | `/api/elements/import-document` | Import depuis un PDF |
| `POST` | `/api/elements/analyze-image` | Analyse d'une photo |
| `POST` | `/api/elements/analyze-document` | Analyse d'un document |
| `POST` | `/api/elements/document-prompt` | Rend le prompt IA du document |
| `POST` | `/api/elements/parse-analysis-yaml` | Normalise une réponse IA |
| `POST` | `/api/elements/import-analysis-yaml` | Crée un élément depuis une réponse IA |
| `POST` | `/api/elements/{id}/duplicate` | Duplication avec variation |
| `GET` | `/api/elements/vision-status` | Fournisseur de vision disponible |
| `GET` | `/api/elements/document-status` | État de l'analyse de document |
| `GET` | `/api/elements/modele-3d-status` | État de la génération 3D |
| `GET` | `/api/elements/{id}/modele-3d` | Maillage OBJ de l'élément |
| `POST` | `/api/elements/{id}/modele-3d` | Génération du modèle 3D |
| `GET` | `/api/elements/{id}/modele-3d/prompt` | Prompt 3D (mode manuel) |
| `POST` | `/api/elements/{id}/modele-3d/apply` | Applique une maquette 3D |
| `POST` | `/api/elements/{id}/modele-3d/upload` | Import d'un OBJ |
| `DELETE` | `/api/elements/{id}/modele-3d` | Suppression du modèle 3D |

### Implantations

| Méthode | Route | Description |
| :--- | :--- | :--- |
| `GET` | `/api/projets/{projet_id}/implantations` | Liste (`plan_id`, pagination) |
| `POST` | `/api/projets/{projet_id}/implantations` | Création |
| `PATCH` | `/api/implantations/{id}` | Mise à jour |
| `POST` | `/api/implantations/{id}/duplicate` | Duplication |
| `DELETE` | `/api/implantations/{id}` | Suppression (`204`) |
| `POST` | `/api/projets/{projet_id}/implantations/generate-ai` | Génération IA |
| `POST` | `/api/projets/{projet_id}/implantations/ai-prompt` | Prompt IA (mode manuel) |
| `POST` | `/api/projets/{projet_id}/implantations/ai-apply` | Application d'une réponse IA |

### Exports, paramètres, administration

| Méthode | Route | Description |
| :--- | :--- | :--- |
| `GET` | `/api/projets/{projet_id}/export-excel` | Classeur `.xlsx` (3 onglets) |
| `GET` | `/api/plans/{plan_id}/export-svg` | Plan annoté SVG (`fond`, `y_axis`, `statuts`) |
| `GET` | `/api/settings/ai` | Configuration IA courante |
| `PUT` | `/api/settings/ai` | Mise à jour de la configuration IA |
| `GET` | `/api/admin/database` | Informations base + compteurs |
| `GET` | `/api/admin/backup` | Sauvegarde ZIP |
| `POST` | `/api/admin/restore` | Restauration depuis une ZIP |
| `GET` | `/api/health` | État base + tables + vues |

---

## 10. Tests

### Backend

```bash
cd server
pytest                    # suite complète
pytest tests/test_pdf_service.py -v
pytest -k "yaml or svg"   # sélection
```

La suite utilise `pytest.ini` (`pythonpath = .`, `testpaths = tests`). Les tests
d'intégration (`tests/test_db_integration.py`) requièrent une base accessible ;
ils sont ignorés si `TEST_DATABASE_URL` n'est pas renseigné.

### Frontend

```bash
cd client
npm test
```

Vitest via `ng test` ; les specs existent pour le contexte projet, la charte,
la 3D et les utilitaires HTTP.

---

## 11. Dépannage

| Symptôme | Cause probable | Solution |
| :--- | :--- | :--- |
| `401`/`500` au chargement | Base injoignable | Vérifier `DATABASE_URL`, `pg_isready`, `python scripts/check_db.py` |
| `{"detail": "plan not found"}` | Plan supprimé ou mauvais `id` | Recharger la liste des plans |
| Écran *Plans* redirigé vers *Projets* | Aucun projet actif | Sélectionner un projet dans la barre d'outils |
| Import YAML sans enrichissement IA | Clé API absente ou échec réseau | Vérifier `AI_PROVIDER` et la clé ; l'import se termine malgré tout, avec avertissement |
| `503` sur l'analyse d'image | `VISION_PROVIDER` vide ou clé absente | Renseigner `VISION_PROVIDER` / `VISION_API_KEY` / `VISION_BASE_URL` |
| PDF refusé à l'upload | Extension ou taille | Seuls les `.pdf` sont acceptés ; max `MAX_PDF_MB` / `MAX_PDF_PAGES` |
| Erreur CORS | `CORS_ORIGINS` ne contient pas l'origine du front | Ajouter l'URL (ex. `http://localhost:4200`) |
| Miniatures absentes | Dossier de stockage non créé | `settings.ensure_storage()` crée `pdfs/`, `plans/`, `thumbs/` au démarrage |
| Réponses de tests en échec | Environment sans accès base ou sans clé IA | Les tests d'intégration et IA nécessitent la configuration correspondante |

---

## 12. Sécurité

- **Secrets hors dépôt** : `.env` est ignoré par Git ; seul `.env.example` est
  versionné. Ne jamais commiter de clé API.
- **Validation des uploads** : extension vérifiée, taille bornée, en-tête PDF
  contrôlé (`%PDF-`), noms de fichiers non utilisés pour construire des chemins.
- **Injection SQL** : requêtes paramétrées SQLAlchemy exclusivement.
- **Exposition des clés IA** : stockées côté serveur, jamais dans le front.
- **Mots de passe masqués** : l'endpoint d'administration rend l'URL de connexion
  avec `hide_password=True`.
- **Limites d'export** : taille maximale de l'archive de restauration contrôlée
  (200 Mo).

> **Point d'attention** : l'application ne comporte pas encore
> d'authentification ni de gestion des rôles. Elle est prévue pour un réseau
> interne de bureau d'études. Le durcissement (authentification, autorisation,
> multi-tenancy, file de tâches) figure dans les perspectives du cahier des
> charges.

---

## 13. Règles de contribution

1. **Backend** — PEP 8, annotations de type, `from __future__ import annotations`
   en tête de module. Toute logique métier va dans `services/`, testé par
   pytest. Les schémas Pydantic sont mis à jour avec les routes.
2. **Frontend** — Standalone components, `OnPush`, Signals, `inject()`,
   control flow natif (`@if`/`@for`). Un dossier par *feature*, un dossier par
   *shared* composant. Template dans un fichier `.html` séparé.
3. **Base de données** — toute évolution du schéma doit être rétrocompatible et
   accompanied d'un script dans `db/migrations/`.
4. **IA** — les prompts restent dans des fichiers `.md` versionnés
   (`analyse_element.md`, `add_elements.md`, `gen_3d.md`) et le mode
   copier / coller doit rester fonctionnel sans aucune clé API.
5. **Commits** — messages explicites, un sujet functional par commit.

---

## Annexes

- [`cahier_des_charges_application_de_gestion_signal_tique.md`](cahier_des_charges_application_de_gestion_signal_tique.md) — cahier des charges technique
- [`server/.env.example`](server/.env.example) — variables d'environnement
- [`db/init.sql`](db/init.sql) — schéma SQL complet
- [`client/README.md`](client/README.md) — notes propres au frontend
