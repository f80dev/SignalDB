import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';

export interface ImportYamlResult {
  file: File;
  useAi: boolean;
}

@Component({
  selector: 'app-import-yaml-dialog',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [MatDialogModule, MatButtonModule, MatFormFieldModule, MatSlideToggleModule],
  templateUrl: './import-yaml-dialog.html',
})
export class ImportYamlDialogComponent {
  readonly ref = inject<MatDialogRef<ImportYamlDialogComponent, ImportYamlResult>>(
    MatDialogRef,
  );
  readonly file = signal<File | null>(null);
  readonly fileName = signal('');
  readonly useAi = signal(true);

  onFile(event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0] ?? null;
    this.file.set(file);
    this.fileName.set(file?.name ?? '');
  }

  submit(): void {
    const file = this.file();
    if (file) {
      this.ref.close({ file, useAi: this.useAi() });
    }
  }
}
