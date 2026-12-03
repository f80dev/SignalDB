# Cahier des Charges Technique — Application Web de Gestion Signalétique

> **Destinataire :** Agent IA de codage autonome  
> **Objectif :** Concevoir et implémenter une application web full-stack de gestion de projets signalétiques, d'implantation interactive sur plans haute résolution, d'enrichissement de catalogue par IA et d'export Excel.

---

## 1. Vue d'Ensemble et Stack Technologique

L'application repose sur une architecture découplée en trois couches :

| Couche | Technologie | Versions / Outils imposés | Emplacement |
| :--- | :--- | :--- | :--- |
| **Frontend** | Angular + Angular Material | **Angular 22** & **Angular Material 22** (Standalone Components, Signals, `@if`/`@for`) | `./client` |
| **Backend** | Python + FastAPI | Python 3.12+, FastAPI, SQLAlchemy 2.0 (async ou sync avec `psycopg`), Pydantic v2, PyMuPDF (`fitz`), `openpyxl`, `pyyaml` | `./server` |
| **IA / LLM** | DeepSeek ou Claude | SDK officiel `anthropic` et/ou `openai` (compatible DeepSeek API), sélectionnable via variable d'environnement | `./server/app/services/ai_service.py` |
| **Base de données** | PostgreSQL | **PostgreSQL 17** (déjà configurée via `docker-compose.yml` et `init.sql`) | `./db` |

---

## 2. Arborescence Cible du Projet

L'agent IA devra respecter l'organisation suivante :

```text
.
├── docker-compose.yml              # Existant (PostgreSQL 17)
├── db/
│   ├── init.sql                    # Existant (Schéma SQL complet)
│   └── elements_signaletique_hopital.yaml  # Existant (Données YAML source)
├── storage/                        # Volume local pour les fichiers uploadés et générés
│   ├── pdfs/                       # PDFs originaux déposés
│   └── plans/                      # Images haute résolution (PNG/WebP) issues du découpage
├── server/                         # Backend FastAPI
│   ├── requirements.txt
│   ├── .env.example
│   └── app/
│       ├── main.py
│       ├── config.py
│       ├── database.py
│       ├── models/                 # Modèles SQLAlchemy alignés sur init.sql
│       ├── schemas/                # Schémas Pydantic v2
│       ├── routers/                # Endpoints REST (projets, plans, elements, implantations, exports)
│       └── services/
│           ├── pdf_service.py      # Découpage PDF -> Images HR
│           ├── yaml_service.py     # Parsing YAML + appel IA
│           ├── ai_service.py       # Abstraction DeepSeek / Claude
│           └── excel_service.py    # Génération classeurs .xlsx
└── client/                         # Frontend Angular 22 + Angular Material 22
    ├── angular.json
    ├── package.json
    └── src/
        └── app/
            ├── core/               # Services API, modèles TS, interceptors
            ├── features/
            │   ├── projets/        # Liste & création de projets
            │   ├── plans/          # Upload PDF, galerie des plans générés
            │   ├── catalogue/      # Table elements_signaletique, import YAML, duplication
            │   └── implantation/   # Écran interactif de pose sur plan (Canvas/SVG)
            └── shared/             # Composants réutilisables (dialogs, loaders, etc.)
```

---

## 3. Base de Données PostgreSQL (Existant)

La base de données `signaldb` est définie dans `docker-compose.yml` (port `5432`, user `hhoareau`, db `signaldb`) et initialisée par `db/init.sql`. **Ne pas modifier la structure existante sans migration rétrocompatible.**

### Tables principales à mapper :
1. **`projets`** : `id`, `reference_affaire` (UNIQUE), `nom`, `objet`, `adresse`, `client_groupe`, `client_entite`, `maitrise_oeuvre`, `fabricant` (JSONB), `nuancier_charte` (JSONB), `metadonnees_dossier` (JSONB).
2. **`plans`** : `id`, `projet_id` (FK), `code_plan`, `indice`, `niveau`, `batiment_zone`, `intitule`, `fichier_source`, `format_fichier`, `url_fichier`, `emprise_cad_svg` (JSONB : stocker `{"width": px, "height": px, "dpi": 300}`), `est_actif`.
   - *Contrainte :* `UNIQUE (projet_id, code_plan, indice)` et `UNIQUE (id, projet_id)`.
