import { NuancierCharte } from './charte.model';

export type TypeBatiment =
  | 'MAIRIE'
  | 'HOPITAL'
  | 'IMMEUBLE_BUREAUX'
  | 'MUSEUM';

export const TYPE_BATIMENTS: { code: TypeBatiment; label: string }[] = [
  { code: 'MAIRIE', label: 'Mairie' },
  { code: 'HOPITAL', label: 'Hôpital' },
  { code: 'IMMEUBLE_BUREAUX', label: 'Immeuble de bureaux' },
  { code: 'MUSEUM', label: 'Musée' },
];

export interface Projet {
  id: number;
  reference_affaire: string;
  nom: string;
  objet?: string | null;
  adresse?: string | null;
  client_groupe?: string | null;
  client_entite?: string | null;
  maitrise_oeuvre?: string | null;
  type_batiment?: TypeBatiment | null;
  fabricant?: Record<string, unknown> | null;
  nuancier_charte?: NuancierCharte | null;
  metadonnees_dossier?: Record<string, unknown> | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface ProjetPayload {
  reference_affaire: string;
  nom: string;
  objet?: string | null;
  adresse?: string | null;
  client_groupe?: string | null;
  client_entite?: string | null;
  maitrise_oeuvre?: string | null;
  type_batiment?: TypeBatiment | null;
  nuancier_charte?: NuancierCharte | null;
}
