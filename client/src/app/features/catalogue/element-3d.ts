import * as THREE from 'three';

/** Couleur appliquée aux pièces absentes de la palette. */
export const DEFAULT_MESH_COLOR = '#dddddd';

const HEX_COLOR_RE = /^#?[0-9a-fA-F]{6}$/;

/**
 * Résout la couleur d'une pièce du maillage à partir de la palette
 * renvoyée par l'API (clef = nom de pièce, valeur = code hexadécimal).
 */
export function resolveMeshColor(
  name: string,
  palette: Record<string, string> | null | undefined,
): THREE.Color {
  const hex = palette?.[name];
  if (hex && HEX_COLOR_RE.test(hex.trim())) {
    return new THREE.Color(hex.trim());
  }
  return new THREE.Color(DEFAULT_MESH_COLOR);
}

/** Nombre de sommets et de faces d'un maillage OBJ (pour affichage). */
export function countObjGeometry(obj: string): { vertices: number; faces: number } {
  let vertices = 0;
  let faces = 0;
  for (const raw of obj.split('\n')) {
    const line = raw.trim();
    if (line.startsWith('v ')) {
      vertices += 1;
    } else if (line.startsWith('f ')) {
      faces += 1;
    }
  }
  return { vertices, faces };
}
