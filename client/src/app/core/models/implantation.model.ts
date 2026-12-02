export type Statut = 'BROUILLON' | 'BAT_VALIDE' | 'VALIDE_MOA' | 'POSE' | 'MODIFIE';

export const STATUTS: Statut[] = [
  'BROUILLON',
  'BAT_VALIDE',
  'VALIDE_MOA',
  'POSE',
  'MODIFIE',
];

export interface Implantation {
  id: number;
  projet_id: number;
  element_id: number;
  plan_id?: number | null;
  code_implantation: string;
  niveau?: string | null;
  zone?: string | null;
  localisation?: string | null;
  quantite: number;
  couleurs_appliquees?: unknown[] | null;
  contenu_specifique?: Record<string, unknown> | null;
  hauteur_pose_reelle_mm?: number | null;
  coord_x?: number | null;
  coord_y?: number | null;
  coord_z?: number | null;
  angle_deg?: number | null;
  statut?: string | null;
  code_element?: string | null;
  code_support?: string | null;
  categorie?: string | null;
  titre?: string | null;
  environnement?: string | null;
  mode_pose?: string | null;
  prix_unitaire_ref_ht?: number | null;
  code_plan?: string | null;
  plan_intitule?: string | null;
}

export interface ImplantationCreate {
  element_id: number;
  plan_id?: number | null;
  code_implantation?: string;
  zone?: string | null;
  localisation?: string | null;
  quantite?: number;
  contenu_specifique?: Record<string, unknown> | null;
  hauteur_pose_reelle_mm?: number | null;
  coord_x?: number | null;
  coord_y?: number | null;
  angle_deg?: number;
  statut?: Statut;
}

export interface ImplantationUpdate {
  code_implantation?: string;
  niveau?: string | null;
  zone?: string | null;
  localisation?: string | null;
  quantite?: number;
  contenu_specifique?: Record<string, unknown> | null;
  hauteur_pose_reelle_mm?: number | null;
  coord_x?: number | null;
  coord_y?: number | null;
  angle_deg?: number | null;
  statut?: Statut;
}

export interface ImplantationDuplicatePayload {
  code_implantation?: string;
  texte?: string;
  contenu_specifique?: Record<string, unknown>;
  quantite?: number;
  offset_x?: number;
  offset_y?: number;
}

export interface ImplantationPage {
  items: Implantation[];
  total: number;
}

export interface ImplantationAiRequest {
  plan_id: number;
  statut?: Statut;
  element_ids?: number[];
}

export interface ImplantationAiReport {
  items: Implantation[];
  created: number;
  skipped: string[];
  warnings: string[];
  yaml: string;
}

export interface ImplantationAiPrompt {
  prompt: string;
  plan_url?: string | null;
  plan_code?: string | null;
}

export interface ImplantationAiApplyRequest {
  plan_id: number;
  statut?: Statut;
  element_ids?: number[];
  yaml: string;
}
