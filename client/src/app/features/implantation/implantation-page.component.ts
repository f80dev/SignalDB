import {
  AfterViewInit,
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
  viewChild,
  ElementRef,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatDialog } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatSliderModule } from '@angular/material/slider';
import { MatSnackBar } from '@angular/material/snack-bar';
import { MatTooltipModule } from '@angular/material/tooltip';
import { ActivatedRoute } from '@angular/router';
import {
  ElementSignaletique,
  Implantation,
  ImplantationAiPrompt,
  ImplantationAiReport,
  Plan,
  Statut,
  STATUTS,
} from '../../core/models';
import { AiSettingsService } from '../../core/services/ai-settings.service';
import { ClipboardService } from '../../core/services/clipboard.service';
import { ElementsService } from '../../core/services/elements.service';
import { ExportService } from '../../core/services/export.service';
import { ImplantationsService } from '../../core/services/implantations.service';
import { PlansService } from '../../core/services/plans.service';
import { ProjectContextService } from '../../core/services/project-context.service';
import { ProjetsService } from '../../core/services/projets.service';
import { SettingsService } from '../../core/services/settings.service';
import { ConfirmDialogComponent } from '../../shared/confirm-dialog.component';
import { EmptyStateComponent } from '../../shared/empty-state.component';
import { LoadingComponent } from '../../shared/loading.component';

interface Draft {
  code_implantation: string;
  quantite: number;
  zone: string;
  localisation: string;
  angle_deg: number;
  hauteur_pose_reelle_mm: number | null;
  statut: string;
  texte: string;
}

@Component({
  selector: 'app-implantation-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    FormsModule,
    MatButtonModule,
    MatCheckboxModule,
    MatIconModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatSliderModule,
    MatTooltipModule,
    LoadingComponent,
    EmptyStateComponent,
  ],
  templateUrl: './implantation-page.html',
})
export class ImplantationPageComponent implements AfterViewInit {
  private readonly route = inject(ActivatedRoute);
  private readonly plansService = inject(PlansService);
  private readonly projetsService = inject(ProjetsService);
  private readonly elementsService = inject(ElementsService);
  private readonly implantationsService = inject(ImplantationsService);
  private readonly exportService = inject(ExportService);
  private readonly context = inject(ProjectContextService);
  private readonly dialog = inject(MatDialog);
  private readonly snackBar = inject(MatSnackBar);
  private readonly settings = inject(SettingsService);
  private readonly aiSettings = inject(AiSettingsService);
  private readonly clipboard = inject(ClipboardService);

  private readonly viewport = viewChild.required<ElementRef<HTMLDivElement>>('viewport');

  readonly statuts = STATUTS;
  readonly plan = signal<Plan | null>(null);
  readonly elements = signal<ElementSignaletique[]>([]);
  readonly implantations = signal<Implantation[]>([]);
  readonly elementSearch = signal('');
  readonly elementCategorie = signal('');
  readonly categories = signal<string[]>([]);
  readonly armedElementId = signal<number | null>(null);
  readonly selectedElementId = signal<number | null>(null);
  readonly selectedId = signal<number | null>(null);
  readonly draft = signal<Draft | null>(null);
  readonly saving = signal(false);
  readonly exporting = signal(false);
  readonly aiGenerating = signal(false);
  readonly aiReport = signal<ImplantationAiReport | null>(null);
  /** Éléments du catalogue autorisés à être positionnés par l'IA. */
  readonly aiAllowedElementIds = signal<Set<number>>(new Set<number>());
  /** Fournisseur IA actif (deepseek, claude ou manual). */
  readonly aiProvider = signal<'deepseek' | 'claude' | 'manual'>('deepseek');
  /** Prompt prêt à être copié (mode manuel). */
  readonly aiPrompt = signal<ImplantationAiPrompt | null>(null);
  /** Réponse YAML collée par l'utilisateur (mode manuel). */
  readonly aiManualYaml = signal('');
  readonly aiApplying = signal(false);
  /** Vrai une fois le plan chargé (clé de stockage de la sélection IA). */
  private planLoaded = false;
  /** Vrai une fois le catalogue chargé. */
  private elementsLoaded = false;

