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
import { MatDialog } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatTabsModule } from '@angular/material/tabs';
import { MatTooltipModule } from '@angular/material/tooltip';
import { Subscription } from 'rxjs';
import { CouleurForm, buildCouleurForm, usagesToChips } from './charte-form';
import { PaletteColor } from './charte-palette';
import {
  PaletteGeneratorDialogComponent,
  PaletteGeneratorResult,
} from './palette-generator-dialog.component';
import {
  PalettePickerDialogComponent,
  PalettePickerResult,
} from './palette-picker-dialog.component';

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
    MatTabsModule,
    MatTooltipModule,
  ],
  templateUrl: './charte-couleurs.html',
})
export class CharteCouleursComponent implements OnInit, OnDestroy {
  private readonly fb = inject(FormBuilder);
  private readonly cdr = inject(ChangeDetectorRef);
  private readonly dialog = inject(MatDialog);

  readonly couleurs = input.required<FormArray<CouleurForm>>();

  /** Bande de swatches, triée par ordre puis par nom. */
  readonly swatches = signal<Swatch[]>([]);

  /** Onglet actif dans la palette. */
  readonly selectedIndex = signal(0);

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
    this.selectedIndex.set(this.couleurs().length - 1);
  }

  remove(index: number): void {
    this.couleurs().removeAt(index);
    const max = Math.max(this.couleurs().length - 1, 0);
    this.selectedIndex.update((current) => Math.min(current, max));
  }

  /** Ouvre l'outil de génération automatique de palette. */
  openGenerator(): void {
    this.dialog
      .open(PaletteGeneratorDialogComponent, { width: '720px', maxWidth: '95vw' })
      .afterClosed()
      .subscribe((result: PaletteGeneratorResult | undefined) => {
        if (result?.colors?.length) {
          this.appendColors(result.colors);
        }
      });
  }

  /** Ouvre l'outil de sélection dans les palettes de couleurs existantes. */
  openPicker(): void {
    const existing: PaletteColor[] = this.couleurs()
      .getRawValue()
      .map((couleur) => ({
        nom: couleur.nom || 'Sans nom',
        hex: (couleur.hex || '').toUpperCase(),
      }))
      .filter((couleur) => /^#[0-9A-F]{6}$/.test(couleur.hex));

    this.dialog
      .open(PalettePickerDialogComponent, {
        data: { existing },
        width: '760px',
        maxWidth: '95vw',
      })
      .afterClosed()
      .subscribe((result: PalettePickerResult | undefined) => {
        if (result?.colors?.length) {
          this.appendColors(result.colors);
        }
      });
  }

  /** Ajoute les couleurs sélectionnées en fin de charte et active la dernière. */
  private appendColors(colors: PaletteColor[]): void {
    let last = -1;
    for (const color of colors) {
      const ordre = this.couleurs().length;
      this.couleurs().push(
        buildCouleurForm(this.fb, {
          nom: color.nom,
          hex: color.hex.toUpperCase(),
          ordre,
        }),
      );
      last = this.couleurs().length - 1;
    }
    if (last >= 0) {
      this.selectedIndex.set(last);
    }
    this.cdr.markForCheck();
  }

  /** Memorise l'onglet sélectionné dans la palette. */
  onTabSelected(index: number): void {
    this.selectedIndex.set(index);
  }

  addUsage(couleur: CouleurForm, raw: string): void {
    couleur.controls.usages.setValue(usagesToChips([...couleur.controls.usages.value, raw]));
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
