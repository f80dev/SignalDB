import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';
import { BreakpointObserver } from '@angular/cdk/layout';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatListModule } from '@angular/material/list';
import { MatSelectModule } from '@angular/material/select';
import { MatSidenavModule, MatDrawerMode } from '@angular/material/sidenav';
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

/** En dessous de cette largeur le menu latéral devient un tiroir superposé. */
const MOBILE_BREAKPOINT = '(max-width: 768px)';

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
  template: `
    <mat-sidenav-container class="shell">
      <mat-sidenav
        class="sidenav"
        [mode]="sidenavMode()"
        [opened]="sidenavOpened()"
        (openedChange)="sidenavOpened.set($event)"
      >
        <div class="brand">
          <mat-icon>signpost</mat-icon>
          <span>SignalDB</span>
        </div>
        <mat-nav-list>
          <a mat-list-item routerLink="/projets" routerLinkActive="active" (click)="closeOnMobile()">
            <mat-icon matListItemIcon>folder_open</mat-icon>
            <span matListItemTitle>Projets</span>
          </a>
          <a mat-list-item routerLink="/plans" routerLinkActive="active" (click)="closeOnMobile()">
            <mat-icon matListItemIcon>map</mat-icon>
            <span matListItemTitle>Plans</span>
          </a>
          <a mat-list-item routerLink="/catalogue" routerLinkActive="active" (click)="closeOnMobile()">
            <mat-icon matListItemIcon>view_list</mat-icon>
            <span matListItemTitle>Catalogue</span>
          </a>
          <a mat-list-item routerLink="/settings" routerLinkActive="active" (click)="closeOnMobile()">
            <mat-icon matListItemIcon>settings</mat-icon>
            <span matListItemTitle>Paramètres</span>
          </a>
          <a mat-list-item routerLink="/admin" routerLinkActive="active" (click)="closeOnMobile()">
            <mat-icon matListItemIcon>admin_panel_settings</mat-icon>
            <span matListItemTitle>Administration</span>
          </a>
        </mat-nav-list>
      </mat-sidenav>

      <mat-sidenav-content>
        <mat-toolbar class="toolbar">
          <button
            mat-icon-button
            class="menu-toggle"
            type="button"
            (click)="toggleSidenav()"
            [attr.aria-expanded]="sidenavOpened()"
            aria-label="Afficher ou masquer le menu"
          >
            <mat-icon>menu</mat-icon>
          </button>
          <span class="spacer"></span>
          @if (projets().length > 0) {
            <mat-form-field appearance="outline" subscriptSizing="dynamic" class="project-select">
              <mat-label>Projet actif</mat-label>
              <mat-select [value]="activeId()" (selectionChange)="onSelect($event.value)">
                @for (projet of projets(); track projet.id) {
                  <mat-option [value]="projet.id">
                    {{ projet.reference_affaire }} — {{ projet.nom }}
                  </mat-option>
                }
              </mat-select>
            </mat-form-field>
          }
          <button
            mat-stroked-button
            [disabled]="!activeProject() || exporting()"
            (click)="exportExcel()"
          >
            <mat-icon>download</mat-icon>
            Exporter Excel
          </button>
        </mat-toolbar>
        <main class="content" [class.content--full]="fullWidth()">
          <router-outlet />
        </main>
      </mat-sidenav-content>
    </mat-sidenav-container>
  `,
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
  /** Vrai sur les petits écrans (téléphone) : le menu devient un tiroir superposé. */
  readonly isMobile = signal(false);
  readonly sidenavMode = signal<MatDrawerMode>('side');
  readonly sidenavOpened = signal(true);

  constructor() {
    const router = inject(Router);
    this.updateFullWidth(router.url);
    router.events.subscribe(() => this.updateFullWidth(router.url));

    const breakpoints = inject(BreakpointObserver);
    const isMobileNow = this.matchMobile();
    this.isMobile.set(isMobileNow);
    this.sidenavMode.set(isMobileNow ? 'over' : 'side');
    this.sidenavOpened.set(!isMobileNow);
    breakpoints.observe(MOBILE_BREAKPOINT).subscribe(({ matches }) => {
      this.isMobile.set(matches);
      this.sidenavMode.set(matches ? 'over' : 'side');
      this.sidenavOpened.set(!matches);
    });

    this.projetsService.list().subscribe((projets) => {
      this.projets.set(projets);
      const current = this.context.activeProject();
      if (current && !projets.some((projet) => projet.id === current.id)) {
        this.context.clear();
      }
    });
  }

  private matchMobile(): boolean {
    return (
      typeof window !== 'undefined' &&
      typeof window.matchMedia === 'function' &&
      window.matchMedia(MOBILE_BREAKPOINT).matches
    );
  }

  /** Ouvre ou replie le menu latéral. */
  toggleSidenav(): void {
    this.sidenavOpened.set(!this.sidenavOpened());
  }

  /** Ferme le tiroir après une navigation sur mobile. */
  closeOnMobile(): void {
    if (this.isMobile()) {
      this.sidenavOpened.set(false);
    }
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