  readonly scale = signal(1);
  readonly tx = signal(0);
  readonly ty = signal(0);

  /** Largeur du catalogue (colonne de gauche) en pixels. */
  readonly leftWidth = signal(280);
  /** Largeur du panneau d'implantation (colonne de droite) en pixels. */
  readonly rightWidth = signal(320);
  readonly leftCollapsed = signal(false);
  readonly rightCollapsed = signal(false);

  private panning = false;
  private panStart = { x: 0, y: 0, tx: 0, ty: 0 };
  private draggedMarkerId: number | null = null;
  /** Vrai dès que l'utilisateur a zoomé manuellement (évite les réajustements automatiques). */
  private userAdjusted = false;
  private resizeState: { side: 'left' | 'right'; startX: number; startWidth: number } | null =
    null;
  private resizeObserver?: ResizeObserver;

  readonly planWidth = computed(() => Number(this.plan()?.emprise_cad_svg?.width) || 1600);
  readonly planHeight = computed(() => Number(this.plan()?.emprise_cad_svg?.height) || 1200);
  /**
   * Taille affichée du calque (en pixels écran).
   *
   * La couche est dimensionnée à la taille *affichée* du plan et non à sa taille
   * réelle (par exemple 18898 × 10512 px pour un plan A0 à 300 dpi) : une couche
   * de cette taille dépasse les limites de rasterisation du navigateur, ce qui
   * provoke l'apparition/disparition d'éléments de la page (clignotement) à chaque
   * repaint, par exemple au survol de la souris. Le contenu (image + marqueurs
   * SVG) est mis à l'échelle via le viewBox du SVG.
   */
  readonly layerWidth = computed(() => this.planWidth() * this.scale());
  readonly layerHeight = computed(() => this.planHeight() * this.scale());
  readonly transform = computed(() => `translate(${this.tx()}px, ${this.ty()}px)`);
  readonly zoomPercent = computed(() => Math.round(this.scale() * 100));
  readonly selected = computed(() =>
    this.implantations().find((item) => item.id === this.selectedId()) ?? null,
  );
  readonly selectedElement = computed(
    () =>
      this.elements().find((item) => item.id === this.selectedElementId()) ?? null,
  );
  readonly aiAllowedCount = computed(() => this.aiAllowedElementIds().size);
  readonly filteredElements = computed(() => {
    const query = this.elementSearch().trim().toLowerCase();
    const categorie = this.elementCategorie();
    const items = this.elements().filter(
      (element) => !categorie || element.categorie === categorie,
    );
    if (!query) {
      return items;
    }
    return items.filter(
      (element) =>
        element.code_element.toLowerCase().includes(query) ||
        element.titre.toLowerCase().includes(query) ||
        (element.code_support ?? '').toLowerCase().includes(query) ||
        element.categorie.toLowerCase().includes(query),
    );
  });

  constructor() {
    const planId = Number(this.route.snapshot.paramMap.get('planId'));
    this.plansService.get(planId).subscribe((plan) => {
      this.plan.set(plan);
      this.planLoaded = true;
      this.initAiAllowed();
      this.projetsService.get(plan.projet_id).subscribe((projet) => {
        this.context.select(projet);
      });
      this.loadImplantations();
      setTimeout(() => {
        this.fitToScreen();
        this.observeViewport();
      }, 120);
    });
    this.elementsService
      .list({ page_size: 200 })
      .subscribe((page) => {
        this.elements.set(page.items);
        this.elementsLoaded = true;
        this.initAiAllowed();
      });
    this.loadCategories();
    this.aiSettings.load().subscribe({
      next: (settings) => this.aiProvider.set(settings.ai_provider),
      error: () => undefined,
    });
  }

