import type { FormArray, FormBuilder, FormControl, FormGroup } from '@angular/forms';
import { Validators } from '@angular/forms';
import {
  Couleur,
  NuancierCharte,
  Pictogramme,
  Police,
  PoliceFichier,
  Representation,
  emptyNuancier,
} from '../../core/models';

/* -------------------------------------------------------------------------- */
/* Valeurs « plates » manipulées par les formulaires                          */
/* -------------------------------------------------------------------------- */

export interface PoliceFichierValue {
  chemin: string;
  format: string;
  poids: string;
  style: string;
}

export interface PoliceValue {
  nom: string;
  usages: string[];
  fichiers: PoliceFichierValue[];
}

export interface CouleurValue {
  nom: string;
  hex: string;
  usages: string[];
  reference: string;
  ordre: number;
}

export interface RepresentationValue {
  chemin: string;
  format: string;
  variante: string;
}

export interface PictogrammeValue {
  nom: string;
  description: string;
  representations: RepresentationValue[];
}

export interface NuancierValue {
  version: number;
  polices: PoliceValue[];
  couleurs: CouleurValue[];
  pictogrammes: PictogrammeValue[];
}

/* -------------------------------------------------------------------------- */
/* Groupes de formulaires typés                                               */
/* -------------------------------------------------------------------------- */

export type PoliceFichierForm = FormGroup<{
  chemin: FormControl<string>;
  format: FormControl<string>;
  poids: FormControl<string>;
  style: FormControl<string>;
}>;

export type PoliceForm = FormGroup<{
  nom: FormControl<string>;
  usages: FormControl<string[]>;
  fichiers: FormArray<PoliceFichierForm>;
}>;

export type CouleurForm = FormGroup<{
  nom: FormControl<string>;
  hex: FormControl<string>;
  usages: FormControl<string[]>;
  reference: FormControl<string>;
  ordre: FormControl<number>;
}>;

export type RepresentationForm = FormGroup<{
  chemin: FormControl<string>;
  format: FormControl<string>;
  variante: FormControl<string>;
}>;

export type PictogrammeForm = FormGroup<{
  nom: FormControl<string>;
  description: FormControl<string>;
  representations: FormArray<RepresentationForm>;
}>;

/* -------------------------------------------------------------------------- */
/* Conversions                                                               */
/* -------------------------------------------------------------------------- */

function text(value: unknown): string {
  return typeof value === 'string' ? value : '';
}

function optionalText(value: unknown): string | null {
  const raw = text(value).trim();
  return raw === '' ? null : raw;
}

function order(value: unknown, fallback: number): number {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
}

/** Normalise une saisie (texte ou liste) en puces d'usages. */
export function usagesToChips(raw: unknown): string[] {
  const source = Array.isArray(raw) ? raw : [raw];
  const chips: string[] = [];
  for (const item of source) {
    for (const part of text(item).split(',')) {
      const trimmed = part.trim();
      if (trimmed && !chips.includes(trimmed)) {
        chips.push(trimmed);
      }
    }
  }
  return chips;
}

/** Normalise une liste de puces en usages persistables. */
export function chipsToUsages(chips: unknown): string[] {
  return usagesToChips(chips);
}

/** Convertit un nuancier API en valeurs « plates » exploitables par un formulaire. */
export function nuancierToFormValue(
  nuancier: NuancierCharte | null | undefined,
): NuancierValue {
  const source = nuancier ?? emptyNuancier();
  return {
    version: order(source.version, 1),
    polices: (source.polices ?? []).map((police: Police) => ({
      nom: text(police?.nom),
      usages: usagesToChips(police?.usages),
      fichiers: (police?.fichiers ?? []).map((fichier: PoliceFichier) => ({
        chemin: text(fichier?.chemin),
        format: text(fichier?.format),
        poids: text(fichier?.poids),
        style: text(fichier?.style),
      })),
    })),
    couleurs: (source.couleurs ?? []).map((couleur: Couleur, index: number) => ({
      nom: text(couleur?.nom),
      hex: text(couleur?.hex),
      usages: usagesToChips(couleur?.usages),
      reference: text(couleur?.reference),
      ordre: order(couleur?.ordre, index),
    })),
    pictogrammes: (source.pictogrammes ?? []).map((pictogramme: Pictogramme) => ({
      nom: text(pictogramme?.nom),
      description: text(pictogramme?.description),
      representations: (pictogramme?.representations ?? []).map(
        (representation: Representation) => ({
          chemin: text(representation?.chemin),
          format: text(representation?.format),
          variante: text(representation?.variante),
        }),
      ),
    })),
  };
}

