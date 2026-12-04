import { describe, expect, it } from 'vitest';
import {
  DEFAULT_MESH_COLOR,
  countObjGeometry,
  resolveMeshColor,
} from './element-3d';

const OBJ = [
  'o signaletique',
  'g panneau',
  'v 0.0000 0.0000 0.0000',
  'v 0.3000 0.0000 0.0000',
  'v 0.3000 0.1500 0.0000',
  'v 0.0000 0.1500 0.0000',
  'f 1 4 3 2',
  'f 1 2 3 4',
].join('\n');

describe('element-3d', () => {
  it('compte les sommets et les faces d’un maillage OBJ', () => {
    expect(countObjGeometry(OBJ)).toEqual({ vertices: 4, faces: 2 });
  });

  it('compte un maillage vide', () => {
    expect(countObjGeometry('')).toEqual({ vertices: 0, faces: 0 });
  });

  it('utilise la couleur de la palette pour une pièce connue', () => {
    const color = resolveMeshColor('panneau', { panneau: '#ff0000' });
    expect(color.getHexString()).toBe('ff0000');
  });

  it('retombe sur la couleur par défaut pour une pièce inconnue', () => {
    const color = resolveMeshColor('inconnue', { panneau: '#ff0000' });
    expect(color.getHexString()).toBe(DEFAULT_MESH_COLOR.slice(1));
  });

  it('retombe sur la couleur par défaut sans palette', () => {
    const color = resolveMeshColor('panneau', null);
    expect(color.getHexString()).toBe(DEFAULT_MESH_COLOR.slice(1));
  });

  it('retombe sur la couleur par défaut pour une palette invalide', () => {
    const color = resolveMeshColor('panneau', { panneau: 'pas-une-couleur' });
    expect(color.getHexString()).toBe(DEFAULT_MESH_COLOR.slice(1));
  });
});
