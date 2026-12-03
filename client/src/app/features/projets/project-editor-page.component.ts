import {
  ChangeDetectionStrategy,
  Component,
  inject,
  OnInit,
  signal,
} from '@angular/core';
import { FormArray, FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatSnackBar } from '@angular/material/snack-bar';
import { MatTabsModule } from '@angular/material/tabs';
import { MatTooltipModule } from '@angular/material/tooltip';
import { ActivatedRoute, Router } from '@angular/router';
import {
  Projet,
  ProjetPayload,
  TYPE_BATIMENTS,
  TypeBatiment,
} from '../../core/models';
import { ProjectContextService } from '../../core/services/project-context.service';
import { ProjetsService } from '../../core/services/projets.service';
import { ConfirmDialogComponent } from '../../shared/confirm-dialog.component';
import { LoadingComponent } from '../../shared/loading.component';
import { CharteCouleursComponent } from './charte-couleurs.component';
import { ChartePictogrammesComponent } from './charte-pictogrammes.component';
import { ChartePolicesComponent } from './charte-polices.component';
import {
  CouleurForm,
  PictogrammeForm,
  PoliceForm,
  buildCouleurForm,
  buildPictogrammeForm,
  buildPoliceForm,
  formValueToNuancier,
  nuancierToFormValue,
} from './charte-form';

@Component({
  selector: 'app-project-editor-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ReactiveFormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatIconModule,
    MatInputModule,
    MatSelectModule,
    MatTabsModule,
    MatTooltipModule,
    LoadingComponent,
    ChartePolicesComponent,
    CharteCouleursComponent,
    ChartePictogrammesComponent,
  ],
  templateUrl: './project-editor-page.html',
})
export class ProjectEditorPageComponent implements OnInit {
  private readonly fb = inject(FormBuilder);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly service = inject(ProjetsService);
  private readonly context = inject(ProjectContextService);
  private readonly dialog = inject(MatDialog);
  private readonly snackBar = inject(MatSnackBar);

  readonly typeBatiments = TYPE_BATIMENTS;

  readonly form = this.fb.group({
    reference_affaire: this.fb.nonNullable.control('', Validators.required),
    nom: this.fb.nonNullable.control('', Validators.required),
    objet: this.fb.nonNullable.control(''),
    adresse: this.fb.nonNullable.control(''),
    client_groupe: this.fb.nonNullable.control(''),
    client_entite: this.fb.nonNullable.control(''),
    maitrise_oeuvre: this.fb.nonNullable.control(''),
    type_batiment: this.fb.control<TypeBatiment | null>(null),
    polices: this.fb.array<PoliceForm>([]),
    couleurs: this.fb.array<CouleurForm>([]),
    pictogrammes: this.fb.array<PictogrammeForm>([]),
  });

  readonly projet = signal<Projet | null>(null);
  readonly loading = signal(true);
  readonly saving = signal(false);
  readonly dirty = signal(false);
  /** Vrai en mode édition (le projet existe déjà en base). */
  readonly edition = signal(false);

  ngOnInit(): void {
    this.form.valueChanges.subscribe(() => this.dirty.set(true));
    this.route.paramMap.subscribe((params) => {
      const raw = params.get('id');
      const id = raw ? Number(raw) : null;
      if (id && Number.isFinite(id)) {
        this.loadProjet(id);
      } else {
        this.initCreation();
      }
    });
  }

  get isCreation(): boolean {
    return !this.edition();
  }

  get titre(): string {
    const projet = this.projet();
    if (!projet) {
      return 'Nouveau projet';
    }
    return `${projet.reference_affaire} — ${projet.nom}`;
  }

  get polices(): FormArray<PoliceForm> {
    return this.form.controls.polices;
  }

  get couleurs(): FormArray<CouleurForm> {
    return this.form.controls.couleurs;
  }

  get pictogrammes(): FormArray<PictogrammeForm> {
    return this.form.controls.pictogrammes;
  }

