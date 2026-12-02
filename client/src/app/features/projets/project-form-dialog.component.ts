import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import {
  FormBuilder,
  ReactiveFormsModule,
  Validators,
} from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import {
  Projet,
  ProjetPayload,
  TYPE_BATIMENTS,
  TypeBatiment,
} from '../../core/models';

@Component({
  selector: 'app-project-form-dialog',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
  ],
  templateUrl: './project-form-dialog.html',
})
export class ProjectFormDialogComponent {
  private readonly fb = inject(FormBuilder);
  readonly ref = inject(MatDialogRef<ProjectFormDialogComponent, ProjetPayload>);
  readonly data = inject<{ projet?: Projet }>(MAT_DIALOG_DATA, { optional: true });

  readonly typeBatiments = TYPE_BATIMENTS;
  readonly isEdit = !!this.data?.projet;
  readonly title = this.isEdit ? 'Modifier le projet' : 'Nouveau projet';
  readonly submitLabel = this.isEdit ? 'Enregistrer' : 'Créer';

  readonly form = this.fb.group({
    reference_affaire: this.fb.nonNullable.control(
      this.data?.projet?.reference_affaire ?? '',
      Validators.required,
    ),
    nom: this.fb.nonNullable.control(this.data?.projet?.nom ?? '', Validators.required),
    objet: this.fb.nonNullable.control(this.data?.projet?.objet ?? ''),
    adresse: this.fb.nonNullable.control(this.data?.projet?.adresse ?? ''),
    client_groupe: this.fb.nonNullable.control(this.data?.projet?.client_groupe ?? ''),
    client_entite: this.fb.nonNullable.control(this.data?.projet?.client_entite ?? ''),
    maitrise_oeuvre: this.fb.nonNullable.control(this.data?.projet?.maitrise_oeuvre ?? ''),
    type_batiment: this.fb.control<TypeBatiment | null>(
      this.data?.projet?.type_batiment ?? null,
    ),
  });

  submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const raw = this.form.getRawValue();
    this.ref.close({
      ...raw,
      objet: raw.objet || null,
      adresse: raw.adresse || null,
      client_groupe: raw.client_groupe || null,
      client_entite: raw.client_entite || null,
      maitrise_oeuvre: raw.maitrise_oeuvre || null,
      type_batiment: raw.type_batiment ?? null,
    });
  }
}
