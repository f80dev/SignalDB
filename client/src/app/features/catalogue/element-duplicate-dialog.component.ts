import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import {
  BatchVariation,
  ElementDuplicatePayload,
  ElementSignaletique,
} from '../../core/models';

@Component({
  selector: 'app-element-duplicate-dialog',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatButtonToggleModule,
  ],
  templateUrl: './element-duplicate-dialog.html',
})
export class ElementDuplicateDialogComponent {
  private readonly fb = inject(FormBuilder);
  readonly data = inject<ElementSignaletique>(MAT_DIALOG_DATA);
  readonly ref = inject<MatDialogRef<ElementDuplicateDialogComponent, ElementDuplicatePayload>>(
    MatDialogRef,
  );
  readonly mode = signal<'simple' | 'batch'>('simple');

  readonly form = this.fb.nonNullable.group({
    new_code_element: `${this.data.code_element}-COPIE`,
    titre: this.data.titre,
    decoration_standard: this.data.decoration_standard ?? '',
    hauteur_mm: null as number | null,
    code_template: '{source_code}-{suffixe}',
    suffixes: '101\n102\n103',
    titre_template: 'Chambre {suffixe}',
    decoration_template: '',
  });

  submit(): void {
    const raw = this.form.getRawValue();
    const variations: Record<string, unknown> = {};
    if (raw.hauteur_mm !== null && raw.hauteur_mm !== undefined) {
      variations['dimensions_mm.hauteur_chiffres_mm'] = Number(raw.hauteur_mm);
    }

    if (this.mode() === 'simple') {
      if (raw.titre) {
        variations['titre'] = raw.titre;
      }
      if (raw.decoration_standard) {
        variations['decoration_standard'] = raw.decoration_standard;
      }
      this.ref.close({
        new_code_element: raw.new_code_element,
        variations,
      });
      return;
    }

    const suffixes = raw.suffixes
      .split(/[\s,;]+/)
      .map((value) => value.trim())
      .filter(Boolean);
    if (suffixes.length === 0) {
      return;
    }
    if (raw.decoration_template) {
      variations['decoration_standard'] = raw.decoration_template;
    }
    const batch: BatchVariation[] = suffixes.map((suffixe) => ({
      suffixe_code: suffixe,
      champ: 'titre',
      valeur: raw.titre_template.replaceAll('{suffixe}', suffixe),
    }));
    this.ref.close({
      code_template: raw.code_template,
      variations,
      batch_variations: batch,
    });
  }
}
