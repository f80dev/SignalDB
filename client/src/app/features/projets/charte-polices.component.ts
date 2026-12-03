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
import { MatChipsModule } from '@angular/material/chips';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatTooltipModule } from '@angular/material/tooltip';
import { Subscription } from 'rxjs';
import {
  PoliceForm,
  buildPoliceFichierForm,
  buildPoliceForm,
  usagesToChips,
} from './charte-form';

@Component({
  selector: 'app-charte-polices',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ReactiveFormsModule,
    MatButtonModule,
    MatChipsModule,
    MatFormFieldModule,
    MatIconModule,
    MatInputModule,
    MatSelectModule,
    MatTooltipModule,
  ],
  templateUrl: './charte-polices.html',
})
export class ChartePolicesComponent implements OnInit, OnDestroy {
  private readonly fb = inject(FormBuilder);
  private readonly cdr = inject(ChangeDetectorRef);

  readonly polices = input.required<FormArray<PoliceForm>>();

  readonly formats = ['otf', 'ttf', 'woff', 'woff2', 'eot', 'autres'];

  private subscription?: Subscription;

  ngOnInit(): void {
    // Le tableau peut être modifié par la page parente : on demande une
    // vérification de la vue (composant OnPush).
    this.subscription = this.polices().valueChanges.subscribe(() =>
      this.cdr.markForCheck(),
    );
  }

  ngOnDestroy(): void {
    this.subscription?.unsubscribe();
  }

  add(): void {
    this.polices().push(buildPoliceForm(this.fb));
  }

  remove(index: number): void {
    this.polices().removeAt(index);
  }

  addFichier(police: PoliceForm): void {
    police.controls.fichiers.push(buildPoliceFichierForm(this.fb));
  }

  removeFichier(police: PoliceForm, index: number): void {
    police.controls.fichiers.removeAt(index);
  }

  addUsage(police: PoliceForm, raw: string): void {
    police.controls.usages.setValue(
      usagesToChips([...police.controls.usages.value, raw]),
    );
  }

  removeUsage(police: PoliceForm, usage: string): void {
    police.controls.usages.setValue(
      police.controls.usages.value.filter((item) => item !== usage),
    );
  }

  /** Empêche la virgule d'être saisie dans le champ d'ajout d'usage. */
  onUsageKeydown(event: KeyboardEvent, police: PoliceForm): void {
    if (event.key !== ',') {
      return;
    }
    event.preventDefault();
    const input = event.target as HTMLInputElement;
    const value = input.value;
    if (value.trim()) {
      this.addUsage(police, value);
    }
    input.value = '';
  }

  /** Police de rendu de l'aperçu (le rendu dépend de la police installée). */
  previewFont(nom: string): string {
    const name = nom.trim();
    return name ? `'${name}', sans-serif` : 'sans-serif';
  }
}
