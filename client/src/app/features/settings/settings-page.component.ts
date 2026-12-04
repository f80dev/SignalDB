import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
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

  constructor() {
    this.aiSettings.load().subscribe({
      next: (settings) => {
        this.ai.set(settings);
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
    this.patchAi('manual_ai_provider', provider);
  }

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
