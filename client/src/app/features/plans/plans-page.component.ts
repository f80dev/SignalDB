import { HttpEventType } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
} from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSnackBar } from '@angular/material/snack-bar';
import { RouterLink } from '@angular/router';
import { Plan } from '../../core/models';
import { PlansService } from '../../core/services/plans.service';
import { ProjectContextService } from '../../core/services/project-context.service';
import { EmptyStateComponent } from '../../shared/empty-state.component';
import { LoadingComponent } from '../../shared/loading.component';
import { PageHeaderComponent } from '../../shared/page-header.component';
import { PlanEditDialogComponent } from './plan-edit-dialog.component';

@Component({
  selector: 'app-plans-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    MatCardModule,
    MatButtonModule,
    MatIconModule,
    MatProgressBarModule,
    MatFormFieldModule,
    MatInputModule,
    MatDialogModule,
    RouterLink,
    PageHeaderComponent,
    LoadingComponent,
    EmptyStateComponent,
  ],
  templateUrl: './plans-page.html',
})
export class PlansPageComponent {
  private readonly plansService = inject(PlansService);
  private readonly context = inject(ProjectContextService);
  private readonly dialog = inject(MatDialog);
  private readonly snackBar = inject(MatSnackBar);

  readonly project = this.context.activeProject;
  readonly plans = signal<Plan[]>([]);
  readonly loading = signal(true);
  readonly uploading = signal(false);
  readonly indeterminate = signal(false);
  readonly progress = signal(0);
  readonly dragging = signal(false);
  readonly prefixe = signal('PLAN-P');
  readonly niveauDefaut = signal('');
  readonly dpi = signal(300);

  constructor() {
    this.load();
  }

  load(): void {
    const projet = this.project();
    if (!projet) {
      return;
    }
    this.loading.set(true);
    this.plansService.listByProject(projet.id).subscribe({
      next: (plans) => {
        this.plans.set(plans);
        this.loading.set(false);
      },
      error: () => this.loading.set(false),
    });
  }

  thumbnailUrl(planId: number): string {
    return this.plansService.thumbnailUrl(planId);
  }

  readValue(event: Event): string {
    return (event.target as HTMLInputElement).value;
  }

  readNumber(event: Event): number {
    const value = Number((event.target as HTMLInputElement).value);
    return Number.isFinite(value) && value > 0 ? value : 300;
  }

  onDragOver(event: DragEvent): void {
    event.preventDefault();
    this.dragging.set(true);
  }

  onDrop(event: DragEvent): void {
    event.preventDefault();
    this.dragging.set(false);
    const file = event.dataTransfer?.files?.[0];
    if (file) {
      this.upload(file);
    }
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (file) {
      this.upload(file);
    }
    input.value = '';
  }

  upload(file: File): void {
    const projet = this.project();
    if (!projet) {
      return;
    }
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      this.snackBar.open('Seuls les fichiers PDF sont acceptés', 'OK', {
        duration: 4000,
      });
      return;
    }
    this.uploading.set(true);
    this.indeterminate.set(false);
    this.progress.set(0);

    this.plansService
      .upload(projet.id, file, {
        prefixe_code: this.prefixe() || 'PLAN-P',
        niveau_defaut: this.niveauDefaut() || null,
        dpi: this.dpi(),
      })
      .subscribe({
        next: (event) => {
          if (event.type === HttpEventType.UploadProgress) {
            const percent = event.total
              ? Math.round((100 * event.loaded) / event.total)
              : 0;
            this.progress.set(percent);
            if (percent >= 100) {
              this.indeterminate.set(true);
            }
          } else if (event.type === HttpEventType.Response && event.body) {
            this.snackBar.open(
              `${event.body.length} plan(s) généré(s)`,
              'OK',
              { duration: 4000 },
            );
          }
        },
        error: () => {
          this.uploading.set(false);
          this.indeterminate.set(false);
        },
        complete: () => {
          this.uploading.set(false);
          this.indeterminate.set(false);
          this.progress.set(0);
          this.load();
        },
      });
  }

  edit(plan: Plan): void {
    this.dialog
      .open(PlanEditDialogComponent, { data: plan, width: '600px' })
      .afterClosed()
      .subscribe((patch) => {
        if (!patch) {
          return;
        }
        this.plansService.patch(plan.id, patch).subscribe(() => {
          this.snackBar.open('Plan mis à jour', 'OK', { duration: 3000 });
          this.load();
        });
      });
  }
}
