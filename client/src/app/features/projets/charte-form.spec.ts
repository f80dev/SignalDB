import { describe, expect, it } from 'vitest';
import { NuancierCharte, emptyNuancier } from '../../core/models';
import {
  chipsToUsages,
  formValueToNuancier,
  nuancierToFormValue,
  usagesToChips,
} from './charte-form';

const CHARTE: NuancierCharte = {
  version: 1,
  polices: [
    {
      nom: 'Omnes Semi-Bold',
      usages: ['Titres', 'Numéros de salle'],
      fichiers: [
        {
          chemin: 'C:/polices/Omnes-SemiBold.otf',
          format: 'otf',
          poids: 'SemiBold',
          style: null,
        },
      ],
    },
  ],
  couleurs: [
    {
      nom: 'Bleu Hôpital',
      hex: '#1B5EA8',
      usages: ['Titres'],
      reference: 'Pantone 7409 C',
      ordre: 0,
    },
  ],
  pictogrammes: [
    {
      nom: 'Sortie de secours',
      description: 'Pictogramme ISO 7001 de sortie de secours.',
      representations: [
        {
          chemin: 'https://cdn/evacuation.svg',
          format: 'svg',
          variante: 'monochrome',
        },
      ],
    },
  ],
};

describe('charte-form', () => {
  it('fait un aller-retour sans perte sur une charte complète', () => {
    const values = nuancierToFormValue(CHARTE);
    expect(formValueToNuancier(values)).toEqual(CHARTE);
  });

  it('normalise une charte absente', () => {
    expect(nuancierToFormValue(null)).toEqual({
      version: 1,
      polices: [],
      couleurs: [],
      pictogrammes: [],
    });
    expect(formValueToNuancier(null)).toEqual(emptyNuancier());
  });

  it('convertit les usages en puces', () => {
    expect(usagesToChips('Titres')).toEqual(['Titres']);
    expect(usagesToChips('Titres, Chapeaux')).toEqual(['Titres', 'Chapeaux']);
    expect(usagesToChips(['Titres', 'Titres'])).toEqual(['Titres']);
    expect(usagesToChips('')).toEqual([]);
    expect(usagesToChips(null)).toEqual([]);
  });

  it('normalise les puces en usages', () => {
    expect(chipsToUsages(['Titres ', ' Chapeaux ', 'Titres'])).toEqual([
      'Titres',
      'Chapeaux',
    ]);
    expect(chipsToUsages([])).toEqual([]);
  });

  it('convertit les champs vides en valeurs nulles', () => {
    const nuancier = formValueToNuancier({
      version: 1,
      polices: [
        {
          nom: 'Omnes',
          usages: [],
          fichiers: [{ chemin: 'C:/polices/Omnes.otf', format: '', poids: '', style: '' }],
        },
      ],
      couleurs: [
        {
          nom: 'Bleu',
          hex: '#1b5ea8',
          usages: [],
          reference: '',
          ordre: 0,
        },
      ],
      pictogrammes: [],
    });
    expect(nuancier.polices[0].fichiers[0].poids).toBeNull();
    expect(nuancier.polices[0].fichiers[0].style).toBeNull();
    expect(nuancier.couleurs[0].reference).toBeNull();
    expect(nuancier.couleurs[0].hex).toBe('#1B5EA8');
  });
});
