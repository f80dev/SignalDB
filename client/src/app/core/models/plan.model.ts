export interface Plan {
  id: number;
  projet_id: number;
  code_plan: string;
  indice: string;
  niveau: string;
  batiment_zone?: string | null;
  intitule: string;
  fichier_source?: string | null;
  format_fichier?: string | null;
  url_fichier?: string | null;
  emprise_cad_svg?: { width?: number; height?: number; dpi?: number } | null;
  est_actif?: boolean | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface PlanPatch {
  code_plan?: string;
  niveau?: string;
  batiment_zone?: string | null;
  intitule?: string;
}

export interface PlanUploadOptions {
  prefixe_code: string;
  niveau_defaut?: string | null;
  dpi: number;
}
