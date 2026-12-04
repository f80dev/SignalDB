import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatDialog } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatSnackBar } from '@angular/material/snack-bar';
import { MatTooltipModule } from '@angular/material/tooltip';
import { ActivatedRoute, Router } from '@angular/router';
import {
  ElementCreatePayload,
  ElementImageAnalysis,
  ElementModele3D,
  ElementModele3DMeta,
  ElementSignaletique,
  ElementUpdate,
  ENVIRONNEMENTS,
  MODES_POSE,
} from '../../core/models';
import { ElementsService } from '../../core/services/elements.service';
import { ConfirmDialogComponent } from '../../shared/confirm-dialog.component';
import { EmptyStateComponent } from '../../shared/empty-state.component';
import { LoadingComponent } from '../../shared/loading.component';
import { PageHeaderComponent } from '../../shared/page-header.component';
import {
  PromptClipboardDialogComponent,
  PromptClipboardDialogData,
} from '../../shared/prompt-clipboard-dialog.component';
import { Element3dDialogComponent } from './element-3d-dialog.component';
import { Element3dViewerComponent } from './element-3d-viewer.component';

type DimensionsValue = Record<string, unknown> | unknown[] | null;

const ACCEPTED_IMAGE_TYPES = ['image/png', 'image/jpeg', 'image/webp', 'image/gif'];
const MAX_IMAGE_BYTES = 8 * 1024 * 1024;
const MAX_PDF_BYTES = 100 * 1024 * 1024;
const MAX_OBJ_BYTES = 4 * 1024 * 1024;

