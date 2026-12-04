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
  file: File;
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
  readonly file = signal<File | null>(null);
  readonly fileName = signal('');
  readonly useAi = signal(true);

  onSourceChange(source: ImportSource): void {
    this.source.set(source);
    this.file.set(null);
    this.fileName.set('');
  }

  onFile(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0] ?? null;
    this.file.set(file);
    this.fileName.set(file?.name ?? '');
    input.value = '';
  }

  submit(): void {
    const file = this.file();
    if (file) {
      this.ref.close({ source: this.source(), file, useAi: this.useAi() });
    }
  }
}