  private initCreation(): void {
    this.projet.set(null);
    this.edition.set(false);
    this.loading.set(false);
    this.resetForm();
  }

  private loadProjet(id: number): void {
    this.loading.set(true);
    this.service.get(id).subscribe({
      next: (projet) => {
        this.projet.set(projet);
        this.edition.set(true);
        this.applyProjet(projet);
        this.loading.set(false);
      },
      error: () => {
        this.loading.set(false);
        this.snackBar.open('Projet introuvable', 'OK', { duration: 3000 });
        void this.router.navigate(['/projets']);
      },
    });
  }

  private applyProjet(projet: Projet): void {
    const charte = nuancierToFormValue(projet.nuancier_charte);
    this.form.patchValue({
      reference_affaire: projet.reference_affaire,
      nom: projet.nom,
      objet: projet.objet ?? '',
      adresse: projet.adresse ?? '',
      client_groupe: projet.client_groupe ?? '',
      client_entite: projet.client_entite ?? '',
      maitrise_oeuvre: projet.maitrise_oeuvre ?? '',
      type_batiment: projet.type_batiment ?? null,
    });
    this.form.controls.polices.clear();
    this.form.controls.couleurs.clear();
    this.form.controls.pictogrammes.clear();
    for (const police of charte.polices) {
      this.form.controls.polices.push(buildPoliceForm(this.fb, police));
    }
    for (const couleur of charte.couleurs) {
      this.form.controls.couleurs.push(buildCouleurForm(this.fb, couleur));
    }
    for (const pictogramme of charte.pictogrammes) {
      this.form.controls.pictogrammes.push(
        buildPictogrammeForm(this.fb, pictogramme),
      );
    }
    this.dirty.set(false);
  }

  private resetForm(): void {
    this.form.reset({
      reference_affaire: '',
      nom: '',
      objet: '',
      adresse: '',
      client_groupe: '',
      client_entite: '',
      maitrise_oeuvre: '',
      type_batiment: null,
    });
    this.form.controls.polices.clear();
    this.form.controls.couleurs.clear();
    this.form.controls.pictogrammes.clear();
    this.dirty.set(false);
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      this.snackBar.open('Certains champs sont invalides', 'OK', { duration: 3000 });
      return;
    }
    const raw = this.form.getRawValue();
    const payload: ProjetPayload = {
      reference_affaire: raw.reference_affaire,
      nom: raw.nom,
      objet: raw.objet || null,
      adresse: raw.adresse || null,
      client_groupe: raw.client_groupe || null,
      client_entite: raw.client_entite || null,
      maitrise_oeuvre: raw.maitrise_oeuvre || null,
      type_batiment: raw.type_batiment ?? null,
      nuancier_charte: formValueToNuancier(raw),
    };
    this.saving.set(true);
    const projet = this.projet();
    if (projet) {
      this.service.update(projet.id, payload).subscribe({
        next: (updated) => this.onSaved(updated, 'Projet mis à jour'),
        error: () => this.onSaveError(),
      });
      return;
    }
    this.service.create(payload).subscribe({
      next: (created) => {
        this.onSaved(created, 'Projet créé');
        void this.router.navigate(['/projets', created.id, 'edition']);
      },
      error: () => this.onSaveError(),
    });
  }

  private onSaved(updated: Projet, message: string): void {
    this.saving.set(false);
    this.dirty.set(false);
    this.projet.set(updated);
    this.edition.set(true);
    this.snackBar.open(message, 'OK', { duration: 3000 });
    if (this.context.activeProjectId() === updated.id) {
      this.context.select(updated);
    }
  }

  private onSaveError(): void {
    this.saving.set(false);
    this.snackBar.open('Enregistrement impossible', 'OK', { duration: 4000 });
  }

  back(): void {
    if (!this.dirty()) {
      void this.router.navigate(['/projets']);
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
          void this.router.navigate(['/projets']);
        }
      });
  }
}
