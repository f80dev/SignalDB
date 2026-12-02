import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { Plan, PlanPatch } from '../../core/models';

@Component({
  selector: 'app-plan-edit-dialog',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
  ],
  templateUrl: './plan-edit-dialog.html',
})
export class PlanEditDialogComponent {
  private readonly fb = inject(FormBuilder);
  readonly data = inject<Plan>(MAT_DIALOG_DATA);
  readonly ref = inject(MatDialogRef<PlanEditDialogComponent, PlanPatch>);

  readonly form = this.fb.nonNullable.group({
    code_plan: [this.data.code_plan, Validators.required],
    niveau: [this.data.niveau, Validators.required],
    batiment_zone: [this.data.batiment_zone ?? ''],
    intitule: [this.data.intitule, Validators.required],
  });

  submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const raw = this.form.getRawValue();
    this.ref.close({
      code_plan: raw.code_plan,
      niveau: raw.niveau,
      batiment_zone: raw.batiment_zone || null,
      intitule: raw.intitule,
    });
  }
}
