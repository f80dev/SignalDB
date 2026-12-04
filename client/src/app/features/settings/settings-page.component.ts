import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatSnackBar } from '@angular/material/snack-bar';
import {
  AI_PROVIDERS,
  AI_PROVIDER_LABELS,
  AiProvider,
  AiSettings,
  MANUAL_AI_PROVIDERS,
  ManualAiProvider,
} from '../../core/models';
import { AiSettingsService } from '../../core/services/ai-settings.service';
import { SettingsService } from '../../core/services/settings.service';
import { PageHeaderComponent } from '../../shared/page-header.component';

@Component({
  selector: 'app-settings-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    FormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatIconModule,
    MatInputModule,
    MatSelectModule,
    MatSlideToggleModule,
    PageHeaderComponent,
  ],
  templateUrl: './settings-page.html',
})
export class SettingsPageComponent {
  private readonly settings = inject(SettingsService);
  private readonly aiSettings = inject(AiSettingsService);
  private readonly snackBar = inject(MatSnackBar);

  readonly confirmDelete = this.settings.confirmDelete;
  readonly darkTheme = this.settings.darkTheme;

  readonly providers = AI_PROVIDERS;
  readonly providerLabels = AI_PROVIDER_LABELS;
  readonly manualProviders = MANUAL_AI_PROVIDERS;

  readonly ai = signal<AiSettings | null>(null);
  readonly aiSaving = signal(false);
  readonly aiLoading = signal(true);

  /** Moteur IA à lancer : mémorisé dans les cookies du navigateur. */
  readonly manualEngine = this.settings.manualAiProvider;

  constructor() {
    this.aiSettings.load().subscribe({
      next: (settings) => {
        // Le cookie est prioritaire : il n'est initialisé depuis le serveur
        // que s'il n'existe pas encore pour ce navigateur.
        const stored = this.settings.readStoredManualAiProvider();
        const provider = stored ?? settings.manual_ai_provider;
        if (!stored) {
          this.settings.setManualAiProvider(provider);
        }
        this.ai.set({ ...settings, manual_ai_provider: provider });
        this.aiLoading.set(false);
      },
      error: () => this.aiLoading.set(false),
    });
  }

  onConfirmDeleteChange(value: boolean): void {
    this.settings.setConfirmDelete(value);
  }

  onDarkThemeChange(value: boolean): void {
    this.settings.setDarkTheme(value);
  }

  patchAi<K extends keyof AiSettings>(key: K, value: AiSettings[K]): void {
    const current = this.ai();
    if (current) {
      this.ai.set({ ...current, [key]: value });
    }
  }

  selectProvider(provider: AiProvider): void {
    this.patchAi('ai_provider', provider);
  }

  selectManualProvider(provider: ManualAiProvider): void {
    // Conservé dans les cookies : le choix du moteur est propre au navigateur.
    this.settings.setManualAiProvider(provider);
    this.patchAi('manual_ai_provider', provider);
  }

  /** Champ de modèle correspondant au moteur IA sélectionné en mode manuel. */
  readonly manualModelKey = computed<'deepseek_model' | 'anthropic_model' | 'gemini_model'>(
    () => {
      switch (this.manualEngine()) {
        case 'claude':
          return 'anthropic_model';
        case 'gemini':
          return 'gemini_model';
        default:
          return 'deepseek_model';
      }
    },
  );

  saveAi(): void {
    const current = this.ai();
    if (!current || this.aiSaving()) {
      return;
    }
    this.aiSaving.set(true);
    this.aiSettings
      .save({
        ai_provider: current.ai_provider,
        deepseek_api_key: current.deepseek_api_key,
        deepseek_model: current.deepseek_model,
        anthropic_api_key: current.anthropic_api_key,
        anthropic_model: current.anthropic_model,
        gemini_model: current.gemini_model,
        manual_ai_provider: current.manual_ai_provider,
      })
      .subscribe({
        next: (saved) => {
          this.ai.set(saved);
          this.aiSaving.set(false);
          this.snackBar.open('Configuration IA enregistrée', 'OK', { duration: 2500 });
        },
        error: () => {
          this.aiSaving.set(false);
          this.snackBar.open("Échec de l'enregistrement de la configuration IA", 'OK', {
            duration: 4000,
          });
        },
      });
  }
}
