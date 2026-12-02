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
  ImplantationAiReport,
  Plan,
  Statut,
  STATUTS,
} from '../../core/models';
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

  private readonly viewport = viewChild.required<ElementRef<HTMLDivElement>>('viewport');

  readonly statuts = STATUTS;
  readonly plan = signal<Plan | null>(null);
  readonly elements = signal<ElementSignaletique[]>([]);
  readonly implantations = signal<Implantation[]>([]);
  readonly elementSearch = signal('');
  readonly armedElementId = signal<number | null>(null);
  readonly selectedId = signal<number | null>(null);
  readonly draft = signal<Draft | null>(null);
  readonly saving = signal(false);
  readonly exporting = signal(false);
  readonly aiGenerating = signal(false);
  readonly aiReport = signal<ImplantationAiReport | null>(null);

  readonly scale = signal(1);
  readonly tx = signal(0);
  readonly ty = signal(0);

  private panning = false;
  private panStart = { x: 0, y: 0, tx: 0, ty: 0 };
  private draggedMarkerId: number | null = null;

  readonly planWidth = computed(() => Number(this.plan()?.emprise_cad_svg?.width) || 1600);
  readonly planHeight = computed(() => Number(this.plan()?.emprise_cad_svg?.height) || 1200);
  readonly transform = computed(
    () => `translate(${this.tx()}px, ${this.ty()}px) scale(${this.scale()})`,
  );
  readonly zoomPercent = computed(() => Math.round(this.scale() * 100));
  readonly selected = computed(() =>
    this.implantations().find((item) => item.id === this.selectedId()) ?? null,
  );
  readonly filteredElements = computed(() => {
    const query = this.elementSearch().trim().toLowerCase();
    const items = this.elements();
    if (!query) {
      return items;
    }
    return items.filter(
      (element) =>
        element.code_element.toLowerCase().includes(query) ||
        element.titre.toLowerCase().includes(query) ||
        (element.code_support ?? '').toLowerCase().includes(query),
    );
  });

  constructor() {
    const planId = Number(this.route.snapshot.paramMap.get('planId'));
    this.plansService.get(planId).subscribe((plan) => {
      this.plan.set(plan);
      this.projetsService.get(plan.projet_id).subscribe((projet) => {
        this.context.select(projet);
      });
      this.loadImplantations();
      setTimeout(() => this.fitToScreen(), 120);
    });
    this.elementsService
      .list({ page_size: 200 })
      .subscribe((page) => this.elements.set(page.items));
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

  armElement(element: ElementSignaletique): void {
    this.armedElementId.set(
      this.armedElementId() === element.id ? null : element.id,
    );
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
    const element = this.viewport().nativeElement;
    const cx = element.clientWidth / 2;
    const cy = element.clientHeight / 2;
    this.applyZoom(factor, cx, cy);
  }

  onWheel(event: WheelEvent): void {
    event.preventDefault();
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

  generateAi(): void {
    const plan = this.plan();
    if (!plan || this.aiGenerating()) {
      return;
    }
    this.aiGenerating.set(true);
    this.implantationsService
      .generateAi(plan.projet_id, { plan_id: plan.id, statut: 'BROUILLON' })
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
            'Positionnement IA indisponible (clé DeepSeek absente ou appel en échec)',
            'OK',
            { duration: 6000 },
          );
        },
        complete: () => this.aiGenerating.set(false),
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