/** Convertit les valeurs d'un formulaire en nuancier persistable. */
export function formValueToNuancier(
  value: Partial<NuancierValue> | null | undefined,
): NuancierCharte {
  const source = value ?? {};
  return {
    version: order(source.version, 1),
    polices: (source.polices ?? []).map((police: PoliceValue) => ({
      nom: text(police?.nom).trim(),
      usages: chipsToUsages(police?.usages),
      fichiers: (police?.fichiers ?? []).map((fichier: PoliceFichierValue) => ({
        chemin: text(fichier?.chemin).trim(),
        format: text(fichier?.format).trim(),
        poids: optionalText(fichier?.poids),
        style: optionalText(fichier?.style),
      })),
    })),
    couleurs: (source.couleurs ?? []).map((couleur: CouleurValue, index: number) => ({
      nom: text(couleur?.nom).trim(),
      hex: text(couleur?.hex).trim().toUpperCase(),
      usages: chipsToUsages(couleur?.usages),
      reference: optionalText(couleur?.reference),
      ordre: order(couleur?.ordre, index),
    })),
    pictogrammes: (source.pictogrammes ?? []).map((pictogramme: PictogrammeValue) => ({
      nom: text(pictogramme?.nom).trim(),
      description: optionalText(pictogramme?.description),
      representations: (pictogramme?.representations ?? []).map(
        (representation: RepresentationValue) => ({
          chemin: text(representation?.chemin).trim(),
          format: text(representation?.format).trim(),
          variante: optionalText(representation?.variante),
        }),
      ),
    })),
  };
}

/* -------------------------------------------------------------------------- */
/* Fabriques de groupes de formulaires                                        */
/* -------------------------------------------------------------------------- */

export function buildPoliceFichierForm(
  fb: FormBuilder,
  value: Partial<PoliceFichierValue> = {},
): PoliceFichierForm {
  return fb.group({
    chemin: fb.nonNullable.control(value.chemin ?? '', Validators.required),
    format: fb.nonNullable.control(value.format ?? ''),
    poids: fb.nonNullable.control(value.poids ?? ''),
    style: fb.nonNullable.control(value.style ?? ''),
  });
}

export function buildPoliceForm(
  fb: FormBuilder,
  value: Partial<PoliceValue> = {},
): PoliceForm {
  return fb.group({
    nom: fb.nonNullable.control(value.nom ?? '', Validators.required),
    usages: fb.nonNullable.control<string[]>(usagesToChips(value.usages)),
    fichiers: fb.array<PoliceFichierForm>(
      (value.fichiers ?? []).map((fichier) => buildPoliceFichierForm(fb, fichier)),
    ),
  });
}

export function buildCouleurForm(
  fb: FormBuilder,
  value: Partial<CouleurValue> = {},
): CouleurForm {
  return fb.group({
    nom: fb.nonNullable.control(value.nom ?? '', Validators.required),
    hex: fb.nonNullable.control(value.hex ?? '#1B5EA8', Validators.required),
    usages: fb.nonNullable.control<string[]>(usagesToChips(value.usages)),
    reference: fb.nonNullable.control(value.reference ?? ''),
    ordre: fb.nonNullable.control(value.ordre ?? 0),
  });
}

export function buildRepresentationForm(
  fb: FormBuilder,
  value: Partial<RepresentationValue> = {},
): RepresentationForm {
  return fb.group({
    chemin: fb.nonNullable.control(value.chemin ?? '', Validators.required),
    format: fb.nonNullable.control(value.format ?? ''),
    variante: fb.nonNullable.control(value.variante ?? ''),
  });
}

export function buildPictogrammeForm(
  fb: FormBuilder,
  value: Partial<PictogrammeValue> = {},
): PictogrammeForm {
  return fb.group({
    nom: fb.nonNullable.control(value.nom ?? '', Validators.required),
    description: fb.nonNullable.control(value.description ?? ''),
    representations: fb.array<RepresentationForm>(
      (value.representations ?? []).map((representation) =>
        buildRepresentationForm(fb, representation),
      ),
    ),
  });
}
