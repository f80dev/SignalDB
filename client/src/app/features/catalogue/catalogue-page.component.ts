import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { HttpErrorResponse } from '@angular/common/http';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatDialog } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatSnackBar } from '@angular/material/snack-bar';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';
import { Router, RouterLink } from '@angular/router';
import { debounceTime, distinctUntilChanged } from 'rxjs';
import {
  ElementImportReport,
  ElementSignaletique,
  ENVIRONNEMENTS,
  Projet,
} from '../../core/models';
import { AiSettingsService } from '../../core/services/ai-settings.service';
import { ElementsService } from '../../core/services/elements.service';
import { ProjectContextService } from '../../core/services/project-context.service';
import { ProjetsService } from '../../core/services/projets.service';
import { SettingsService } from '../../core/services/settings.service';
import { ConfirmDialogComponent } from '../../shared/confirm-dialog.component';
import { EmptyStateComponent } from '../../shared/empty-state.component';
import { LoadingComponent } from '../../shared/loading.component';
import { PageHeaderComponent } from '../../shared/page-header.component';
import {
  PromptClipboardDialogComponent,
  PromptClipboardDialogData,
} from '../../shared/prompt-clipboard-dialog.component';
import { Element3dDialogComponent } from './element-3d-dialog.component';
import { ElementDuplicateDialogComponent } from './element-duplicate-dialog.component';
import { ImportDialogComponent } from './import-dialog.component';

@Component({
  selector: 'app-catalogue-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ReactiveFormsModule,
    RouterLink,
    MatTableModule,
    MatPaginatorModule,
    MatButtonModule,
    MatIconModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatCheckboxModule,
    MatTooltipModule,
    MatProgressBarModule,
    PageHeaderComponent,
    LoadingComponent,
    EmptyStateComponent,
  ],
  templateUrl: './catalogue-page.html',
})
export class CataloguePageComponent {
  private readonly service = inject(ElementsService);
  private readonly dialog = inject(MatDialog);
  private readonly snackBar = inject(MatSnackBar);
  private readonly router = inject(Router);
  private readonly settings = inject(SettingsService);
  private readonly aiSettings = inject(AiSettingsService);
  private readonly projectContext = inject(ProjectContextService);
  private readonly projets = inject(ProjetsService);

  readonly environnements = ENVIRONNEMENTS;
  readonly columns = [
    'code_element',
    'titre',
    'categorie',
    'projet',
    'support',
    'environnement',
    'mode_pose',
    'actions',
  ];

  readonly searchControl = new FormControl('', { nonNullable: true });
  readonly search = signal('');
  readonly categorie = signal('');
  readonly environnement = signal('');
  /** true = tous les projets, false = uniquement le projet en cours. */
  readonly tousProjets = signal(true);
  readonly activeProject = this.projectContext.activeProject;
  readonly pageIndex = signal(0);
  readonly pageSize = signal(25);
  readonly total = signal(0);
  readonly elements = signal<ElementSignaletique[]>([]);
  readonly categories = signal<string[]>([]);
  readonly projects = signal<Projet[]>([]);
  readonly loading = signal(true);
  readonly importing = signal(false);
  readonly report = signal<ElementImportReport | null>(null);

  constructor() {
    this.load();
    this.refreshCategories();
    this.refreshProjects();
    this.aiSettings.load().subscribe({
      next: () => undefined,
      error: () => undefined,
    });
    this.searchControl.valueChanges
      .pipe(debounceTime(300), distinctUntilChanged())
      .subscribe((value) => {
        this.search.set(value);
        this.pageIndex.set(0);
        this.load();
      });
  }

  clearReport(): void {
    this.report.set(null);
  }

  load(): void {
    this.loading.set(true);
    this.service
      .list({
        page: this.pageIndex() + 1,
        page_size: this.pageSize(),
        categorie: this.categorie() || null,
        environnement: this.environnement() || null,
        search: this.search() || null,
        projet_id: this.tousProjets()
          ? null
          : this.projectContext.activeProjectId(),
      })
      .subscribe({
        next: (page) => {
          this.elements.set(page.items);
          this.total.set(page.total);
          this.loading.set(false);
        },
        error: () => this.loading.set(false),
      });
  }