  /* ---------------------------------------------------------------------
   * Sélection des éléments que l'IA a le droit de placer sur le plan
   * ------------------------------------------------------------------- */

  private get aiStorageKey(): string {
    return `implantation.ai-allowed.${this.plan()?.id ?? 0}`;
  }

  private initAiAllowed(): void {
    if (!this.planLoaded || !this.elementsLoaded) {
      return;
    }
    const ids = this.elements().map((item) => item.id);
    const stored = this.readStoredAiAllowed();
    if (!stored) {
      this.aiAllowedElementIds.set(new Set(ids));
      return;
    }
    const allowed = stored.filter((id) => ids.includes(id));
    this.aiAllowedElementIds.set(new Set(allowed));
  }

  private readStoredAiAllowed(): number[] | null {
    try {
      const raw = localStorage.getItem(this.aiStorageKey);
      if (!raw) {
        return null;
      }
      const parsed: unknown = JSON.parse(raw);
      return Array.isArray(parsed) ? (parsed as number[]) : null;
    } catch {
      return null;
    }
  }

  private storeAiAllowed(): void {
    try {
      localStorage.setItem(
        this.aiStorageKey,
        JSON.stringify(Array.from(this.aiAllowedElementIds())),
      );
    } catch {
      // Stockage indisponible : la sélection reste valable pour la session.
    }
  }

  isAiAllowed(element: ElementSignaletique): boolean {
    return this.aiAllowedElementIds().has(element.id);
  }

  toggleAiAllowed(elementId: number, allowed: boolean): void {
    const next = new Set(this.aiAllowedElementIds());
    if (allowed) {
      next.add(elementId);
    } else {
      next.delete(elementId);
    }
    this.aiAllowedElementIds.set(next);
    this.storeAiAllowed();
  }

  /** Coche ou décoche tous les éléments actuellement visibles dans la liste. */
  setAiAllowedForVisible(allowed: boolean): void {
    const next = new Set(this.aiAllowedElementIds());
    for (const element of this.filteredElements()) {
      if (allowed) {
        next.add(element.id);
      } else {
        next.delete(element.id);
      }
    }
    this.aiAllowedElementIds.set(next);
    this.storeAiAllowed();
  }

  private loadCategories(): void {
    this.elementsService.categories().subscribe({
      next: (categories) => this.categories.set(categories),
      error: () => {
        const values = Array.from(
          new Set(this.elements().map((item) => item.categorie).filter(Boolean)),
        ).sort((a, b) => a.localeCompare(b));
        this.categories.set(values);
      },
    });
  }

  ngAfterViewInit(): void {
    this.observeViewport();
  }

  /** Surveille la taille du viewport pour réajuster le plan quand la largeur varie. */
  private observeViewport(): void {
    if (this.resizeObserver || typeof ResizeObserver === 'undefined') {
      return;
    }
    let element: HTMLElement | undefined;
    try {
      element = this.viewport()?.nativeElement;
    } catch {
      // Le plan n'est pas encore chargé : la vue n'existe pas.
      return;
    }
    if (!element) {
      return;
    }
    this.resizeObserver = new ResizeObserver(() => {
      if (!this.userAdjusted) {
        this.fitToScreen();
      }
    });
    this.resizeObserver.observe(element);
  }

  /* ---------------------------------------------------------------------
   * Redimensionnement / repli des colonnes latérales
   * ------------------------------------------------------------------- */

  startResize(side: 'left' | 'right', event: PointerEvent): void {
    event.preventDefault();
    this.resizeState = {
      side,
      startX: event.clientX,
      startWidth:
        side === 'left' ? this.leftWidth() : this.rightWidth(),
    };
    (event.currentTarget as HTMLElement).setPointerCapture?.(event.pointerId);
  }