3. **`elements_signaletique`** : Catalogue réutilisable indépendant des projets.
   - Clés clés : `id`, `parent_element_id` (self-FK pour les duplications/variantes), `code_element` (UNIQUE), `code_support`, `categorie`, `titre`, `support_materiau`, `decoration_standard`, `dimensions_mm` (JSONB), `typographie_standard`, `fixation_standard`, `environnement` (`INTERIEUR`/`EXTERIEUR`/`MIXTE`), `mode_pose` (`MURAL`, `DRAPEAU`, `SUSPENDU`, `AUTOPORTANT`, `VITROPHANIE`, `SOL`, `PLAFOND`, `FACADE`, `MAIN_COURANTE`), `hauteur_pose_pmr_mm`, `prix_unitaire_ref_ht`, etc.
4. **`implantations`** : Liaison `projet_id` ↔ `element_id` ↔ `plan_id`.
   - Clés clés : `code_implantation` (UNIQUE par projet), `quantite`, `couleurs_appliquees` (JSONB), `contenu_specifique` (JSONB : texte d'étiquette, toponymie), `hauteur_pose_reelle_mm`, `coord_x`, `coord_y`, `angle_deg`, `statut`.
   - *Contrainte critique :* FK composite `(plan_id, projet_id) REFERENCES plans(id, projet_id)`.
5. **Vues SQL existantes à exploiter pour l'export Excel et les tableaux de bord :**
   - `v_implantations_detail`
   - `v_synthese_quantitatif_projet`
   - `v_synthese_par_plan`

---

## 4. Spécifications Backend (Python / FastAPI)

### 4.1 Configuration & Variables d'environnement (`server/.env`)
```env
DATABASE_URL=postgresql+psycopg://hhoareau:CHANGE_ME_DB_PASSWORD@localhost:5432/signaldb
STORAGE_DIR=../storage
AI_PROVIDER=deepseek          # Valeurs acceptées : "deepseek" | "claude"
DEEPSEEK_API_KEY=sk-...
DEEPSEEK_MODEL=deepseek-chat
ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-3-5-sonnet-latest
PDF_RENDER_DPI=300
CORS_ORIGINS=http://localhost:4200
```

### 4.2 Endpoints API REST

#### A. Projets (`/api/projets`)
- `GET /api/projets` : Liste tous les projets.
- `GET /api/projets/{id}` : Détail d'un projet.
- `POST /api/projets` : Crée un nouveau projet dans `projets`.
- `PUT /api/projets/{id}` / `DELETE /api/projets/{id}` : Mise à jour / suppression.

#### B. Plans & Découpage PDF Haute Résolution (`/api/projets/{projet_id}/plans`)
- `GET /api/projets/{projet_id}/plans` : Liste les plans rattachés au projet.
- `POST /api/projets/{projet_id}/plans/upload-pdf` :
  - **Entrée :** `multipart/form-data` contenant le fichier PDF + métadonnées optionnelles (`prefixe_code`, `niveau_defaut`, `dpi` par défaut `300`).
  - **Traitement (`pdf_service.py`) :**
    1. Sauvegarde le PDF original dans `storage/pdfs/{projet_id}/`.
    2. Ouvre le PDF avec **PyMuPDF (`fitz`)**.
    3. Pour chaque page $p \in [1, N]$ :
       - Rendu en très haute résolution (`matrix = fitz.Matrix(dpi/72, dpi/72)`, par défaut 300 DPI).
       - Sauvegarde en image PNG (ou WebP sans perte) dans `storage/plans/{projet_id}/{uuid}_page_{p}.png`.
       - Insère une ligne dans la table `plans` avec :
         - `code_plan` : ex. `PLAN-P01`, `PLAN-P02` (unique dans le projet)
         - `niveau` : extrait si possible ou `NIVEAU_{p}` (modifiable ensuite par l'utilisateur)
         - `intitule` : `{nom_fichier_pdf} - Page {p}`
         - `format_fichier` : `"PNG"`
         - `url_fichier` : chemin relatif servi en statique via FastAPI (`StaticFiles` sur `/static/plans`)
         - `emprise_cad_svg` : `{"width": img_width, "height": img_height, "dpi": dpi}`
  - **Sortie :** Liste des plans créés en base.
- `PATCH /api/plans/{plan_id}` : Permet de renommer `code_plan`, `niveau`, `batiment_zone`, `intitule`.

#### C. Catalogue Signalétique & Import YAML enrichi par IA (`/api/elements`)
- `GET /api/elements` : Liste paginée/filtrable des `elements_signaletique` (filtres : `categorie`, `code_support`, `search`).
- `POST /api/elements` : Création manuelle d'un élément.
- `POST /api/elements/import-yaml` :
  - **Entrée :** Upload du fichier `.yaml` (format identique à `db/elements_signaletique_hopital.yaml`) + booléen `use_ai_enrichment: bool = True`.
  - **Traitement (`yaml_service.py` + `ai_service.py`) :**
    1. Parse le YAML avec `yaml.safe_load()`.
    2. Extrait la liste `bons_a_tirer`.
    3. Pour chaque entrée BAT, construit le mapping vers les colonnes de `elements_signaletique` (`code_element` ex. `"BAT-010"`, `code_support`, `categorie`, `titre`, `support_materiau`, `decoration_standard`, `dimensions_mm`, `typographie_standard`, `fixation_standard`).
    4. **Enrichissement IA (DeepSeek / Claude) :** Si activé, envoie par lots (batchs de 5 à 10 items) les spécifications techniques brutes au LLM avec un prompt structuré (JSON Schema strict) pour déduire les champs normalisés absents ou textuels dans le YAML :
       - `environnement` (`INTERIEUR` | `EXTERIEUR` | `MIXTE`)
       - `mode_pose` (strictement parmi l'ENUM SQL : `MURAL`, `DRAPEAU`, `SUSPENDU`, `AUTOPORTANT`, `VITROPHANIE`, `SOL`, `PLAFOND`, `FACADE`, `MAIN_COURANTE`)
       - `hauteur_pose_pmr_mm` (entier extrait des textes de localisation)
       - `est_modulable` (booléen)
    5. Effectue un `UPSERT` (`INSERT ... ON CONFLICT (code_element) DO UPDATE`) dans `elements_signaletique`.
  - **Sortie :** Rapport d'import (`created`, `updated`, `errors`, liste des éléments traités).

#### D. Duplication d'Élément avec Variation (`/api/elements/{id}/duplicate`)
- `POST /api/elements/{id}/duplicate` :
  - **Entrée (JSON) :**
    ```json
    {
      "new_code_element": "BAT-050-CH101",
      "variations": {
        "titre": "PORTE CHAMBRE 101",
        "decoration_standard": "Texte : Chambre 101",
        "dimensions_mm": { "hauteur_chiffres_mm": 65 }
      },
      "batch_variations": [
        { "suffixe_code": "101", "champ": "titre", "valeur": "Chambre 101" },
        { "suffixe_code": "102", "champ": "titre", "valeur": "Chambre 102" }
      ]
    }
    ```
  - **Traitement :**
    - Clone toutes les propriétés de l'élément source.
    - Renseigne `parent_element_id = source.id`.
    - Applique les variations demandées (unitaire ou en lot).
    - Vérifie l'unicité de `code_element`.
  - **Sortie :** Le ou les nouveaux éléments créés.

#### E. Implantations sur Plan (`/api/projets/{projet_id}/implantations`)
- `GET /api/projets/{projet_id}/implantations?plan_id={plan_id}` : Liste les implantations d'un projet (filtrable par plan), enrichies des infos de `elements_signaletique`.
- `POST /api/projets/{projet_id}/implantations` : Crée une implantation lors du dépôt d'un élément sur un plan (`element_id`, `plan_id`, `coord_x`, `coord_y`, `angle_deg`, `quantite`, `contenu_specifique`, `zone`, `localisation`, `statut`). Génère automatiquement `code_implantation` si non fourni (ex. `{ref_affaire}-{code_element}-{seq}`).
- `PATCH /api/implantations/{id}` : Met à jour la position (`coord_x`, `coord_y`, `angle_deg`), le texte d'étiquette (`contenu_specifique`), la quantité ou le statut.
- `POST /api/implantations/{id}/duplicate` : Duplique une implantation existante sur le même plan (avec léger décalage `coord_x + 20`, `coord_y + 20`) en faisant varier une caractéristique (ex. texte d'étiquette dans `contenu_specifique`).
- `DELETE /api/implantations/{id}` : Supprime une implantation.

#### F. Export Excel (`/api/projets/{projet_id}/export-excel`)
- `GET /api/projets/{projet_id}/export-excel` :
  - **Traitement (`excel_service.py`) :** Interroge les 3 vues SQL pour le `projet_id` donné et génère un fichier `.xlsx` en mémoire avec `openpyxl` contenant 3 onglets mis en forme (en-têtes figés, filtres automatiques, largeurs de colonnes ajustées) :
    1. **Détail Implantations** (source : `v_implantations_detail` + `contenu_specifique`).
    2. **Synthèse Quantitative** (source : `v_synthese_quantitatif_projet`).
    3. **Synthèse par Plan** (source : `v_synthese_par_plan`).
  - **Sortie :** `StreamingResponse` avec `Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` et `Content-Disposition: attachment; filename="export_signaletique_{ref_affaire}.xlsx"`.

---

## 5. Spécifications Frontend (Angular 22 + Angular Material 22)

### 5.1 Conventions Angular 22
- Utiliser exclusivement des **Standalone Components**.
- Gestion d'état réactive via **Angular Signals** (`signal`, `computed`, `effect`, `input`, `output`).
- Injection de dépendances via `inject()`.
- Nouveau control flow natif (`@if`, `@for`, `@switch`, `@defer`).
- Design basé sur **Angular Material 22** (Material 3 / M3 theme, `MatSidenav`, `MatToolbar`, `MatTable`, `MatDialog`, `MatSnackBar`, `MatFormField`, `MatTabs`, `MatChip`).

### 5.2 Navigation et Écrans

L'application dispose d'une barre de navigation supérieure affichant le **Projet Actif** (sélecteur déroulant) et d'un menu latéral donnant accès aux 4 modules :

#### 1. Gestion des Projets (`/projets`)
- Tableau Material listant les projets existants (`reference_affaire`, `nom`, `client_groupe`, `maitrise_oeuvre`).
- Bouton **"Nouveau Projet"** ouvrant un `MatDialog` avec formulaire réactif (validation des champs requis : `reference_affaire`, `nom`).
- Action **"Sélectionner"** pour définir le projet actif dans un service global (`ProjectContextService` basé sur Signals).
- Bouton **"Exporter Excel"** directement accessible sur chaque projet ou dans la barre d'outils du projet actif.

#### 2. Gestion des Plans & Import PDF (`/plans`)
- Zone de **Drag & Drop** pour déposer un fichier `.pdf`.
- Indicateur de progression (`MatProgressBar`) pendant le découpage haute résolution côté backend.
- Grille de cartes (`MatCard`) affichant les miniatures des plans générés avec :
  - Édition rapide des métadonnées (`code_plan`, `niveau`, `intitule`).
  - Bouton **"Ouvrir l'éditeur d'implantation"** redirigeant vers `/implantation/:planId`.

#### 3. Catalogue Signalétique, Import YAML & Duplication (`/catalogue`)
- **Import YAML :** Bouton **"Importer un fichier YAML"** (avec toggle *"Enrichissement IA via DeepSeek/Claude"*). Affiche un résumé des éléments créés/mis à jour.
- **Tableau du catalogue :** Recherche plein texte, filtres par `categorie` et `environnement`, pagination (`MatPaginator`).
- **Duplication avec variation :** Sur chaque ligne, un bouton **"Dupliquer avec variation"** ouvre une modale dédiée permettant :
  - **Mode simple :** Modifier le `code_element` et une ou plusieurs caractéristiques (ex. `titre`, `decoration_standard`, texte d'étiquette, couleur, dimensions).
  - **Mode série (Batch) :** Générer plusieurs variantes d'un coup (ex. préfixe `"Chambre "` de `101` à `120` ou liste de libellés séparés par des sauts de ligne).
  - Affiche clairement le lien de parenté (`parent_element_id`) dans le tableau.

#### 4. Écran d'Implantation Interactive sur Plan (`/implantation/:planId`)
C'est l'écran cœur de métier, organisé en 3 zones :
- **Panneau Gauche (Catalogue) :** Liste filtrable des `elements_signaletique` avec recherche rapide. Chaque élément est draggable (ou cliquable pour passer en mode "Pose").
- **Zone Centrale (Visionneuse Haute Résolution) :**
  - Affiche l'image haute résolution du plan (via `<svg>` ou Canvas interactif type `panzoom` / Konva).
  - **Zoom fluide à la molette** et **Pan (déplacement)** par cliquer-glisser pour naviguer précisément dans les plans haute résolution.
  - **Dépôt d'élément :** Glisser-déposer un élément du panneau gauche sur le plan (ou cliquer sur le plan en mode pose) convertit les coordonnées écran en coordonnées intrinsèques du plan `(coord_x, coord_y)` et appelle `POST /api/projets/{id}/implantations`.
  - **Marqueurs visuels :** Affiche des pastilles/icônes colorées avec le `code_support` et un indicateur d'orientation (`angle_deg`). Possibilité de déplacer un marqueur existant (drag & drop sur le plan -> `PATCH`).
- **Panneau Droit (Propriétés de l'Implantation sélectionnée) :**
  - Formulaire d'édition de l'implantation sélectionnée : `code_implantation`, `quantite`, `zone`, `localisation`, `angle_deg` (slider 0-360°), `hauteur_pose_reelle_mm`, `statut`, et **texte d'étiquette / contenu spécifique** (`contenu_specifique.texte`).
  - Bouton **"Dupliquer cette implantation (varier l'étiquette)"** pour poser rapidement une variante similaire sur le plan.
  - Bouton **"Supprimer"**.

---

## 6. Règles Métier et Contraintes Techniques

1. **Intégrité Référentielle :** Toujours respecter la contrainte composite `fk_implantations_plan_meme_projet` : une implantation ne peut jamais être liée à un plan d'un autre projet.
2. **Performance des Plans HR :** Les images générées à 300 DPI peuvent peser plusieurs Mo. Le backend doit servir les fichiers avec des en-têtes de cache (`Cache-Control`), et le frontend doit gérer le zoom/pan via transformations CSS/SVG GPU-accélérées (`transform: translate(...) scale(...)`) sans recalculer le DOM.
3. **Résilience IA :** Si la clé API DeepSeek ou Claude est absente ou échoue, l'import YAML doit basculer proprement sur un parsing déterministe (fallback sans erreur bloquante) et prévenir l'utilisateur dans la réponse API.
4. **Sécurité & Validation :** Valider les extensions et tailles de fichiers uploadés (`.pdf`, `.yaml`/`.yml`). Utiliser les requêtes paramétrées SQLAlchemy pour éviter toute injection SQL.

---

## 7. Plan d'Implémentation Séquentiel pour l'Agent IA

L'agent IA devra exécuter les étapes suivantes dans l'ordre et valider chaque étape avant de passer à la suivante :

1. **Étape 1 — Environnement & Base de données :**
   - Vérifier que PostgreSQL tourne via `docker-compose up -d` et que `db/init.sql` est appliqué.
2. **Étape 2 — Backend FastAPI (Socle & CRUD) :**
   - Initialiser `server/` avec `requirements.txt`, `database.py`, modèles SQLAlchemy et schémas Pydantic.
   - Implémenter les CRUD `projets`, `plans`, `elements_signaletique` et `implantations`.
3. **Étape 3 — Services Métier Backend :**
   - Implémenter `pdf_service.py` (PyMuPDF 300 DPI) et tester le découpage d'un PDF multi-pages.
   - Implémenter `ai_service.py` (factory DeepSeek/Claude) et `yaml_service.py`, puis tester l'import de `db/elements_signaletique_hopital.yaml`.
   - Implémenter l'endpoint de duplication avec variation (`/duplicate`).
   - Implémenter `excel_service.py` basé sur les 3 vues SQL.
4. **Étape 4 — Frontend Angular 22 + Angular Material 22 :**
   - Initialiser le projet dans `client/` (`ng new client` en Angular 22 + `ng add @angular/material`).
   - Configurer le proxy ou CORS vers `http://localhost:8000`.
   - Développer les modules dans l'ordre : `projets` → `plans` → `catalogue` (import YAML + duplication) → `implantation` (éditeur interactif Zoom/Pan/Drag&Drop) → bouton Export Excel.
5. **Étape 5 — Tests & Vérification End-to-End :**
   - Vérifier le parcours complet : Création projet → Upload PDF → Import YAML → Duplication avec variation → Pose sur plan → Export Excel.