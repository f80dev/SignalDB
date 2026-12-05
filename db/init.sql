-- ==============================================================================
-- SCHÉMA POSTGRESQL — BASE DE DONNÉES SIGNALÉTIQUE MULTI-PROJETS & MULTI-PLANS
-- ==============================================================================

BEGIN;

-- 1. CATALOGUE DES ÉLÉMENTS SIGNALÉTIQUES
--    `projet_id` rattache un élément au projet qui l'a créé (NULL = catalogue global).
CREATE TABLE IF NOT EXISTS elements_signaletique (
                                                     id                          SERIAL PRIMARY KEY,
                                                     parent_element_id           INTEGER REFERENCES elements_signaletique(id) ON DELETE SET NULL,
    projet_id                   INTEGER,                    -- Projet de rattachement (NULL = catalogue global)
    code_element                VARCHAR(60)  NOT NULL UNIQUE,   -- ex: "BAT-040", "BAT-040-BLANC"
    code_support                VARCHAR(30),                    -- ex: "E", "RL", "Is", "LT", "PM"
    categorie                   VARCHAR(120) NOT NULL,          -- ex: "Signalétique extérieure"
    titre                       VARCHAR(255) NOT NULL,          -- ex: "BALISES DIRECTIONNELLES"

-- Matériaux & géométrie
    support_materiau            TEXT,
    decoration_standard         TEXT,
    dimensions_mm               JSONB        DEFAULT '{}'::jsonb,
    typographie_standard        VARCHAR(120),
    fixation_standard           TEXT,
    description_support         TEXT,                          -- Description libre du support (nature, finition, usage)
    couleurs_ref                JSONB        DEFAULT '[]'::jsonb, -- Ensemble de couleurs associées : [{"nom","hex","reference"}]
    images_ref                  JSONB        DEFAULT '[]'::jsonb, -- Ensemble d'images associées : [{"nom","chemin","format","variante"}]
    environnement               VARCHAR(20)  DEFAULT 'INTERIEUR'
    CHECK (environnement IN ('INTERIEUR', 'EXTERIEUR', 'MIXTE')),
    mode_pose                   VARCHAR(40)
    CHECK (mode_pose IN ('MURAL', 'DRAPEAU', 'SUSPENDU', 'AUTOPORTANT', 'VITROPHANIE', 'SOL', 'PLAFOND', 'FACADE', 'MAIN_COURANTE')),
    nombre_faces                SMALLINT     DEFAULT 1 CHECK (nombre_faces >= 1),
    poids_kg                    NUMERIC(8,2) CHECK (poids_kg >= 0),

    -- Lisibilité, ergonomie & accessibilité (PMR / NF P96-105)
    hauteur_pose_pmr_mm         INTEGER,                        -- ex: 1600, 1200, 1100, 2200
    distance_visibilite_m       NUMERIC(5,2),
    distance_lisibilite_m       NUMERIC(5,2),
    hauteur_caractere_min_mm    INTEGER,
    contraste_min_pct           SMALLINT     DEFAULT 70 CHECK (contraste_min_pct BETWEEN 0 AND 100),
    braille_obligatoire         BOOLEAN      DEFAULT FALSE,
    relief_tactile              BOOLEAN      DEFAULT FALSE,
    doublage_sonore             BOOLEAN      DEFAULT FALSE,
    photoluminescent            BOOLEAN      DEFAULT FALSE,

    -- Sécurité, durabilité & entretien
    classement_feu              VARCHAR(30),                    -- ex: "M1", "B-s1,d0", "A1"
    indice_ip                   VARCHAR(10),                    -- ex: "IP65", "IP54"
    indice_ik                   VARCHAR(10),                    -- ex: "IK10", "IK08"
    traitements_surface         JSONB        DEFAULT '[]'::jsonb,
    resistance_desinfection     BOOLEAN      DEFAULT FALSE,

    -- Éclairage, numérique & structure extérieure
    type_eclairage              VARCHAR(30)  DEFAULT 'AUCUN'
    CHECK (type_eclairage IN ('AUCUN', 'RETROECLAIRE_LED', 'ECLAIRE_FACE', 'ECLAIRE_TRANCHE', 'ECRAN_DYNAMIQUE')),
    specs_electriques           JSONB        DEFAULT '{}'::jsonb,
    note_calcul_requise         BOOLEAN      DEFAULT FALSE,
    specs_structure             JSONB        DEFAULT '{}'::jsonb,

    -- Évolutivité & maintenance
    est_modulable               BOOLEAN      DEFAULT FALSE,
    systeme_actualisation       VARCHAR(80),
    garantie_ans                SMALLINT     DEFAULT 2 CHECK (garantie_ans >= 0),

    -- Fournisseur, chiffrage, RSE & interopérabilité BIM/3D
    fabricant_defaut            VARCHAR(120),
    gamme_reference             VARCHAR(120),
    prix_unitaire_ref_ht        NUMERIC(10,2) CHECK (prix_unitaire_ref_ht >= 0),
    eco_conception              JSONB        DEFAULT '{}'::jsonb,
    ifc_class                   VARCHAR(60)  DEFAULT 'IfcSignType',
    famille_bim_ref             VARCHAR(150),
    modele_3d_ref               VARCHAR(255),
    modele_3d_obj               TEXT,                           -- Maillage 3D au format OBJ
    modele_3d_palette           JSONB        DEFAULT '{}'::jsonb, -- Couleur par pièce
    modele_3d_meta              JSONB        DEFAULT '{}'::jsonb, -- Fournisseur, modèle, notes

    created_at                  TIMESTAMPTZ  DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ  DEFAULT NOW()
    );