  onResizeMove(event: PointerEvent): void {
    const state = this.resizeState;
    if (!state) {
      return;
    }
    const delta = event.clientX - state.startX;
    if (state.side === 'left') {
      this.leftWidth.set(this.clamp(state.startWidth + delta, 200, 560));
    } else {
      this.rightWidth.set(this.clamp(state.startWidth - delta, 240, 640));
    }
  }

  endResize(event: PointerEvent): void {
    if (!this.resizeState) {
      return;
    }
    this.resizeState = null;
    (event.currentTarget as HTMLElement).releasePointerCapture?.(event.pointerId);
  }

  toggleLeft(): void {
    this.leftCollapsed.update((value) => !value);
    this.refitIfNeeded();
  }

  toggleRight(): void {
    this.rightCollapsed.update((value) => !value);
    this.refitIfNeeded();
  }

  private refitIfNeeded(): void {
    if (this.userAdjusted) {
      return;
    }
    requestAnimationFrame(() => this.fitToScreen());
  }

  private clamp(value: number, min: number, max: number): number {
    return Math.min(max, Math.max(min, value));
  }

  readValue(event: Event): string {
    return (event.target as HTMLInputElement).value;
  }

  isKnownStatut(statut: string): boolean {
    return (STATUTS as string[]).includes(statut);
  }

  loadImplantations(selectId?: number): void {
    const plan = this.plan();
    if (!plan) {
      return;
    }
    this.implantationsService.list(plan.projet_id, plan.id).subscribe((page) => {
      this.implantations.set(page.items);
      const targetId = selectId ?? this.selectedId();
      const found = page.items.find((item) => item.id === targetId);
      if (found) {
        this.select(found);
      } else {
        this.selectedId.set(null);
        this.draft.set(null);
      }
    });
  }

  select(implantation: Implantation): void {
    this.selectedId.set(implantation.id);
    const contenu = implantation.contenu_specifique ?? {};
    this.draft.set({
      code_implantation: implantation.code_implantation,
      quantite: implantation.quantite ?? 1,
      zone: implantation.zone ?? '',
      localisation: implantation.localisation ?? '',
      angle_deg: Math.round(Number(implantation.angle_deg ?? 0)),
      hauteur_pose_reelle_mm: implantation.hauteur_pose_reelle_mm ?? null,
      statut: implantation.statut ?? 'BAT_VALIDE',
      texte: typeof contenu['texte'] === 'string' ? (contenu['texte'] as string) : '',
    });
  }

  patchDraft<K extends keyof Draft>(key: K, value: Draft[K]): void {
    const current = this.draft();
    if (current) {
      this.draft.set({ ...current, [key]: value });
    }
  }

  /** Sélectionne un élément du catalogue (et l'arme pour un placement sur le plan). */
  selectElement(element: ElementSignaletique): void {
    const same = this.selectedElementId() === element.id;
    this.selectedElementId.set(same ? null : element.id);
    this.armedElementId.set(same ? null : element.id);
  }

  clearElementSelection(): void {
    this.selectedElementId.set(null);
    this.armedElementId.set(null);
  }

  /** Place l'élément sélectionné au centre du plan visible. */
  placeSelectedElement(): void {
    const element = this.selectedElement();
    if (!element) {
      return;
    }
    const rect = this.viewport().nativeElement.getBoundingClientRect();
    this.place(element.id, rect.left + rect.width / 2, rect.top + rect.height / 2);
  }

  onElementDragStart(event: DragEvent, element: ElementSignaletique): void {
    event.dataTransfer?.setData('text/plain', String(element.id));
    if (event.dataTransfer) {
      event.dataTransfer.effectAllowed = 'copy';
    }
  }

  onDragOver(event: DragEvent): void {
    event.preventDefault();
    if (event.dataTransfer) {
      event.dataTransfer.dropEffect = 'copy';
    }
  }

