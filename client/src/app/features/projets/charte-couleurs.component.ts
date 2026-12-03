import {
  ChangeDetectionStrategy,
  ChangeDetectorRef,
  Component,
  inject,
  input,
  OnDestroy,
  OnInit,
  signal,
} from '@angular/core';
import { FormArray, FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatChipsModule } from '@angular/material/chips';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatTooltipModule } from '@angular/material/tooltip';
import { Subscription } from 'rxjs';
import { CouleurForm, buildCouleurForm, usagesToChips } from './charte-form';

interface Swatch {
  nom: string;
  hex: string;
}

@Component({
  selector: 'app-charte-couleurs',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ReactiveFormsModule,
    MatButtonModule,
    MatChipsModule,
    MatFormFieldModule,
    MatIconModule,
    MatInputModule,
    MatTooltipModule,
  ],
  templateUrl: './charte-couleurs.html',
})
export class CharteCouleursComponent implements OnInit, OnDestroy {
  private readonly fb = inject(FormBuilder);
  private readonly cdr = inject(ChangeDetectorRef);

  readonly couleurs = input.required<FormArray<CouleurForm>>();

  /** Bande de swatches, triée par ordre puis par nom. */
  readonly swatches = signal<Swatch[]>([]);

  private subscription?: Subscription;

  ngOnInit(): void {
    this.refreshSwatches();
    this.subscription = this.couleurs().valueChanges.subscribe(() => {
      this.refreshSwatches();
      this.cdr.markForCheck();
    });
  }

  ngOnDestroy(): void {
    this.subscription?.unsubscribe();
  }

  private refreshSwatches(): void {
    const items = this.couleurs()
      .getRawValue()
      .map((couleur, index) => ({
        nom: couleur.nom,
        hex: couleur.hex,
        ordre: Number(couleur.ordre ?? index),
      }))
      .sort((a, b) => a.ordre - b.ordre || a.nom.localeCompare(b.nom));
    this.swatches.set(items.map(({ nom, hex }) => ({ nom, hex })));
  }

  add(): void {
    const ordre = this.couleurs().length;
    this.couleurs().push(buildCouleurForm(this.fb, { ordre }));
  }

  remove(index: number): void {
    this.couleurs().removeAt(index);
  }

  addUsage(couleur: CouleurForm, raw: string): void {
    couleur.controls.usages.setValue(
      usagesToChips([...couleur.controls.usages.value, raw]),
    );
  }

  removeUsage(couleur: CouleurForm, usage: string): void {
    couleur.controls.usages.setValue(
      couleur.controls.usages.value.filter((item) => item !== usage),
    );
  }

  onUsageKeydown(event: KeyboardEvent, couleur: CouleurForm): void {
    if (event.key !== ',') {
      return;
    }
    event.preventDefault();
    const input = event.target as HTMLInputElement;
    const value = input.value;
    if (value.trim()) {
      this.addUsage(couleur, value);
    }
    input.value = '';
  }

  /** Synchronise le sélecteur de couleur et le champ texte. */
  onHexInput(couleur: CouleurForm, event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    couleur.controls.hex.setValue(value.toUpperCase());
  }

  /** Valeur sûre pour l'aperçu (le champ HTML color exige #RRGGBB). */
  safeHex(value: string): string {
    return /^#[0-9A-Fa-f]{6}$/.test(value) ? value : '#000000';
  }

  isHexValid(couleur: CouleurForm): boolean {
    return /^#[0-9A-Fa-f]{6}$/.test(couleur.controls.hex.value);
  }
}