@Component({
  selector: 'app-element-editor-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ReactiveFormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatCheckboxModule,
    MatButtonModule,
    MatIconModule,
    MatTooltipModule,
    MatProgressBarModule,
    PageHeaderComponent,
    LoadingComponent,
    EmptyStateComponent,
    Element3dViewerComponent,
  ],
  templateUrl: './element-editor-page.html',
})
export class ElementEditorPageComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly service = inject(ElementsService);
  private readonly dialog = inject(MatDialog);
  private readonly snackBar = inject(MatSnackBar);
  private readonly fb = inject(FormBuilder);
  private readonly destroyRef = inject(DestroyRef);

  readonly environnements = ENVIRONNEMENTS;
  readonly modes = MODES_POSE;
  readonly acceptedTypes = ACCEPTED_IMAGE_TYPES.join(',');

  readonly loading = signal(true);
  readonly saving = signal(false);
  readonly missing = signal(false);
  readonly isCreation = signal(false);
  readonly element = signal<ElementSignaletique | null>(null);
  readonly dirty = signal(false);
  readonly dimensionsError = signal<string | null>(null);

  readonly imageFile = signal<File | null>(null);
  readonly imagePreview = signal<string | null>(null);
  readonly imageError = signal<string | null>(null);
  readonly analyzing = signal(false);
  readonly analysis = signal<ElementImageAnalysis | null>(null);
  readonly analysisError = signal<string | null>(null);
  readonly visionConfigured = signal(true);
  readonly visionProvider = signal<string | null>(null);
  readonly filledFields = signal<string[]>([]);
  readonly dragging = signal(false);

  readonly documentFile = signal<File | null>(null);
  readonly documentError = signal<string | null>(null);
  readonly analyzingDocument = signal(false);
  readonly documentAnalysis = signal<ElementImageAnalysis | null>(null);
  readonly documentAnalysisError = signal<string | null>(null);
  readonly documentFilledFields = signal<string[]>([]);
  readonly documentConfigured = signal(true);
  readonly documentManual = signal(false);
  readonly documentProvider = signal<string | null>(null);
  readonly draggingDocument = signal(false);

  readonly obj3d = signal<string | null>(null);
  readonly palette3d = signal<Record<string, string> | null>(null);
  readonly meta3d = signal<ElementModele3DMeta | null>(null);
  readonly generating3d = signal(false);
  readonly error3d = signal<string | null>(null);
  readonly threeDManual = signal(false);
  readonly threeDProvider = signal<string | null>(null);

  readonly form = this.fb.group({
    code_element: ['', [Validators.required, Validators.maxLength(60)]],
    code_support: ['', [Validators.maxLength(30)]],
    titre: ['', [Validators.required, Validators.maxLength(255)]],
    categorie: ['', [Validators.required, Validators.maxLength(120)]],
    environnement: [null as string | null],
    mode_pose: [null as string | null],
    nombre_faces: [null as number | null, [Validators.min(1)]],
    hauteur_pose_pmr_mm: [null as number | null, [Validators.min(0)]],
    support_materiau: [''],
    fixation_standard: [''],
    typographie_standard: ['', [Validators.maxLength(120)]],
    decoration_standard: [''],
    dimensions_mm: [''],
    prix_unitaire_ref_ht: [null as number | null, [Validators.min(0)]],
    est_modulable: [false],
  });

  constructor() {
    this.form.valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.dirty.set(true));

    this.route.paramMap
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((params) => {
        const raw = params.get('id');
        if (raw === null) {
          this.isCreation.set(true);
          this.element.set(null);
          this.fillForm(null);
          this.loading.set(false);
          this.missing.set(false);
          return;
        }
        this.isCreation.set(false);
        const id = Number(raw);
        if (!Number.isFinite(id) || id <= 0) {
          this.loading.set(false);
          this.missing.set(true);
          return;
        }
        this.load(id);
      });

    this.service
      .visionStatus()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (status) => {
          this.visionConfigured.set(status.configured);
          this.visionProvider.set(status.provider);
        },
        error: () => this.visionConfigured.set(false),
      });

    this.service
      .documentStatus()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (status) => {
          this.documentConfigured.set(status.configured);
          this.documentManual.set(
            (status.provider ?? '').trim().toLowerCase() === 'manual',
          );
          this.documentProvider.set(status.provider);
        },
        error: () => this.documentConfigured.set(false),
      });

    this.service
      .modele3dStatus()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (status) => {
          this.threeDManual.set(
            (status.provider ?? '').trim().toLowerCase() === 'manual',
          );
          this.threeDProvider.set(status.provider);
        },
        error: () => this.threeDManual.set(false),
      });

    this.destroyRef.onDestroy(() => this.releasePreview());
  }

  load(id: number): void {
    this.loading.set(true);
    this.missing.set(false);
    this.service.get(id).subscribe({
      next: (element) => {
        this.element.set(element);
        this.fillForm(element);
        this.loading.set(false);
        if (element.has_modele_3d) {
          this.loadModele3d(id);
        }
      },
      error: () => {
        this.element.set(null);
        this.loading.set(false);
        this.missing.set(true);
      },
    });
  }

  /** Charge la représentation 3D déjà enregistrée pour l'élément. */
  loadModele3d(id: number): void {
    this.service.modele3d(id).subscribe({
      next: (model) => {
        this.obj3d.set(model.obj);
        this.palette3d.set(model.palette);
        this.meta3d.set(model.meta);
      },
      error: () => this.obj3d.set(null),
    });
  }

  /** Génère la représentation 3D de l'élément avec l'IA. */
  generateModele3d(): void {
    const element = this.element();
    if (!element || this.generating3d()) {
      return;
    }
    if (this.threeDManual()) {
      this.openManualModele3d();
      return;
    }
    this.generating3d.set(true);
    this.error3d.set(null);
    this.service.generateModele3d(element.id).subscribe({
      next: (model) => {
        this.generating3d.set(false);
        this.applyModele3dResult(model);
        this.snackBar.open('Représentation 3D générée', 'OK', { duration: 3000 });
      },
      error: (error: unknown) => {
        this.generating3d.set(false);
        const detail = (error as { error?: { detail?: unknown } })?.error?.detail;
        this.error3d.set(
          typeof detail === 'string'
            ? detail
            : 'La génération de la représentation 3D a échoué.',
        );
      },
    });
  }

  /**
   * Mode copier / coller : récupère le prompt `gen_3d.md` pour l'élément,
   * l'affiche dans la boîte de dialogue dédiée, puis enregistre la réponse.
   */
  private openManualModele3d(): void {
    const element = this.element();
    if (!element || this.generating3d()) {
      return;
    }
    this.generating3d.set(true);
    this.error3d.set(null);
    this.service.modele3dPrompt(element.id).subscribe({
      next: ({ prompt }) => {
        this.generating3d.set(false);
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
              this.applyManualModele3d(result.yaml);
            }
          });
      },
      error: () => {
        this.generating3d.set(false);
        this.error3d.set('Génération du prompt 3D impossible.');
      },
    });
  }

  /** Convertit et enregistre la réponse IA collée manuellement. */
  private applyManualModele3d(content: string): void {
    const element = this.element();
    if (!element || this.generating3d()) {
      return;
    }
    this.generating3d.set(true);
    this.error3d.set(null);
    this.service.applyModele3d(element.id, content).subscribe({
      next: (model) => {
        this.generating3d.set(false);
        this.applyModele3dResult(model);
        this.snackBar.open('Représentation 3D enregistrée', 'OK', {
          duration: 3000,
        });
      },
      error: (error: unknown) => {
        this.generating3d.set(false);
        const detail = (error as { error?: { detail?: unknown } })?.error?.detail;
        this.error3d.set(
          typeof detail === 'string'
            ? detail
            : 'Réponse IA illisible : impossible de construire le modèle 3D.',
        );
      },
    });
  }

  /** Applique un modèle 3D renvoyé par le serveur aux signaux de l'écran. */
  private applyModele3dResult(model: ElementModele3D): void {
    this.obj3d.set(model.obj);
    this.palette3d.set(model.palette);
    this.meta3d.set(model.meta);
    this.markHasModele3d(true);
  }

  /** Marque l'élément courant comme disposant (ou non) d'une représentation 3D. */
  private markHasModele3d(value: boolean): void {
    const element = this.element();
    if (element) {
      this.element.set({ ...element, has_modele_3d: value });
    }
  }

  /** Ouvre la fenêtre de visualisation 3D (grand format). */
  openModele3d(): void {
    const element = this.element();
    if (!element) {
      return;
    }
    this.dialog
      .open(Element3dDialogComponent, {
        data: { element, generate: !element.has_modele_3d },
        width: '860px',
        maxWidth: '95vw',
      })
      .afterClosed()
      .subscribe(() => this.loadModele3d(element.id));
  }

  onObjSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) {
      return;
    }
    this.uploadModele3d(file);
  }

  /** Remplace la représentation 3D par un fichier OBJ fourni manuellement. */
  uploadModele3d(file: File): void {
    const element = this.element();
    if (!element || this.generating3d()) {
      return;
    }
    if (!file.name.toLowerCase().endsWith('.obj')) {
      this.error3d.set('Format non supporté : utilisez un fichier .obj.');
      return;
    }
    if (file.size > MAX_OBJ_BYTES) {
      this.error3d.set('Fichier OBJ trop volumineux (4 Mo maximum).');
      return;
    }
    this.generating3d.set(true);
    this.error3d.set(null);
    this.service.uploadModele3d(element.id, file).subscribe({
      next: (model) => {
        this.generating3d.set(false);
        this.obj3d.set(model.obj);
        this.palette3d.set(model.palette);
        this.meta3d.set(model.meta);
        this.markHasModele3d(true);
        this.snackBar.open('Représentation 3D importée', 'OK', { duration: 3000 });
      },
      error: (error: unknown) => {
        this.generating3d.set(false);
        const detail = (error as { error?: { detail?: unknown } })?.error?.detail;
        this.error3d.set(
          typeof detail === 'string'
            ? detail
            : "L'import du fichier OBJ a échoué.",
        );
      },
    });
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (file) {
      this.setImage(file);
    }
  }

  onDragOver(event: DragEvent): void {
    event.preventDefault();
    this.dragging.set(true);
  }

  onDragLeave(): void {
    this.dragging.set(false);
  }

  onDrop(event: DragEvent): void {
    event.preventDefault();
    this.dragging.set(false);
    const file = event.dataTransfer?.files?.[0];
    if (file) {
      this.setImage(file);
    }
  }

  setImage(file: File): void {
    this.imageError.set(null);
    this.analysisError.set(null);
    this.analysis.set(null);
    this.filledFields.set([]);

    if (!ACCEPTED_IMAGE_TYPES.includes(file.type)) {
      this.imageError.set(
        'Format non supporté : utilisez une image PNG, JPEG, WebP ou GIF.',
      );
      return;
    }
    if (file.size > MAX_IMAGE_BYTES) {
      this.imageError.set('Image trop volumineuse (8 Mo maximum).');
      return;
    }

    this.releasePreview();
    this.imageFile.set(file);
    this.imagePreview.set(URL.createObjectURL(file));
  }

  clearImage(): void {
    this.releasePreview();
    this.imageFile.set(null);
    this.analysis.set(null);
    this.analysisError.set(null);
    this.imageError.set(null);
    this.filledFields.set([]);
  }

  analyzeImage(): void {
    const file = this.imageFile();
    if (!file || this.analyzing()) {
      return;
    }
    this.analyzing.set(true);
    this.analysisError.set(null);
    this.service.analyzeImage(file).subscribe({
      next: (analysis) => {
        this.analyzing.set(false);
        this.analysis.set(analysis);
        this.filledFields.set(this.applyAnalysis(analysis, "l'image"));
      },
      error: (error: unknown) => {
        this.analyzing.set(false);
        const detail = (error as { error?: { detail?: unknown } })?.error?.detail;
        this.analysisError.set(
          typeof detail === 'string'
            ? detail
            : "L'analyse de l'image a échoué.",
        );
      },
    });
  }

  onDocumentSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (file) {
      this.setDocument(file);
    }
  }

  onDocumentDragOver(event: DragEvent): void {
    event.preventDefault();
    this.draggingDocument.set(true);
  }

  onDocumentDragLeave(): void {
    this.draggingDocument.set(false);
  }

  onDocumentDrop(event: DragEvent): void {
    event.preventDefault();
    this.draggingDocument.set(false);
    const file = event.dataTransfer?.files?.[0];
    if (file) {
      this.setDocument(file);
    }
  }

  setDocument(file: File): void {
    this.documentError.set(null);
    this.documentAnalysisError.set(null);
    this.documentAnalysis.set(null);
    this.documentFilledFields.set([]);

    const isPdf =
      file.type === 'application/pdf' ||
      file.name.toLowerCase().endsWith('.pdf');
    if (!isPdf) {
      this.documentError.set('Format non supporté : utilisez un fichier PDF.');
      return;
    }
    if (file.size > MAX_PDF_BYTES) {
      this.documentError.set('PDF trop volumineux (100 Mo maximum).');
      return;
    }

    this.documentFile.set(file);
  }

  clearDocument(): void {
    this.documentFile.set(null);
    this.documentError.set(null);
    this.documentAnalysis.set(null);
    this.documentAnalysisError.set(null);
    this.documentFilledFields.set([]);
  }

  analyzeDocument(): void {
    const file = this.documentFile();
    if (!file || this.analyzingDocument()) {
      return;
    }
    if (this.documentManual()) {
      this.openManualDocumentAnalysis(file);
      return;
    }
    this.analyzingDocument.set(true);
    this.documentAnalysisError.set(null);
    this.service.analyzeDocument(file).subscribe({
      next: (analysis) => {
        this.analyzingDocument.set(false);
        this.documentAnalysis.set(analysis);
        this.documentFilledFields.set(
          this.applyAnalysis(analysis, 'le document'),
        );
      },
      error: (error: unknown) => {
        this.analyzingDocument.set(false);
        const detail = (error as { error?: { detail?: unknown } })?.error?.detail;
        this.documentAnalysisError.set(
          typeof detail === 'string'
            ? detail
            : "L'analyse du document a échoué.",
        );
      },
    });
  }

  /**
   * Mode copier / coller : rend le prompt pour le document, laisse l'opérateur
   * interroger DeepSeek ou Claude, puis applique la réponse au formulaire.
   */
  private openManualDocumentAnalysis(file: File): void {
    this.analyzingDocument.set(true);
    this.documentAnalysisError.set(null);
    this.service.documentPrompt(file).subscribe({
      next: ({ prompt, document_name }) => {
        this.analyzingDocument.set(false);
        const data: PromptClipboardDialogData = {
          title: 'Analyse du document (copier / coller)',
          prompt,
          instructions:
            'Copiez ce prompt, collez-le dans DeepSeek ou Claude, puis collez la ' +
            'réponse (JSON ou YAML) ci-dessous. Les champs extraits pré-rempliront ' +
            'la fiche de l’élément.',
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
              this.parseManualDocumentAnalysis(result.yaml, document_name);
            }
          });
      },
      error: () => {
        this.analyzingDocument.set(false);
        this.documentAnalysisError.set(
          'Génération du prompt impossible : le PDF est peut-être scanné.',
        );
      },
    });
  }

  /** Normalise la réponse IA collée et pré-remplit le formulaire. */
  private parseManualDocumentAnalysis(
    content: string,
    sourceName: string,
  ): void {
    const base = sourceName.replace(/\.[^.]+$/, '') || 'document';
    const file = new File([content], `${base}.yaml`, {
      type: 'application/yaml',
    });
    this.analyzingDocument.set(true);
    this.documentAnalysisError.set(null);
    this.service.parseAnalysisYaml(file).subscribe({
      next: (analysis) => {
        this.analyzingDocument.set(false);
        this.documentAnalysis.set(analysis);
        this.documentFilledFields.set(
          this.applyAnalysis(analysis, 'la réponse IA'),
        );
      },
      error: (error: unknown) => {
        this.analyzingDocument.set(false);
        const detail = (error as { error?: { detail?: unknown } })?.error?.detail;
        this.documentAnalysisError.set(
          typeof detail === 'string'
            ? detail
            : 'Réponse IA illisible : impossible de pré-remplir la fiche.',
        );
      },
    });
  }

  save(): void {
    if (this.saving()) {
      return;
    }

    const dimensions = this.parseDimensions();
    if (dimensions === 'invalid') {
      this.dimensionsError.set(
        'Dimensions illisibles : attendu un objet ou un tableau JSON valide.',
      );
      this.form.controls.dimensions_mm.markAsTouched();
      this.focusFirstInvalid();
      return;
    }
    this.dimensionsError.set(null);

    if (this.form.invalid) {
      this.form.markAllAsTouched();
      this.focusFirstInvalid();
      return;
    }

    if (this.isCreation()) {
      this.create(dimensions);
      return;
    }

    const element = this.element();
    if (!element) {
      return;
    }
    const patch = this.buildPatch(element, dimensions);
    if (Object.keys(patch).length === 0) {
      this.dirty.set(false);
      this.snackBar.open('Aucune modification à enregistrer', 'OK', {
        duration: 3000,
      });
      return;
    }

    this.saving.set(true);
    this.service.update(element.id, patch).subscribe({
      next: (updated) => {
        this.saving.set(false);
        this.element.set(updated);
        this.fillForm(updated);
        this.snackBar.open('Élément mis à jour', 'OK', { duration: 3000 });
      },
      error: () => this.saving.set(false),
    });
  }

  revert(): void {
    this.fillForm(this.element());
    this.snackBar.open('Modifications annulées', 'OK', { duration: 3000 });
  }

  back(): void {
    if (!this.dirty()) {
      void this.router.navigate(['/catalogue']);
      return;
    }
    this.dialog
      .open(ConfirmDialogComponent, {
        data: {
          message: 'Des modifications non enregistrées seront perdues. Quitter ?',
          confirmLabel: 'Quitter',
        },
      })
      .afterClosed()
      .subscribe((confirmed) => {
        if (confirmed) {
          void this.router.navigate(['/catalogue']);
        }
      });
  }

  private create(dimensions: DimensionsValue): void {
    const raw = this.form.getRawValue();
    const payload: ElementCreatePayload = {
      code_element: (raw.code_element ?? '').trim(),
      titre: (raw.titre ?? '').trim(),
      categorie: (raw.categorie ?? '').trim(),
      code_support: this.text(raw.code_support),
      support_materiau: this.text(raw.support_materiau),
      fixation_standard: this.text(raw.fixation_standard),
      typographie_standard: this.text(raw.typographie_standard),
      decoration_standard: this.text(raw.decoration_standard),
      environnement: (raw.environnement ?? null) as ElementCreatePayload['environnement'],
      mode_pose: (raw.mode_pose ?? null) as ElementCreatePayload['mode_pose'],
      nombre_faces: raw.nombre_faces,
      hauteur_pose_pmr_mm: raw.hauteur_pose_pmr_mm,
      prix_unitaire_ref_ht: raw.prix_unitaire_ref_ht,
      dimensions_mm: dimensions,
      est_modulable: raw.est_modulable ?? false,
    };

    this.saving.set(true);
    this.service.create(payload).subscribe({
      next: (created) => {
        this.saving.set(false);
        this.dirty.set(false);
        this.snackBar.open(`Élément ${created.code_element} créé`, 'OK', {
          duration: 3000,
        });
        void this.router.navigate(['/catalogue', created.id]);
      },
      error: () => this.saving.set(false),
    });
  }

  private applyAnalysis(
    analysis: ElementImageAnalysis,
    source = 'l’image',
  ): string[] {
    const patch: Record<string, unknown> = {};
    const filled: string[] = [];
    const setText = (field: string, value: string | null | undefined) => {
      if (!value) {
        return;
      }
      const control = this.form.get(field);
      if (!control || control.value) {
        patch[field] = value;
        filled.push(field);
        return;
      }
      patch[field] = value;
      filled.push(field);
    };

    setText('code_element', analysis.code_element);
    setText('titre', analysis.titre);
    setText('categorie', analysis.categorie);
    setText('code_support', analysis.code_support);
    setText('support_materiau', analysis.support_materiau);
    setText('fixation_standard', analysis.fixation_standard);
    setText('typographie_standard', analysis.typographie_standard);
    setText('decoration_standard', analysis.decoration_standard);

    if (analysis.environnement) {
      patch['environnement'] = analysis.environnement;
      filled.push('environnement');
    }
    if (analysis.mode_pose) {
      patch['mode_pose'] = analysis.mode_pose;
      filled.push('mode_pose');
    }
    if (analysis.nombre_faces !== null) {
      patch['nombre_faces'] = analysis.nombre_faces;
      filled.push('nombre_faces');
    }
    if (analysis.hauteur_pose_pmr_mm !== null) {
      patch['hauteur_pose_pmr_mm'] = analysis.hauteur_pose_pmr_mm;
      filled.push('hauteur_pose_pmr_mm');
    }
    if (analysis.dimensions_mm) {
      patch['dimensions_mm'] = JSON.stringify(analysis.dimensions_mm, null, 2);
      filled.push('dimensions_mm');
    }
    if (analysis.est_modulable !== null) {
      patch['est_modulable'] = analysis.est_modulable;
      filled.push('est_modulable');
    }

    if (Object.keys(patch).length === 0) {
      this.snackBar.open(
        "L'analyse n'a extrait aucun champ exploitable",
        'OK',
        { duration: 4000 },
      );
      return filled;
    }

    this.form.patchValue(patch, { emitEvent: false });
    this.dirty.set(true);
    this.snackBar.open(
      `${filled.length} champ(s) pré-remplis depuis ${source}`,
      'OK',
      { duration: 4000 },
    );
    return filled;
  }

  private fillForm(element: ElementSignaletique | null): void {
    this.form.reset(
      {
        code_element: element?.code_element ?? '',
        code_support: element?.code_support ?? '',
        titre: element?.titre ?? '',
        categorie: element?.categorie ?? '',
        environnement: element?.environnement ?? null,
        mode_pose: element?.mode_pose ?? null,
        nombre_faces: element?.nombre_faces ?? 1,
        hauteur_pose_pmr_mm: element?.hauteur_pose_pmr_mm ?? null,
        support_materiau: element?.support_materiau ?? '',
        fixation_standard: element?.fixation_standard ?? '',
        typographie_standard: element?.typographie_standard ?? '',
        decoration_standard: element?.decoration_standard ?? '',
        dimensions_mm: element?.dimensions_mm
          ? JSON.stringify(element.dimensions_mm, null, 2)
          : '',
        prix_unitaire_ref_ht: element?.prix_unitaire_ref_ht ?? null,
        est_modulable: element?.est_modulable ?? false,
      },
      { emitEvent: false },
    );
    this.dimensionsError.set(null);
    this.dirty.set(false);
  }

  private parseDimensions(): DimensionsValue | 'invalid' {
    const raw = (this.form.controls.dimensions_mm.value ?? '').trim();
    if (!raw) {
      return null;
    }
    try {
      const parsed: unknown = JSON.parse(raw);
      if (parsed === null || typeof parsed !== 'object') {
        return 'invalid';
      }
      return parsed as Record<string, unknown> | unknown[];
    } catch {
      return 'invalid';
    }
  }

  private buildPatch(
    element: ElementSignaletique,
    dimensions: DimensionsValue,
  ): ElementUpdate {
    const raw = this.form.getRawValue();
    const patch: ElementUpdate = {};
    const same = (a: unknown, b: unknown): boolean =>
      JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

    if (raw.code_element !== element.code_element) {
      patch.code_element = raw.code_element ?? '';
    }
    if (!same(this.text(raw.code_support), element.code_support)) {
      patch.code_support = this.text(raw.code_support);
    }
    if (raw.titre !== element.titre) {
      patch.titre = raw.titre ?? '';
    }
    if (raw.categorie !== element.categorie) {
      patch.categorie = raw.categorie ?? '';
    }
    if (!same(raw.environnement, element.environnement)) {
      patch.environnement = (raw.environnement ??
        null) as ElementUpdate['environnement'];
    }
    if (!same(raw.mode_pose, element.mode_pose)) {
      patch.mode_pose = (raw.mode_pose ?? null) as ElementUpdate['mode_pose'];
    }
    if (!same(raw.nombre_faces, element.nombre_faces)) {
      patch.nombre_faces = raw.nombre_faces;
    }
    if (!same(raw.hauteur_pose_pmr_mm, element.hauteur_pose_pmr_mm)) {
      patch.hauteur_pose_pmr_mm = raw.hauteur_pose_pmr_mm;
    }
    if (!same(this.text(raw.support_materiau), element.support_materiau)) {
      patch.support_materiau = this.text(raw.support_materiau);
    }
    if (!same(this.text(raw.fixation_standard), element.fixation_standard)) {
      patch.fixation_standard = this.text(raw.fixation_standard);
    }
    if (!same(this.text(raw.typographie_standard), element.typographie_standard)) {
      patch.typographie_standard = this.text(raw.typographie_standard);
    }
    if (!same(this.text(raw.decoration_standard), element.decoration_standard)) {
      patch.decoration_standard = this.text(raw.decoration_standard);
    }
    if (!same(dimensions, element.dimensions_mm)) {
      patch.dimensions_mm = dimensions;
    }
    if (!same(raw.prix_unitaire_ref_ht, element.prix_unitaire_ref_ht)) {
      patch.prix_unitaire_ref_ht = raw.prix_unitaire_ref_ht;
    }
    if ((raw.est_modulable ?? false) !== (element.est_modulable ?? false)) {
      patch.est_modulable = raw.est_modulable;
    }
    return patch;
  }

  private text(value: string | null): string | null {
    const trimmed = (value ?? '').trim();
    return trimmed === '' ? null : trimmed;
  }

  private releasePreview(): void {
    const preview = this.imagePreview();
    if (preview) {
      URL.revokeObjectURL(preview);
    }
    this.imagePreview.set(null);
  }

  private focusFirstInvalid(): void {
    const target = document.querySelector<HTMLElement>(
      '.element-editor input.ng-invalid, .element-editor textarea.ng-invalid, .element-editor mat-select.ng-invalid',
    );
    target?.focus();
  }
}