  onDrop(event: DragEvent): void {
    event.preventDefault();
    const raw = event.dataTransfer?.getData('text/plain');
    const elementId = raw ? Number(raw) : this.armedElementId();
    if (!elementId) {
      return;
    }
    this.place(elementId, event.clientX, event.clientY);
    this.armedElementId.set(null);
  }

  private place(elementId: number, clientX: number, clientY: number): void {
    const plan = this.plan();
    if (!plan) {
      return;
    }
    const { x, y } = this.toPlanCoords(clientX, clientY);
    this.implantationsService
      .create(plan.projet_id, {
        element_id: elementId,
        plan_id: plan.id,
        coord_x: Math.round(x),
        coord_y: Math.round(y),
        angle_deg: 0,
        quantite: 1,
      })
      .subscribe((created) => {
        this.snackBar.open('Implantation créée', 'OK', { duration: 2500 });
        this.loadImplantations(created.id);
      });
  }

  private toPlanCoords(clientX: number, clientY: number): { x: number; y: number } {
    const rect = this.viewport().nativeElement.getBoundingClientRect();
    return {
      x: (clientX - rect.left - this.tx()) / this.scale(),
      y: (clientY - rect.top - this.ty()) / this.scale(),
    };
  }

  fitToScreen(): void {
    this.userAdjusted = false;
    const element = this.viewport().nativeElement;
    const width = this.planWidth();
    const height = this.planHeight();
    if (!width || !height || !element.clientWidth || !element.clientHeight) {
      return;
    }
    const scale = Math.min(
      element.clientWidth / width,
      element.clientHeight / height,
    ) * 0.95;
    this.scale.set(Math.max(0.05, scale));
    this.tx.set((element.clientWidth - width * scale) / 2);
    this.ty.set((element.clientHeight - height * scale) / 2);
  }

  zoomBy(factor: number): void {
    this.userAdjusted = true;
    const element = this.viewport().nativeElement;
    const cx = element.clientWidth / 2;
    const cy = element.clientHeight / 2;
    this.applyZoom(factor, cx, cy);
  }

  onWheel(event: WheelEvent): void {
    event.preventDefault();
    this.userAdjusted = true;
    const rect = this.viewport().nativeElement.getBoundingClientRect();
    const factor = event.deltaY < 0 ? 1.15 : 1 / 1.15;
    this.applyZoom(factor, event.clientX - rect.left, event.clientY - rect.top);
  }

  private applyZoom(factor: number, mx: number, my: number): void {
    const next = Math.min(8, Math.max(0.1, this.scale() * factor));
    const ratio = next / this.scale();
    this.tx.set(mx - (mx - this.tx()) * ratio);
    this.ty.set(my - (my - this.ty()) * ratio);
    this.scale.set(next);
  }

  onPointerDown(event: PointerEvent): void {
    if (this.armedElementId() !== null && event.button === 0) {
      event.preventDefault();
      this.place(this.armedElementId() as number, event.clientX, event.clientY);
      this.armedElementId.set(null);
      return;
    }
    this.panning = true;
    this.panStart = {
      x: event.clientX,
      y: event.clientY,
      tx: this.tx(),
      ty: this.ty(),
    };
    (event.currentTarget as HTMLElement).setPointerCapture?.(event.pointerId);
  }

  onPointerMove(event: PointerEvent): void {
    if (this.draggedMarkerId !== null) {
      return;
    }
    if (!this.panning) {
      return;
    }
    this.tx.set(this.panStart.tx + (event.clientX - this.panStart.x));
    this.ty.set(this.panStart.ty + (event.clientY - this.panStart.y));
  }

  onPointerUp(event: PointerEvent): void {
    this.panning = false;
    (event.currentTarget as HTMLElement).releasePointerCapture?.(event.pointerId);
  }

