import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { KeyValuePipe } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatSnackBar } from '@angular/material/snack-bar';
import { AdminService } from '../../core/services/admin.service';
import { DatabaseInfo } from '../../core/models';
import { ConfirmDialogComponent } from '../../shared/confirm-dialog.component';
import { PageHeaderComponent } from '../../shared/page-header.component';

@Component({
  selector: 'app-admin-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [KeyValuePipe, MatButtonModule, MatIconModule, PageHeaderComponent],
  templateUrl: './admin-page.html',
})
export class AdminPageComponent {
  private readonly admin = inject(AdminService);
  private readonly snackBar = inject(MatSnackBar);
  private readonly dialog = inject(MatDialog);

  readonly info = signal<DatabaseInfo | null>(null);
  readonly loading = signal(true);
  readonly backingUp = signal(false);
  readonly restoring = signal(false);
  readonly selectedFile = signal<File | null>(null);

  constructor() {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.admin.getDatabaseInfo().subscribe({
      next: (info) => {
        this.info.set(info);
        this.loading.set(false);
      },
      error: () => this.loading.set(false),
    });
  }

  backup(): void {
    if (this.backingUp()) {
      return;
    }
    this.backingUp.set(true);
    this.admin.downloadBackup().subscribe({
      next: () => {
        this.backingUp.set(false);
        this.snackBar.open('Backup téléchargé', 'OK', { duration: 3000 });
      },
      error: () => {
        this.backingUp.set(false);
        this.snackBar.open('Échec du backup', 'OK', { duration: 4000 });
      },
    });
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.selectedFile.set(input.files?.length ? input.files[0] : null);
  }

  restore(): void {
    const file = this.selectedFile();
    if (!file || this.restoring()) {
      return;
    }
    this.dialog
      .open(ConfirmDialogComponent, {
        data: {
          title: 'Recharger la base de données',
          message:
            `Le fichier « ${file.name} » remplacera l'intégralité des données ` +
            'actuelles. Cette action est irréversible.',
          confirmLabel: 'Recharger',
        },
      })
      .afterClosed()
      .subscribe((confirmed) => {
        if (confirmed) {
          this.runRestore(file);
        }
      });
  }

  copy(value: string): void {
    navigator.clipboard
      .writeText(value)
      .then(() => this.snackBar.open('Copié dans le presse-papier', 'OK', { duration: 2000 }))
      .catch(() => this.snackBar.open('Copie impossible', 'OK', { duration: 3000 }));
  }

  private runRestore(file: File): void {
    this.restoring.set(true);
    this.admin.restore(file).subscribe({
      next: (result) => {
        this.restoring.set(false);
        this.selectedFile.set(null);
        this.load();
        const total = Object.values(result.restored_tables).reduce((sum, value) => sum + value, 0);
        this.snackBar.open(`Base rechargée : ${total} lignes restaurées`, 'OK', {
          duration: 4000,
        });
      },
      error: () => {
        this.restoring.set(false);
        this.snackBar.open('Échec de la restauration', 'OK', { duration: 5000 });
      },
    });
  }
}