-- Ajout rétrocompatible des colonnes 3D sur une base déjà existante
ALTER TABLE elements_signaletique ADD COLUMN IF NOT EXISTS modele_3d_obj TEXT;
ALTER TABLE elements_signaletique ADD COLUMN IF NOT EXISTS modele_3d_palette JSONB DEFAULT '{}'::jsonb;
ALTER TABLE elements_signaletique ADD COLUMN IF NOT EXISTS modele_3d_meta JSONB DEFAULT '{}'::jsonb;

-- Ajout rétrocompatible des références charte (couleurs, images) et de la
-- description du support sur une base déjà existante
ALTER TABLE elements_signaletique ADD COLUMN IF NOT EXISTS description_support TEXT;
ALTER TABLE elements_signaletique ADD COLUMN IF NOT EXISTS couleurs_ref JSONB DEFAULT '[]'::jsonb;
ALTER TABLE elements_signaletique ADD COLUMN IF NOT EXISTS images_ref JSONB DEFAULT '[]'::jsonb;

-- 2. PROJETS (ÉTABLISSEMENT, CLIENT, CHARTE GRAPHIQUE)
CREATE TABLE IF NOT EXISTS projets (
                                       id                          SERIAL PRIMARY KEY,
                                       reference_affaire           VARCHAR(80)  NOT NULL UNIQUE,   -- ex: "788393"
    nom                         VARCHAR(255) NOT NULL,
    objet                       TEXT,
    adresse                     TEXT,
    client_groupe               VARCHAR(120),
    client_entite               VARCHAR(255),
    maitrise_oeuvre             VARCHAR(150),
    type_batiment               VARCHAR(30)  CHECK (type_batiment IN ('MAIRIE', 'HOPITAL', 'IMMEUBLE_BUREAUX', 'MUSEUM')),
    fabricant                   JSONB        DEFAULT '{}'::jsonb,
    nuancier_charte             JSONB        DEFAULT '{}'::jsonb,
    metadonnees_dossier         JSONB        DEFAULT '{}'::jsonb,
    created_at                  TIMESTAMPTZ  DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ  DEFAULT NOW()
    );

-- Ajout rétrocompatible de la colonne type_batiment sur une base déjà existante
ALTER TABLE projets ADD COLUMN IF NOT EXISTS type_batiment VARCHAR(30)
    CHECK (type_batiment IN ('MAIRIE', 'HOPITAL', 'IMMEUBLE_BUREAUX', 'MUSEUM'));

-- Ajout rétrocompatible du rattachement des éléments au projet
ALTER TABLE elements_signaletique ADD COLUMN IF NOT EXISTS projet_id INTEGER;
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'elements_signaletique_projet_id_fkey'
    ) THEN
        ALTER TABLE elements_signaletique
            ADD CONSTRAINT elements_signaletique_projet_id_fkey
            FOREIGN KEY (projet_id) REFERENCES projets (id) ON DELETE SET NULL;
    END IF;
END
$$;