  startMarkerDrag(event: PointerEvent, implantation: Implantation): void {
    event.stopPropagation();
    event.preventDefault();
    this.draggedMarkerId = implantation.id;
    this.select(implantation);
    (event.currentTarget as Element).setPointerCapture?.(event.pointerId);
  }

  moveMarker(event: PointerEvent, implantation: Implantation): void {
    if (this.draggedMarkerId !== implantation.id) {
      return;
    }
    event.stopPropagation();
    const { x, y } = this.toPlanCoords(event.clientX, event.clientY);
    this.implantations.update((items) =>
      items.map((item) =>
        item.id === implantation.id
          ? { ...item, coord_x: Math.round(x), coord_y: Math.round(y) }
          : item,
      ),
    );
  }

  endMarkerDrag(event: PointerEvent, implantation: Implantation): void {
    if (this.draggedMarkerId !== implantation.id) {
      return;
    }
    event.stopPropagation();
    this.draggedMarkerId = null;
    const current = this.implantations().find((item) => item.id === implantation.id);
    if (!current) {
      return;
    }
    (event.currentTarget as Element).releasePointerCapture?.(event.pointerId);
    this.implantationsService
      .update(implantation.id, {
        coord_x: current.coord_x ?? null,
        coord_y: current.coord_y ?? null,
      })
      .subscribe();
  }

  onMarkerWheel(event: WheelEvent, implantation: Implantation): void {
    event.preventDefault();
    event.stopPropagation();
    const step = event.shiftKey ? 1 : 5;
    const delta = event.deltaY < 0 ? step : -step;
    const current = Number(implantation.angle_deg ?? 0);
    const next = Math.round((current + delta + 360) % 360);
    this.implantations.update((items) =>
      items.map((item) =>
        item.id === implantation.id ? { ...item, angle_deg: next } : item,
      ),
    );
    const draft = this.draft();
    if (draft && this.selectedId() === implantation.id) {
      this.draft.set({ ...draft, angle_deg: next });
    }
    this.implantationsService
      .update(implantation.id, { angle_deg: next })
      .subscribe();
  }

  save(): void {
    const implantation = this.selected();
    const draft = this.draft();
    if (!implantation || !draft) {
      return;
    }
    this.saving.set(true);
    const contenu = {
      ...(implantation.contenu_specifique ?? {}),
      texte: draft.texte,
    };
    this.implantationsService
      .update(implantation.id, {
        code_implantation: draft.code_implantation,
        quantite: draft.quantite,
        zone: draft.zone || null,
        localisation: draft.localisation || null,
        angle_deg: draft.angle_deg,
        hauteur_pose_reelle_mm: draft.hauteur_pose_reelle_mm,
        statut: draft.statut as Statut,
        contenu_specifique: contenu,
      })
      .subscribe({
        next: () => {
          this.snackBar.open('Implantation mise à jour', 'OK', { duration: 2500 });
          this.loadImplantations(implantation.id);
        },
        complete: () => this.saving.set(false),
        error: () => this.saving.set(false),
      });
  }

  duplicate(): void {
    const implantation = this.selected();
    const draft = this.draft();
    if (!implantation || !draft) {
      return;
    }
    this.saving.set(true);
    this.implantationsService
      .duplicate(implantation.id, {
        texte: draft.texte ? `${draft.texte} (copie)` : '',
        offset_x: 20,
        offset_y: 20,
      })
      .subscribe({
        next: (created) => {
          this.snackBar.open('Implantation dupliquée', 'OK', { duration: 2500 });
          this.loadImplantations(created.id);
        },
        complete: () => this.saving.set(false),
        error: () => this.saving.set(false),
      });
  }

  exportSvg(): void {
    const plan = this.plan();
    if (!plan) {
      return;
    }
    this.exporting.set(true);
    this.exportService.downloadPlanSvg(plan.id, plan.code_plan).subscribe({
      next: () =>
        this.snackBar.open('Export SVG généré', 'OK', { duration: 3000 }),
      complete: () => this.exporting.set(false),
      error: () => this.exporting.set(false),
    });
  }

