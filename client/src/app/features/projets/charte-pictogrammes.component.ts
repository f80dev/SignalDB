import {
  ChangeDetectionStrategy,
  ChangeDetectorRef,
  Component,
  inject,
  input,
  OnDestroy,
  OnInit,
} from '@angular/core';
import { FormArray, FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatTooltipModule } from '@angular/material/tooltip';
import { Subscription } from 'rxjs';
import {
  PictogrammeForm,
  buildPictogrammeForm,
  buildRepresentationForm,
} from './charte-form';

@Component({
  selector: 'app-charte-pictogrammes',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ReactiveFormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatIconModule,
    MatInputModule,
    MatSelectModule,
    MatTooltipModule,
  ],
  templateUrl: './charte-pictogrammes.html',
})
export class ChartePictogrammesComponent implements OnInit, OnDestroy {
  private readonly fb = inject(FormBuilder);
  private readonly cdr = inject(ChangeDetectorRef);

  readonly pictogrammes = input.required<FormArray<PictogrammeForm>>();

  readonly formats = ['svg', 'png', 'jpg', 'webp', 'eps', 'ai', 'autres'];
  readonly variantes = ['monochrome', 'couleur', 'trame', 'inverse'];

  private subscription?: Subscription;

  ngOnInit(): void {
    // Le tableau peut être modifié par la page parente : on demande une
    // vérification de la vue (composant OnPush).
    this.subscription = this.pictogrammes().valueChanges.subscribe(() =>
      this.cdr.markForCheck(),
    );
  }

  ngOnDestroy(): void {
    this.subscription?.unsubscribe();
  }

  add(): void {
    this.pictogrammes().push(buildPictogrammeForm(this.fb));
  }

  remove(index: number): void {
    this.pictogrammes().removeAt(index);
  }

  addRepresentation(pictogramme: PictogrammeForm): void {
    pictogramme.controls.representations.push(buildRepresentationForm(this.fb));
  }

  removeRepresentation(pictogramme: PictogrammeForm, index: number): void {
    pictogramme.controls.representations.removeAt(index);
  }

  /** Seules les URL http(s) sont affichables par le navigateur. */
  isPreviewable(chemin: string): boolean {
    const value = (chemin ?? '').trim().toLowerCase();
    return value.startsWith('http://') || value.startsWith('https://');
  }

  /** Libellé affiché dans la vignette quand l'aperçu n'est pas possible. */
  formatLabel(format: string): string {
    return format ? format.toUpperCase() : 'FORMAT';
  }
}
