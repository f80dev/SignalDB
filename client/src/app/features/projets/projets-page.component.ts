import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatSnackBar } from '@angular/material/snack-bar';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';
import { Projet, ProjetPayload, TYPE_BATIMENTS, TypeBatiment } from '../../core/models';
import { ExportService } from '../../core/services/export.service';
import { ProjectContextService } from '../../core/services/project-context.service';
import { ProjetsService } from '../../core/services/projets.service';
import { ConfirmDialogComponent } from '../../shared/confirm-dialog.component';
import { EmptyStateComponent } from '../../shared/empty-state.component';
import { LoadingComponent } from '../../shared/loading.component';
import { PageHeaderComponent } from '../../shared/page-header.component';
import { ProjectFormDialogComponent } from './project-form-dialog.component';

@Component({
  selector: 'app-projets-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatTooltipModule,
    MatDialogModule,
    PageHeaderComponent,
    LoadingComponent,
    EmptyStateComponent,
  ],
  templateUrl: './projets-page.html',
})
export class ProjetsPageComponent {
  private readonly service = inject(ProjetsService);
  private readonly context = inject(ProjectContextService);
  private readonly exportService = inject(ExportService);
  private readonly dialog = inject(MatDialog);
  private readonly snackBar = inject(MatSnackBar);

  readonly columns = [
    'reference_affaire',
    'nom',
    'client_groupe',
    'type_batiment',
    'maitrise_oeuvre',
    'actions',
  ];
  readonly projets = signal<Projet[]>([]);
  readonly loading = signal(true);
  readonly activeId = this.context.activeProjectId;

  constructor() {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.service.list().subscribe({
      next: (projets) => {
        this.projets.set(projets);
        this.loading.set(false);
      },
      error: () => this.loading.set(false),
    });
  }

  openCreate(): void {
    this.dialog
      .open<ProjectFormDialogComponent, void, ProjetPayload>(
        ProjectFormDialogComponent,
        { width: '640px' },
      )
      .afterClosed()
      .subscribe((payload) => {
        if (!payload) {
          return;
        }
        this.service.create(payload).subscribe((projet) => {
          this.snackBar.open('Projet créé', 'OK', { duration: 3000 });
          this.context.select(projet);
          this.load();
        });
      });
  }

  openEdit(projet: Projet): void {
    this.dialog
      .open<ProjectFormDialogComponent, { projet: Projet }, ProjetPayload>(
        ProjectFormDialogComponent,
        { width: '640px', data: { projet } },
      )
      .afterClosed()
      .subscribe((payload) => {
        if (!payload) {
          return;
        }
        this.service.update(projet.id, payload).subscribe((updated) => {
          this.snackBar.open('Projet mis à jour', 'OK', { duration: 3000 });
          if (this.activeId() === updated.id) {
            this.context.select(updated);
          }
          this.load();
        });
      });
  }

  typeBatimentLabel(type: TypeBatiment | null | undefined): string {
    return (
      TYPE_BATIMENTS.find((t) => t.code === type)?.label ?? '—'
    );
  }

  select(projet: Projet): void {
    this.context.select(projet);
    this.snackBar.open(`Projet actif : ${projet.reference_affaire}`, 'OK', {
      duration: 2500,
    });
  }

  exportExcel(projet: Projet): void {
    this.exportService.download(projet.id, projet.reference_affaire).subscribe();
  }

  remove(projet: Projet): void {
    this.dialog
      .open(ConfirmDialogComponent, {
        data: {
          message: `Supprimer le projet ${projet.reference_affaire} et toutes ses données ?`,
          confirmLabel: 'Supprimer',
        },
      })
      .afterClosed()
      .subscribe((confirmed) => {
        if (!confirmed) {
          return;
        }
        this.service.delete(projet.id).subscribe(() => {
          if (this.activeId() === projet.id) {
            this.context.clear();
          }
          this.snackBar.open('Projet supprimé', 'OK', { duration: 3000 });
          this.load();
        });
      });
  }
}