  /** Vrai si le mode manuel (copier/coller) est actif. */
  isManualAi(): boolean {
    return this.aiProvider() === 'manual';
  }

  /** Libellé du fournisseur IA actif (pour les infobulles). */
  aiProviderLabel(): string {
    switch (this.aiProvider()) {
      case 'claude':
        return 'Claude';
      case 'manual':
        return 'copier / coller manuellement';
      default:
        return 'DeepSeek';
    }
  }

  /** Infobulle du bouton de positionnement IA. */
  aiButtonTooltip(): string {
    if (this.isManualAi()) {
      return "Copier le prompt dans le presse-papier pour l'utiliser dans DeepSeek ou Claude";
    }
    if (this.aiAllowedCount() === 0) {
      return 'Cochez au moins un élément du catalogue pour lancer le positionnement IA';
    }
    return `Positionner sur le plan les éléments cochés du catalogue via ${this.aiProviderLabel()}`;
  }

  generateAi(): void {
    const plan = this.plan();
    if (!plan || this.aiGenerating()) {
      return;
    }
    if (this.isManualAi()) {
      this.copyAiPrompt();
      return;
    }
    const allowedIds = Array.from(this.aiAllowedElementIds());
    if (allowedIds.length === 0) {
      this.snackBar.open(
        'Aucun élément coché : cochez au moins un élément du catalogue pour autoriser le placement IA.',
        'OK',
        { duration: 5000 },
      );
      return;
    }
    this.aiGenerating.set(true);
    this.implantationsService
      .generateAi(plan.projet_id, {
        plan_id: plan.id,
        statut: 'BROUILLON',
        element_ids: allowedIds,
      })
      .subscribe({
        next: (report) => {
          this.aiReport.set(report);
          const skipped = report.skipped.length;
          this.snackBar.open(
            skipped
              ? `Positionnement IA : ${report.created} élément(s) positionné(s), ${skipped} ignoré(s)`
              : `Positionnement IA : ${report.created} élément(s) positionné(s)`,
            'OK',
            { duration: 5000 },
          );
          this.loadImplantations(report.items[0]?.id);
        },
        error: () => {
          this.snackBar.open(
            `Positionnement IA indisponible (clé ${this.aiProviderLabel()} absente ou appel en échec)`,
            'OK',
            { duration: 6000 },
          );
        },
        complete: () => this.aiGenerating.set(false),
      });
  }

  /** Éléments autorisés (liste vide = tous les éléments du catalogue). */
  private aiElementIds(): number[] | undefined {
    const ids = Array.from(this.aiAllowedElementIds());
    return ids.length ? ids : undefined;
  }

  /** Récupère le prompt côté serveur et le copie dans le presse-papier. */
  copyAiPrompt(): void {
    const plan = this.plan();
    if (!plan || this.aiGenerating()) {
      return;
    }
    this.aiGenerating.set(true);
    this.implantationsService
      .aiPrompt(plan.projet_id, {
        plan_id: plan.id,
        statut: 'BROUILLON',
        element_ids: this.aiElementIds(),
      })
      .subscribe({
        next: (prompt) => {
          this.aiPrompt.set(prompt);
          this.aiGenerating.set(false);
          void this.clipboard.copy(prompt.prompt).then((copied) => {
            this.snackBar.open(
              copied
                ? 'Prompt copié dans le presse-papier'
                : 'Prompt généré : copie-le manuellement',
              'OK',
              { duration: 5000 },
            );
          });
        },
        error: () => {
          this.aiGenerating.set(false);
          this.snackBar.open('Génération du prompt impossible', 'OK', { duration: 5000 });
        },
      });
  }