-- 3. PLANS PAR NIVEAU / BÂTIMENT D'UN PROJET
CREATE TABLE IF NOT EXISTS plans (
                                     id                          SERIAL PRIMARY KEY,
                                     projet_id                   INTEGER      NOT NULL REFERENCES projets(id) ON DELETE CASCADE,
    code_plan                   VARCHAR(80)  NOT NULL,          -- ex: "CL200", "NZ204", "903-EXT"
    indice                      VARCHAR(20)  NOT NULL DEFAULT '00', -- ex: "H", "I", "00"
    niveau                      VARCHAR(50)  NOT NULL,          -- ex: "RDJ", "RdC", "N1", "N2", "N3", "EXT"
    batiment_zone               VARCHAR(80),                    -- ex: "Bâtiment A", "SSR", "Parvis"
    intitule                    VARCHAR(255) NOT NULL,          -- ex: "Niveau R.D.J", "NIVEAU 1"
    phase                       VARCHAR(30),                    -- ex: "ESQ", "DCE", "EXE", "DOE"
    emetteur                    VARCHAR(150),                   -- ex: "AIA Architectes"
    date_plan                   DATE,
    echelle                     VARCHAR(30),                    -- ex: "1:100", "1:200"
    fichier_source              VARCHAR(255),                   -- ex: "Plan niveau RDJ.pdf", "NAR_0_ARC.rvt"
    format_fichier              VARCHAR(20),                    -- ex: "PDF", "DWG", "RVT", "IFC", "SVG"
    url_fichier                 TEXT,                           -- Chemin local, Drive ou S3
    emprise_cad_svg             JSONB        DEFAULT '{}'::jsonb, -- ex: {"viewBox": "...", "unites": "m"}
    est_actif                   BOOLEAN      DEFAULT TRUE,      -- Indice courant du plan
    created_at                  TIMESTAMPTZ  DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ  DEFAULT NOW(),
    UNIQUE (projet_id, code_plan, indice),
    -- Contrainte technique permettant la FK composite (plan_id, projet_id) dans `implantations`
    UNIQUE (id, projet_id)
    );

-- 4. IMPLANTATIONS (TABLE DE LIAISON PROJET <-> ÉLÉMENT <-> PLAN CONCERNÉ)
CREATE TABLE IF NOT EXISTS implantations (
                                             id                          SERIAL PRIMARY KEY,
                                             projet_id                   INTEGER      NOT NULL REFERENCES projets(id) ON DELETE CASCADE,
    element_id                  INTEGER      NOT NULL REFERENCES elements_signaletique(id) ON DELETE RESTRICT,
    plan_id                     INTEGER,                        -- Plan du niveau concerné (nullable si non encore affecté)
    code_implantation           VARCHAR(100) NOT NULL,          -- Unique dans le projet (ex: "788393-040")
    niveau                      VARCHAR(50),                    -- Fallback si plan_id IS NULL (sinon hérité du plan)
    zone                        VARCHAR(80),                    -- ex: "Public", "Personnel", "Technique"
    localisation                TEXT,
    quantite                    INTEGER      NOT NULL DEFAULT 1 CHECK (quantite >= 0),
    couleurs_appliquees         JSONB        DEFAULT '[]'::jsonb,
    contenu_specifique          JSONB        DEFAULT '{}'::jsonb, -- Toponymie, textes, variantes, historique
    cartouche_bat               JSONB        DEFAULT '{}'::jsonb, -- Version, indice, date, fichiers sources
    hauteur_pose_reelle_mm      INTEGER,
    coord_x                     NUMERIC(12,3),                  -- Position X dans le repère du plan
    coord_y                     NUMERIC(12,3),                  -- Position Y dans le repère du plan
    coord_z                     NUMERIC(12,3),                  -- Altitude Z
    angle_deg                   NUMERIC(6,2) DEFAULT 0,         -- Orientation du support sur le plan (0..360°)
    statut                      VARCHAR(40)  DEFAULT 'BAT_VALIDE',
    created_at                  TIMESTAMPTZ  DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ  DEFAULT NOW(),
    UNIQUE (projet_id, code_implantation),
    -- Garantit qu'une implantation ne peut référencer qu'un plan appartenant au MÊME projet
    CONSTRAINT fk_implantations_plan_meme_projet
    FOREIGN KEY (plan_id, projet_id)
    REFERENCES plans (id, projet_id)
                                                                                                                      ON DELETE RESTRICT
    );

-- INDEX DE PERFORMANCE
CREATE INDEX IF NOT EXISTS idx_elements_categorie       ON elements_signaletique (categorie);
CREATE INDEX IF NOT EXISTS idx_elements_code_support    ON elements_signaletique (code_support);
CREATE INDEX IF NOT EXISTS idx_elements_env_pose        ON elements_signaletique (environnement, mode_pose);
CREATE INDEX IF NOT EXISTS idx_elements_feu             ON elements_signaletique (classement_feu);
CREATE INDEX IF NOT EXISTS idx_elements_modulable       ON elements_signaletique (est_modulable);
CREATE INDEX IF NOT EXISTS idx_elements_parent          ON elements_signaletique (parent_element_id);
CREATE INDEX IF NOT EXISTS idx_elements_projet          ON elements_signaletique (projet_id);
CREATE INDEX IF NOT EXISTS idx_elements_traitements     ON elements_signaletique USING GIN (traitements_surface);

