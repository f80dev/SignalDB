import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { ProjectContextService } from '../../core/services/project-context.service';

export type ImportSource = 'yaml' | 'pdf';

export interface ImportSelection {
  source: ImportSource;
  /** Fichiers sélectionnés (plusieurs pour les documents PDF). */
  files: File[];
  useAi: boolean;
}

@Component({
  selector: 'app-import-yaml-dialog',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    MatDialogModule,
    MatButtonModule,
    MatButtonToggleModule,
    MatFormFieldModule,
    MatSlideToggleModule,
  ],
  templateUrl: './import-dialog.html',
})
export class ImportDialogComponent {
  readonly ref = inject<MatDialogRef<ImportDialogComponent, ImportSelection>>(
    MatDialogRef,
  );
  readonly projectContext = inject(ProjectContextService);
  readonly source = signal<ImportSource>('yaml');
  readonly files = signal<File[]>([]);
  readonly useAi = signal(true);

  onSourceChange(source: ImportSource): void {
    this.source.set(source);
    this.files.set([]);
  }

  onFile(event: Event): void {
    const input = event.target as HTMLInputElement;
    const selected = Array.from(input.files ?? []);
    // Le catalogue YAML / JSON reste mono-fichier : seul le premier est retenu.
    this.files.set(this.source() === 'pdf' ? selected : selected.slice(0, 1));
    input.value = '';
  }

  removeFile(index: number): void {
    this.files.update((files) => files.filter((_, i) => i !== index));
  }

  submit(): void {
    const files = this.files();
    if (files.length) {
      this.ref.close({ source: this.source(), files, useAi: this.useAi() });
    }
  }
}
