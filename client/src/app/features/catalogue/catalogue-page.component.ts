import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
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
import { debounceTime, distinctUntilChanged } from 'rxjs';
import {
  ElementImportReport,
  ElementSignaletique,
  ENVIRONNEMENTS,
} from '../../core/models';
import { ElementsService } from '../../core/services/elements.service';
import { ConfirmDialogComponent } from '../../shared/confirm-dialog.component';
import { EmptyStateComponent } from '../../shared/empty-state.component';
import { LoadingComponent } from '../../shared/loading.component';
import { PageHeaderComponent } from '../../shared/page-header.component';
import { ElementDuplicateDialogComponent } from './element-duplicate-dialog.component';
import { ElementEditDialogComponent } from './element-edit-dialog.component';
import { ImportYamlDialogComponent } from './import-yaml-dialog.component';

@Component({
  selector: 'app-catalogue-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ReactiveFormsModule,
    MatTableModule,
    MatPaginatorModule,
    MatButtonModule,
    MatIconModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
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

  readonly environnements = ENVIRONNEMENTS;
  readonly columns = [
    'code_element',
    'titre',
    'categorie',
    'support',
    'environnement',
    'mode_pose',
    'actions',
  ];

  readonly searchControl = new FormControl('', { nonNullable: true });
  readonly search = signal('');
  readonly categorie = signal('');
  readonly environnement = signal('');
  readonly pageIndex = signal(0);
  readonly pageSize = signal(25);
  readonly total = signal(0);
  readonly elements = signal<ElementSignaletique[]>([]);
  readonly categories = signal<string[]>([]);
  readonly loading = signal(true);
  readonly importing = signal(false);
  readonly report = signal<ElementImportReport | null>(null);

  constructor() {
    this.load();
    this.refreshCategories();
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
      .open(ImportYamlDialogComponent, { width: '560px' })
      .afterClosed()
      .subscribe((selection) => {
        if (!selection) {
          return;
        }
        this.importing.set(true);
        this.service.importYaml(selection.file, selection.useAi).subscribe({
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

  edit(element: ElementSignaletique): void {
    this.dialog
      .open(ElementEditDialogComponent, { data: element, width: '760px' })
      .afterClosed()
      .subscribe((patch) => {
        if (!patch) {
          return;
        }
        this.service.update(element.id, patch).subscribe(() => {
          this.snackBar.open('Élément mis à jour', 'OK', { duration: 3000 });
          this.load();
          this.refreshCategories();
        });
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

  remove(element: ElementSignaletique): void {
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
        this.service.delete(element.id).subscribe(() => {
          this.snackBar.open('Élément supprimé', 'OK', { duration: 3000 });
          this.load();
          this.refreshCategories();
        });
      });
  }
}