  refreshCategories(): void {
    this.service.list({ page_size: 200 }).subscribe((page) => {
      const values = Array.from(
        new Set(page.items.map((item) => item.categorie).filter(Boolean)),
      ).sort((a, b) => a.localeCompare(b));
      this.categories.set(values);
    });
  }

  /** Charge la liste des projets (filtre et libellé de la colonne « Projet »). */
  refreshProjects(): void {
    this.projets.list().subscribe({
      next: (projects) => this.projects.set(projects),
      error: () => this.projects.set([]),
    });
  }

  /** Libellé du projet de rattachement d'un élément. */
  projetLabel(projetId: number | null | undefined): string {
    if (!projetId) {
      return 'Catalogue global';
    }
    const projet = this.projects().find((item) => item.id === projetId);
    return projet
      ? `${projet.reference_affaire} — ${projet.nom}`
      : `Projet #${projetId}`;
  }

  /** Bascule entre « tous les projets » et « uniquement le projet en cours ». */
  setTousProjets(value: boolean): void {
    this.tousProjets.set(value);
    this.pageIndex.set(0);
    this.load();
  }

  setCategorie(value: string): void {
    this.categorie.set(value);
    this.pageIndex.set(0);
    this.load();
  }

  setEnvironnement(value: string): void {
    this.environnement.set(value);
    this.pageIndex.set(0);
    this.load();
  }

  onPage(event: PageEvent): void {
    this.pageIndex.set(event.pageIndex);
    this.pageSize.set(event.pageSize);
    this.load();
  }

  openImport(): void {
    this.dialog
      .open(ImportDialogComponent, { width: '560px' })
      .afterClosed()
      .subscribe((selection) => {
        if (!selection) {
          return;
        }
        if (selection.source === 'pdf') {
          if (this.aiSettings.settings()?.ai_provider === 'manual') {
            this.openManualDocumentImport(selection.file);
          } else {
            this.importDocument(selection.file);
          }
          return;
        }
        this.importing.set(true);
        this.service
          .importYaml(
            selection.file,
            selection.useAi,
            this.projectContext.activeProjectId(),
          )
          .subscribe({
            next: (report) => {
              this.report.set(report);
              this.snackBar.open(
                `Import terminé : ${report.created} créés, ${report.updated} mis à jour`,
                'OK',
                { duration: 5000 },
              );
              this.load();
              this.refreshCategories();
            },
            complete: () => this.importing.set(false),
            error: () => this.importing.set(false),
          });
      });
  }

  /** Analyse le document PDF, crée l'élément et l'ouvre en mode édition. */
  private importDocument(file: File): void {
    this.importing.set(true);
    this.service
      .importDocument(file, this.projectContext.activeProjectId())
      .subscribe({
      next: (element) => {
        this.importing.set(false);
        this.snackBar.open(
          `Élément ${element.code_element} créé depuis le document`,
          'OK',
          { duration: 5000 },
        );
        void this.router.navigate(['/catalogue', element.id]);
      },
      error: () => this.importing.set(false),
    });
  }

  /**
   * Mode manuel : récupère le prompt `analyse_element.md`, l'affiche dans la
   * boîte de dialogue puis importe la réponse collée comme fichier YAML.
   */
  private openManualDocumentImport(file: File): void {
    this.importing.set(true);
    this.service.documentPrompt(file).subscribe({
      next: ({ prompt, document_name }) => {
        this.importing.set(false);
        const data: PromptClipboardDialogData = {
          title: 'Analyse du document (copier / coller)',
          prompt,
          instructions:
            'Copiez ce prompt, collez-le dans DeepSeek ou Claude, puis collez la ' +
            'réponse (JSON ou YAML) ci-dessous. Le résultat sera importé comme ' +
            'fichier YAML pour créer l’élément.',
          responseLabel: "Réponse de l'IA (YAML / JSON)",
        };
        this.dialog
          .open(PromptClipboardDialogComponent, {
            data,
            width: '760px',
            maxWidth: '95vw',
          })
          .afterClosed()
          .subscribe((result) => {
            if (result?.yaml) {
              this.importAnalysisYaml(result.yaml, document_name);
            }
          });
      },
      error: () => {
        this.importing.set(false);
        this.snackBar.open('Génération du prompt impossible', 'OK', {
          duration: 5000,
        });
      },
    });
  }

