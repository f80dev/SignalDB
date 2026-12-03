export interface PoliceFichier {
  chemin: string;
  format: string;
  poids: string | null;
  style: string | null;
}

export interface Police {
  nom: string;
  usages: string[];
  fichiers: PoliceFichier[];
}

export interface Couleur {
  nom: string;
  hex: string;
  usages: string[];
  reference: string | null;
  ordre: number;
}

export interface Representation {
  chemin: string;
  format: string;
  variante: string | null;
}

export interface Pictogramme {
  nom: string;
  description: string | null;
  representations: Representation[];
}

export interface NuancierCharte {
  version: number;
  polices: Police[];
  couleurs: Couleur[];
  pictogrammes: Pictogramme[];
}

/** Charte vide : structure attendue par l'API et l'éditeur. */
export function emptyNuancier(): NuancierCharte {
  return {
    version: 1,
    polices: [],
    couleurs: [],
    pictogrammes: [],
  };
}
