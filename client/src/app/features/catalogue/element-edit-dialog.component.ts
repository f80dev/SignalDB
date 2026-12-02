import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import {
  ElementSignaletique,
  ElementUpdate,
  ENVIRONNEMENTS,
  MODES_POSE,
} from '../../core/models';

@Component({
  selector: 'app-element-edit-dialog',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatCheckboxModule,
    MatButtonModule,
  ],
  templateUrl: './element-edit-dialog.html',
})
export class ElementEditDialogComponent {
  private readonly fb = inject(FormBuilder);
  readonly data = inject<ElementSignaletique>(MAT_DIALOG_DATA);
  readonly ref = inject(MatDialogRef<ElementEditDialogComponent, ElementUpdate>);
  readonly environnements = ENVIRONNEMENTS;
  readonly modes = MODES_POSE;

  readonly form = this.fb.group({
    code_element: [this.data.code_element, Validators.required],
    code_support: [this.data.code_support ?? ''],
    titre: [this.data.titre, Validators.required],
    categorie: [this.data.categorie, Validators.required],
    environnement: [this.data.environnement ?? 'INTERIEUR'],
    mode_pose: [this.data.mode_pose ?? null],
    hauteur_pose_pmr_mm: [this.data.hauteur_pose_pmr_mm ?? null],
    prix_unitaire_ref_ht: [this.data.prix_unitaire_ref_ht ?? null],
    support_materiau: [this.data.support_materiau ?? ''],
    decoration_standard: [this.data.decoration_standard ?? ''],
    fixation_standard: [this.data.fixation_standard ?? ''],
    est_modulable: [this.data.est_modulable ?? false],
  });

  submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const raw = this.form.getRawValue();
    this.ref.close({
      code_element: raw.code_element ?? undefined,
      code_support: raw.code_support || null,
      titre: raw.titre ?? undefined,
      categorie: raw.categorie ?? undefined,
      environnement: raw.environnement as ElementUpdate['environnement'],
      mode_pose: raw.mode_pose as ElementUpdate['mode_pose'],
      hauteur_pose_pmr_mm: raw.hauteur_pose_pmr_mm,
      prix_unitaire_ref_ht: raw.prix_unitaire_ref_ht,
      support_materiau: raw.support_materiau || null,
      decoration_standard: raw.decoration_standard || null,
      fixation_standard: raw.fixation_standard || null,
      est_modulable: raw.est_modulable,
    });
  }
}