CREATE INDEX IF NOT EXISTS idx_plans_projet             ON plans (projet_id);
CREATE INDEX IF NOT EXISTS idx_plans_projet_niveau      ON plans (projet_id, niveau);
CREATE INDEX IF NOT EXISTS idx_plans_actif              ON plans (projet_id, est_actif);

CREATE INDEX IF NOT EXISTS idx_implantations_projet     ON implantations (projet_id);
CREATE INDEX IF NOT EXISTS idx_implantations_element    ON implantations (element_id);
CREATE INDEX IF NOT EXISTS idx_implantations_plan       ON implantations (plan_id);
CREATE INDEX IF NOT EXISTS idx_implantations_niveau     ON implantations (niveau);
CREATE INDEX IF NOT EXISTS idx_implantations_zone       ON implantations (zone);
CREATE INDEX IF NOT EXISTS idx_implantations_statut     ON implantations (statut);
CREATE INDEX IF NOT EXISTS idx_implantations_couleurs   ON implantations USING GIN (couleurs_appliquees);

-- VUE 1 : DÉTAIL COMPLET DES IMPLANTATIONS (AVEC PLAN CONCERNÉ)
CREATE OR REPLACE VIEW v_implantations_detail AS
SELECT
    p.reference_affaire,
    p.nom                                                        AS projet_nom,
    pl.code_plan,
    pl.indice                                                    AS plan_indice,
    pl.intitule                                                  AS plan_intitule,
    pl.fichier_source                                            AS plan_fichier,
    COALESCE(pl.niveau, i.niveau)                                AS niveau,
    i.code_implantation,
    e.code_element,
    e.code_support,
    e.categorie,
    e.titre,
    e.environnement,
    e.mode_pose,
    e.nombre_faces,
    i.zone,
    i.localisation,
    i.quantite,
    COALESCE(i.hauteur_pose_reelle_mm, e.hauteur_pose_pmr_mm)    AS hauteur_pose_mm,
    i.coord_x,
    i.coord_y,
    i.coord_z,
    i.angle_deg,
    e.braille_obligatoire,
    e.relief_tactile,
    e.classement_feu,
    e.est_modulable,
    e.prix_unitaire_ref_ht,
    (i.quantite * COALESCE(e.prix_unitaire_ref_ht, 0))           AS montant_estime_ht,
    i.couleurs_appliquees,
    i.statut
FROM implantations i
         JOIN projets p               ON p.id = i.projet_id
         JOIN elements_signaletique e ON e.id = i.element_id
         LEFT JOIN plans pl           ON pl.id = i.plan_id;

-- VUE 2 : SYNTHÈSE QUANTITATIVE & BUDGÉTAIRE PAR PROJET ET TYPE D'ÉLÉMENT
CREATE OR REPLACE VIEW v_synthese_quantitatif_projet AS
SELECT
    p.reference_affaire,
    p.nom                                                        AS projet_nom,
    e.code_element,
    e.categorie,
    e.titre,
    COUNT(i.id)                                                  AS nb_implantations,
    SUM(i.quantite)                                              AS quantite_totale,
    e.prix_unitaire_ref_ht,
    SUM(i.quantite) * COALESCE(e.prix_unitaire_ref_ht, 0)        AS total_estime_ht
FROM implantations i
         JOIN projets p               ON p.id = i.projet_id
         JOIN elements_signaletique e ON e.id = i.element_id
GROUP BY p.reference_affaire, p.nom, e.code_element, e.categorie, e.titre, e.prix_unitaire_ref_ht
ORDER BY p.reference_affaire, e.code_element;

-- VUE 3 : SYNTHÈSE QUANTITATIVE PAR PLAN / NIVEAU
CREATE OR REPLACE VIEW v_synthese_par_plan AS
SELECT
    p.reference_affaire,
    p.nom                                                        AS projet_nom,
    COALESCE(pl.code_plan, 'NON_AFFECTE')                        AS code_plan,
    COALESCE(pl.indice, '-')                                     AS plan_indice,
    COALESCE(pl.niveau, i.niveau, 'NON_DEFINI')                  AS niveau,
    pl.intitule                                                  AS plan_intitule,
    e.code_element,
    e.code_support,
    e.titre,
    COUNT(i.id)                                                  AS nb_implantations,
    SUM(i.quantite)                                              AS quantite_totale
FROM implantations i
         JOIN projets p               ON p.id = i.projet_id
         JOIN elements_signaletique e ON e.id = i.element_id
         LEFT JOIN plans pl           ON pl.id = i.plan_id
GROUP BY p.reference_affaire, p.nom, pl.code_plan, pl.indice, pl.niveau, i.niveau, pl.intitule, e.code_element, e.code_support, e.titre
ORDER BY p.reference_affaire, niveau, code_plan, e.code_element;


COMMIT;