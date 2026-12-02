import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatListModule } from '@angular/material/list';
import { MatSelectModule } from '@angular/material/select';
import { MatSidenavModule } from '@angular/material/sidenav';
import { MatSnackBar } from '@angular/material/snack-bar';
import { MatToolbarModule } from '@angular/material/toolbar';
import {
  Router,
  RouterLink,
  RouterLinkActive,
  RouterOutlet,
} from '@angular/router';
import { Projet } from '../../core/models';
import { ExportService } from '../../core/services/export.service';
import { ProjectContextService } from '../../core/services/project-context.service';
import { ProjetsService } from '../../core/services/projets.service';
import { SettingsService } from '../../core/services/settings.service';

@Component({
  selector: 'app-shell',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    RouterOutlet,
    RouterLink,
    RouterLinkActive,
    MatSidenavModule,
    MatToolbarModule,
    MatListModule,
    MatIconModule,
    MatButtonModule,
    MatFormFieldModule,
    MatSelectModule,
  ],
  templateUrl: './shell.html',
})
export class ShellComponent {
  private readonly projetsService = inject(ProjetsService);
  private readonly context = inject(ProjectContextService);
  private readonly exportService = inject(ExportService);
  private readonly snackBar = inject(MatSnackBar);

  readonly projets = signal<Projet[]>([]);
  readonly settings = inject(SettingsService);
  readonly activeProject = this.context.activeProject;
  readonly activeId = this.context.activeProjectId;
  readonly exporting = signal(false);
  /** Vrai sur les modules à plein écran (éditeur de plan). */
  readonly fullWidth = signal(false);

  constructor() {
    const router = inject(Router);
    this.updateFullWidth(router.url);
    router.events.subscribe(() => this.updateFullWidth(router.url));

    this.projetsService.list().subscribe((projets) => {
      this.projets.set(projets);
      const current = this.context.activeProject();
      if (current && !projets.some((projet) => projet.id === current.id)) {
        this.context.clear();
      }
    });
  }

  private updateFullWidth(url: string): void {
    this.fullWidth.set(url.includes('/implantation'));
  }

  /** Le module implantation occupe toute la largeur de l'écran. */

  onSelect(id: number): void {
    const projet = this.projets().find((item) => item.id === id);
    if (projet) {
      this.context.select(projet);
    }
  }

  exportExcel(): void {
    const projet = this.activeProject();
    if (!projet) {
      return;
    }
    this.exporting.set(true);
    this.exportService.download(projet.id, projet.reference_affaire).subscribe({
      next: () => this.snackBar.open('Export Excel généré', 'OK', { duration: 3000 }),
      complete: () => this.exporting.set(false),
      error: () => this.exporting.set(false),
    });
  }
}
