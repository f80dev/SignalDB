import { Page } from './common.model';

export type Environnement = 'INTERIEUR' | 'EXTERIEUR' | 'MIXTE';
export type ModePose =
  | 'MURAL'
  | 'DRAPEAU'
  | 'SUSPENDU'
  | 'AUTOPORTANT'
  | 'VITROPHANIE'
  | 'SOL'
  | 'PLAFOND'
  | 'FACADE'
  | 'MAIN_COURANTE';

export const ENVIRONNEMENTS: Environnement[] = ['INTERIEUR', 'EXTERIEUR', 'MIXTE'];
export const MODES_POSE: ModePose[] = [
  'MURAL',
  'DRAPEAU',
  'SUSPENDU',
  'AUTOPORTANT',
  'VITROPHANIE',
  'SOL',
  'PLAFOND',
  'FACADE',
  'MAIN_COURANTE',
];

/** Référence d'une couleur associée à un élément (charte ou libre). */
export interface ElementCouleurRef {
  nom?: string | null;
  hex?: string | null;
  reference?: string | null;
}

/** Référence d'une image associée à un élément (pictogramme, logo, visuel). */
export interface ElementImageRef {
  nom?: string | null;
  chemin?: string | null;
  format?: string | null;
  variante?: string | null;
}

export interface ElementSignaletique {
  id: number;
  parent_element_id?: number | null;
  parent_code_element?: string | null;
  /** Projet de rattachement (null = élément du catalogue global). */
  projet_id?: number | null;
  code_element: string;
  code_support?: string | null;
  categorie: string;
  titre: string;
  support_materiau?: string | null;
  decoration_standard?: string | null;
  dimensions_mm?: Record<string, unknown> | unknown[] | null;
  typographie_standard?: string | null;
  fixation_standard?: string | null;
  description_support?: string | null;
  couleurs_ref?: ElementCouleurRef[];
  images_ref?: ElementImageRef[];
  environnement?: string | null;
  mode_pose?: string | null;
  nombre_faces?: number | null;
  hauteur_pose_pmr_mm?: number | null;
  est_modulable?: boolean | null;
  prix_unitaire_ref_ht?: number | null;
  has_modele_3d?: boolean;
  created_at?: string | null;
  updated_at?: string | null;
}

/** Représentation 3D (OBJ) d'un élément de signalétique. */
export interface ElementModele3D {
  element_id: number;
  obj: string;
  palette: Record<string, string>;
  meta: ElementModele3DMeta;
  has_modele_3d: boolean;
}

/** Prompt `gen_3d.md` à copier pour générer un modèle 3D (mode manuel). */
export interface ElementModele3DPrompt {
  prompt: string;
}

/** Métadonnées de génération de la représentation 3D. */
export interface ElementModele3DMeta {
  provider?: string | null;
  model?: string | null;
  source?: string | null;
  filename?: string | null;
  notes?: string[];
  pieces?: unknown[];
  [key: string]: unknown;
}

export interface ElementFilters {
  page?: number;
  page_size?: number;
  categorie?: string | null;
  code_support?: string | null;
  environnement?: string | null;
  search?: string | null;
  projet_id?: number | null;
}

export type ElementPage = Page<ElementSignaletique>;

export interface ElementUpdate {
  code_element?: string;
  categorie?: string;
  titre?: string;
  projet_id?: number | null;
  code_support?: string | null;
  support_materiau?: string | null;
  decoration_standard?: string | null;
  dimensions_mm?: Record<string, unknown> | unknown[] | null;
  typographie_standard?: string | null;
  fixation_standard?: string | null;
  description_support?: string | null;
  couleurs_ref?: ElementCouleurRef[];
  images_ref?: ElementImageRef[];
  environnement?: Environnement | null;
  mode_pose?: ModePose | null;
  nombre_faces?: number | null;
  hauteur_pose_pmr_mm?: number | null;
  est_modulable?: boolean | null;
  prix_unitaire_ref_ht?: number | null;
}

export interface ElementImageAnalysis {
  code_element: string | null;
  titre: string | null;
  categorie: string | null;
  code_support: string | null;
  support_materiau: string | null;
  decoration_standard: string | null;
  typographie_standard: string | null;
  fixation_standard: string | null;
  description_support: string | null;
  couleurs_ref: ElementCouleurRef[];
  images_ref: ElementImageRef[];
  environnement: Environnement | null;
  mode_pose: ModePose | null;
  nombre_faces: number | null;
  hauteur_pose_pmr_mm: number | null;
  dimensions_mm: Record<string, unknown> | unknown[] | null;
  est_modulable: boolean | null;
  champs_deduits: string[];
  notes: string[];
  confiance: number | null;
  provider: string | null;
  model: string | null;
}

export interface VisionStatus {
  configured: boolean;
  provider: string | null;
  model: string | null;
}

export interface ElementCreatePayload {
  code_element: string;
  titre: string;
  categorie: string;
  projet_id?: number | null;
  code_support?: string | null;
  support_materiau?: string | null;
  decoration_standard?: string | null;
  dimensions_mm?: Record<string, unknown> | unknown[] | null;
  typographie_standard?: string | null;
  fixation_standard?: string | null;
  description_support?: string | null;
  couleurs_ref?: ElementCouleurRef[];
  images_ref?: ElementImageRef[];
  environnement?: Environnement | null;
  mode_pose?: ModePose | null;
  nombre_faces?: number | null;
  hauteur_pose_pmr_mm?: number | null;
  est_modulable?: boolean | null;
  prix_unitaire_ref_ht?: number | null;
}

export interface BatchVariation {
  suffixe_code: string;
  champ: string;
  valeur: unknown;
}

export interface ElementDuplicatePayload {
  new_code_element?: string;
  code_template?: string;
  variations?: Record<string, unknown>;
  batch_variations?: BatchVariation[];
}

export interface ElementImportItem {
  code_element: string;
  status: 'created' | 'updated' | 'error';
  message?: string | null;
}

export interface ElementImportReport {
  created: number;
  updated: number;
  errors: string[];
  items: ElementImportItem[];
  ai_used: boolean;
  warnings: string[];
}

export interface ElementDocumentImportError {
  filename: string;
  detail: string;
}

export interface ElementDocumentImportReport {
  created: ElementSignaletique[];
  errors: ElementDocumentImportError[];
}