  /** Copie le prompt déjà généré (mode manuel). */
  copyPromptText(): void {
    const prompt = this.aiPrompt();
    if (!prompt) {
      return;
    }
    void this.clipboard.copy(prompt.prompt).then((copied) => {
      this.snackBar.open(
        copied ? 'Prompt copié dans le presse-papier' : 'Copie impossible',
        'OK',
        { duration: 2500 },
      );
    });
  }

  /** Applique la réponse YAML collée manuellement. */
  applyManualAi(): void {
    const plan = this.plan();
    const yaml = this.aiManualYaml().trim();
    if (!plan || !yaml || this.aiApplying()) {
      return;
    }
    this.aiApplying.set(true);
    this.implantationsService
      .applyAi(plan.projet_id, {
        plan_id: plan.id,
        statut: 'BROUILLON',
        element_ids: this.aiElementIds(),
        yaml,
      })
      .subscribe({
        next: (report) => {
          this.aiApplying.set(false);
          this.aiReport.set(report);
          this.aiManualYaml.set('');
          const skipped = report.skipped.length;
          this.snackBar.open(
            skipped
              ? `Réponse IA appliquée : ${report.created} élément(s) positionné(s), ${skipped} ignoré(s)`
              : `Réponse IA appliquée : ${report.created} élément(s) positionné(s)`,
            'OK',
            { duration: 5000 },
          );
          this.loadImplantations(report.items[0]?.id);
        },
        error: () => {
          this.aiApplying.set(false);
          this.snackBar.open('Réponse IA illisible ou incomplète', 'OK', { duration: 5000 });
        },
      });
  }

  /** Copie la réponse YAML brute de l'IA dans le presse-papier. */
  copyAiYaml(): void {
    const report = this.aiReport();
    if (!report?.yaml) {
      return;
    }
    void this.clipboard.copy(report.yaml).then((copied) => {
      this.snackBar.open(
        copied ? 'Réponse YAML copiée' : 'Copie impossible',
        'OK',
        { duration: 2500 },
      );
    });
  }

  centerOn(implantation: Implantation): void {
    const element = this.viewport().nativeElement;
    const x = implantation.coord_x ?? 0;
    const y = implantation.coord_y ?? 0;
    if (!element.clientWidth || !element.clientHeight) {
      return;
    }
    const scale = Math.max(this.scale(), 0.5);
    this.scale.set(scale);
    this.tx.set(element.clientWidth / 2 - x * scale);
    this.ty.set(element.clientHeight / 2 - y * scale);
    this.select(implantation);
  }

  removeItem(implantation: Implantation): void {
    if (!this.settings.confirmDelete()) {
      this.deleteImplantation(implantation);
      return;
    }
    this.dialog
      .open(ConfirmDialogComponent, {
        data: {
          message: `Supprimer l'implantation ${implantation.code_implantation} ?`,
          confirmLabel: 'Supprimer',
        },
      })
      .afterClosed()
      .subscribe((confirmed) => {
        if (!confirmed) {
          return;
        }
        this.deleteImplantation(implantation);
      });
  }

  remove(): void {
    const implantation = this.selected();
    if (!implantation) {
      return;
    }
    if (!this.settings.confirmDelete()) {
      this.deleteImplantation(implantation);
      return;
    }
    this.dialog
      .open(ConfirmDialogComponent, {
        data: {
          message: `Supprimer l'implantation ${implantation.code_implantation} ?`,
          confirmLabel: 'Supprimer',
        },
      })
      .afterClosed()
      .subscribe((confirmed) => {
        if (!confirmed) {
          return;
        }
        this.deleteImplantation(implantation);
      });
  }

  private deleteImplantation(implantation: Implantation): void {
    this.implantationsService.delete(implantation.id).subscribe(() => {
      this.snackBar.open('Implantation supprimée', 'OK', { duration: 2500 });
      if (this.selectedId() === implantation.id) {
        this.selectedId.set(null);
        this.draft.set(null);
      }
      this.loadImplantations();
    });
  }
}