  /** Envoie la réponse de l'IA sous forme de fichier YAML pour créer l'élément. */
  private importAnalysisYaml(content: string, sourceName: string): void {
    const base = sourceName.replace(/\.[^.]+$/, '') || 'element';
    const file = new File([content], `${base}.yaml`, {
      type: 'application/yaml',
    });
    this.importing.set(true);
    this.service
      .importAnalysisYaml(file, this.projectContext.activeProjectId())
      .subscribe({
      next: (element) => {
        this.importing.set(false);
        this.snackBar.open(
          `Élément ${element.code_element} créé depuis la réponse IA`,
          'OK',
          { duration: 5000 },
        );
        void this.router.navigate(['/catalogue', element.id]);
      },
      error: () => {
        this.importing.set(false);
        this.snackBar.open(
          'Réponse IA illisible : impossible de créer l’élément',
          'OK',
          { duration: 6000 },
        );
      },
    });
  }

  duplicate(element: ElementSignaletique): void {
    this.dialog
      .open(ElementDuplicateDialogComponent, { data: element, width: '700px' })
      .afterClosed()
      .subscribe((payload) => {
        if (!payload) {
          return;
        }
        this.service.duplicate(element.id, payload).subscribe((created) => {
          this.snackBar.open(
            `${created.length} élément(s) dupliqué(s)`,
            'OK',
            { duration: 3000 },
          );
          this.load();
        });
      });
  }

  /** Ouvre la fenêtre de visualisation 3D de l'élément. */
  view3d(element: ElementSignaletique): void {
    this.dialog
      .open(Element3dDialogComponent, {
        data: { element, generate: !element.has_modele_3d },
        width: '860px',
        maxWidth: '95vw',
      })
      .afterClosed()
      .subscribe(() => this.load());
  }

  remove(element: ElementSignaletique): void {
    if (!this.settings.confirmDelete()) {
      this.deleteElement(element);
      return;
    }
    this.dialog
      .open(ConfirmDialogComponent, {
        data: {
          message: `Supprimer l'élément ${element.code_element} ?`,
          confirmLabel: 'Supprimer',
        },
      })
      .afterClosed()
      .subscribe((confirmed) => {
        if (!confirmed) {
          return;
        }
        this.deleteElement(element);
      });
  }

  private deleteElement(element: ElementSignaletique, force = false): void {
    this.service.delete(element.id, force).subscribe({
      next: () => {
        this.snackBar.open('Élément supprimé', 'OK', { duration: 3000 });
        this.load();
        this.refreshCategories();
      },
      error: (error: HttpErrorResponse) => {
        if (error.status === 409 && !force) {
          this.confirmForceDelete(element, error);
        }
        // Les autres erreurs sont déjà signalées par l'intercepteur global.
      },
    });
  }

  /**
   * L'élément est utilisé par des implantations : on propose de les
   * supprimer avec l'élément (suppression forcée).
   */
  private confirmForceDelete(
    element: ElementSignaletique,
    error: HttpErrorResponse,
  ): void {
    const detail = error.error?.detail as
      | { conflicts?: string[] }
      | undefined;
    const conflicts = Array.isArray(detail?.conflicts) ? detail.conflicts : [];
    const count = conflicts.length;
    const message =
      `L'élément ${element.code_element} est utilisé par ` +
      (count > 0 ? `${count} implantation(s) (${conflicts.join(', ')})` : 'des implantations') +
      '. Supprimer aussi ces implantations ?';
    this.dialog
      .open(ConfirmDialogComponent, {
        data: { message, confirmLabel: 'Supprimer tout' },
      })
      .afterClosed()
      .subscribe((confirmed) => {
        if (confirmed) {
          this.deleteElement(element, true);
        }
      });
  }
}
