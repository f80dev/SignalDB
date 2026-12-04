import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
} from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import {
  MAT_DIALOG_DATA,
  MatDialog,
  MatDialogModule,
} from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSnackBar } from '@angular/material/snack-bar';
import { ElementModele3DMeta, ElementSignaletique } from '../../core/models';
import { ElementsService } from '../../core/services/elements.service';
import {
  PromptClipboardDialogComponent,
  PromptClipboardDialogData,
} from '../../shared/prompt-clipboard-dialog.component';
import { Element3dViewerComponent } from './element-3d-viewer.component';
import { countObjGeometry } from './element-3d';

export interface Element3dDialogData {
  element: ElementSignaletique;
  /** Génère immédiatement la représentation via l'IA à l'ouverture. */
  generate?: boolean;
}

/**
 * Fenêtre de visualisation 3D d'un élément de signalétique.
 *
 * Charge la représentation OBJ existante, ou la fait générer par l'IA à la
 * demande, puis affiche le maillage sous three.js.
 */
@Component({
  selector: 'app-element-3d-dialog',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    MatDialogModule,
    MatButtonModule,
    MatIconModule,
    MatProgressBarModule,
    Element3dViewerComponent,
  ],
  template: `
    <h2 mat-dialog-title>
      <mat-icon aria-hidden="true">view_in_ar</mat-icon>
      Représentation 3D — {{ data.element.code_element }}
    </h2>

    <mat-dialog-content class="content">
      @if (generating()) {
        <mat-progress-bar mode="indeterminate" />
        <p class="hint">Génération de la représentation 3D par l'IA…</p>
      } @else if (error(); as message) {
        <p class="error">{{ message }}</p>
      }

      <div class="viewer-host">
        <app-element-3d-viewer
          [obj]="obj()"
          [palette]="palette()"
        />
      </div>

      @if (meta(); as info) {
        <p class="meta">
          @if (info.provider) {
            <span class="chip">{{ info.provider }}</span>
          }
          @if (info.model) {
            <span class="chip">{{ info.model }}</span>
          }
          @if (pieces() !== null) {
            <span class="chip">{{ pieces() }} pièce(s)</span>
          }
          @if (geometry(); as stats) {
            <span class="chip">{{ stats.vertices }} sommets</span>
            <span class="chip">{{ stats.faces }} faces</span>
          }
        </p>
      }
    </mat-dialog-content>

    <mat-dialog-actions align="end">
      <button
        mat-stroked-button
        type="button"
        [disabled]="generating()"
        (click)="regenerate()"
      >
        <mat-icon>auto_awesome</mat-icon>
        {{ obj() ? 'Régénérer' : 'Générer' }}
        {{ manual() ? '(copier / coller)' : 'avec l’IA' }}
      </button>
      <button mat-flat-button type="button" mat-dialog-close>Fermer</button>
    </mat-dialog-actions>
  `,
  styles: [
    `
      .content {
        display: flex;
        flex-direction: column;
        gap: 12px;
        min-width: min(90vw, 720px);
      }
      .viewer-host {
        height: 60vh;
        min-height: 320px;
      }
      .hint,
      .meta {
        margin: 0;
        color: #5f6368;
        font-size: 13px;
      }
      .error {
        margin: 0;
        color: #b3261e;
      }
      .chip {
        display: inline-block;
        margin-right: 6px;
        padding: 2px 8px;
        border-radius: 10px;
        background: #eceff1;
        font-size: 12px;
      }
    `,
  ],
})
export class Element3dDialogComponent {
  private readonly service = inject(ElementsService);
  private readonly snackBar = inject(MatSnackBar);
  private readonly dialog = inject(MatDialog);
  readonly data = inject<Element3dDialogData>(MAT_DIALOG_DATA);

  readonly obj = signal<string | null>(null);
  readonly palette = signal<Record<string, string> | null>(null);
  readonly meta = signal<ElementModele3DMeta | null>(null);
  readonly generating = signal(false);
  readonly error = signal<string | null>(null);
  readonly manual = signal(false);

  readonly pieces = computed(() => {
    const info = this.meta();
    return info?.pieces?.length ?? null;
  });

  readonly geometry = computed(() => {
    const obj = this.obj();
    if (!obj) {
      return null;
    }
    const stats = countObjGeometry(obj);
    return stats.vertices > 0 ? stats : null;
  });

  constructor() {
    this.service.modele3dStatus().subscribe({
      next: (status) => {
        this.manual.set(
          (status.provider ?? '').trim().toLowerCase() === 'manual',
        );
        this.start();
      },
      error: () => {
        this.manual.set(false);
        this.start();
      },
    });
  }

  private start(): void {
    if (this.data.element.has_modele_3d) {
      this.load();
    } else if (this.data.generate) {
      this.regenerate();
    }
  }

  load(): void {
    this.generating.set(true);
    this.error.set(null);
    this.service.modele3d(this.data.element.id).subscribe({
      next: (model) => {
        this.generating.set(false);
        this.apply(model);
      },
      error: (error: unknown) => {
        this.generating.set(false);
        this.error.set(this.detail(error, "Chargement de la représentation 3D impossible."));
      },
    });
  }

  regenerate(): void {
    if (this.manual()) {
      this.openManual();
      return;
    }
    this.generating.set(true);
    this.error.set(null);
    this.service.generateModele3d(this.data.element.id).subscribe({
      next: (model) => {
        this.generating.set(false);
        this.apply(model);
        this.snackBar.open('Représentation 3D générée', 'OK', { duration: 3000 });
      },
      error: (error: unknown) => {
        this.generating.set(false);
        this.error.set(this.detail(error, "La génération 3D a échoué."));
      },
    });
  }

  /** Mode copier / coller : affiche le prompt et applique la réponse collée. */
  private openManual(): void {
    if (this.generating()) {
      return;
    }
    this.generating.set(true);
    this.error.set(null);
    this.service.modele3dPrompt(this.data.element.id).subscribe({
      next: ({ prompt }) => {
        this.generating.set(false);
        const data: PromptClipboardDialogData = {
          title: 'Génération 3D (copier / coller)',
          prompt,
          instructions:
            'Copiez ce prompt, collez-le dans DeepSeek ou Claude, puis collez ' +
            'la réponse JSON ci-dessous. La maquette sera convertie et ' +
            'enregistrée sur l’élément.',
          responseLabel: "Réponse de l'IA (JSON)",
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
              this.applyManual(result.yaml);
            }
          });
      },
      error: () => {
        this.generating.set(false);
        this.error.set('Génération du prompt 3D impossible.');
      },
    });
  }

  private applyManual(content: string): void {
    if (this.generating()) {
      return;
    }
    this.generating.set(true);
    this.error.set(null);
    this.service.applyModele3d(this.data.element.id, content).subscribe({
      next: (model) => {
        this.generating.set(false);
        this.apply(model);
        this.snackBar.open('Représentation 3D enregistrée', 'OK', {
          duration: 3000,
        });
      },
      error: (error: unknown) => {
        this.generating.set(false);
        this.error.set(
          this.detail(error, 'Réponse IA illisible : impossible de construire le modèle 3D.'),
        );
      },
    });
  }

  private apply(model: { obj: string; palette: Record<string, string>; meta: ElementModele3DMeta }): void {
    this.obj.set(model.obj);
    this.palette.set(model.palette);
    this.meta.set(model.meta);
  }

  private detail(error: unknown, fallback: string): string {
    const detail = (error as { error?: { detail?: unknown } })?.error?.detail;
    return typeof detail === 'string' ? detail : fallback;
  }
}
