import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import {
  MAT_DIALOG_DATA,
  MatDialogModule,
  MatDialogRef,
} from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { ClipboardService } from '../core/services/clipboard.service';
import { AiSettingsService } from '../core/services/ai-settings.service';
import {
  MANUAL_AI_PROVIDER_URLS,
  ManualAiProvider,
} from '../core/models/ai-settings.model';

const ENGINE_URLS: Record<string, string> = MANUAL_AI_PROVIDER_URLS;

export interface PromptClipboardDialogData {
  prompt: string;
  title?: string;
  instructions?: string;
  planUrl?: string | null;
  planCode?: string | null;
  responseLabel?: string;
  /** Moteur IA à lancer (surcharge la configuration des paramètres). */
  engineProvider?: string | null;
  engineLabel?: string | null;
  engineModel?: string | null;
}

export interface PromptClipboardDialogResult {
  yaml: string;
}

@Component({
  selector: 'app-prompt-clipboard-dialog',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    FormsModule,
    MatButtonModule,
    MatDialogModule,
    MatFormFieldModule,
    MatIconModule,
    MatInputModule,
  ],
  templateUrl: './prompt-clipboard-dialog.html',
})
export class PromptClipboardDialogComponent {
  readonly data = inject<PromptClipboardDialogData>(MAT_DIALOG_DATA);
  readonly ref = inject<
    MatDialogRef<PromptClipboardDialogComponent, PromptClipboardDialogResult>
  >(MatDialogRef);
  private readonly clipboard = inject(ClipboardService);
  private readonly aiSettings = inject(AiSettingsService);

  readonly response = signal('');
  readonly copied = signal(false);
  readonly pasted = signal(false);
  readonly pasteError = signal(false);

  /** Moteur IA lancé au moment où le prompt est copié. */
  readonly engineProvider = signal<string | null>(null);
  readonly engineLabel = signal<string>('');
  readonly engineModel = signal<string>('');
  readonly engineUrl = signal<string>('');
  /** Vrai si le navigateur a bloqué l'ouverture automatique de la fenêtre. */
  readonly engineBlocked = signal(false);

  constructor() {
    this.resolveEngine();
  }

  private resolveEngine(): void {
    const data = this.data;
    const apply = (provider: string, label: string, model: string): void => {
      this.engineProvider.set(provider);
      this.engineLabel.set(label);
      this.engineModel.set(model);
      this.engineUrl.set(ENGINE_URLS[provider] ?? '');
    };
    if (data.engineProvider) {
      apply(
        data.engineProvider,
        data.engineLabel ?? data.engineProvider,
        data.engineModel ?? '',
      );
      return;
    }
    const settings = this.aiSettings.settings();
    if (settings) {
      apply(
        settings.manual_ai_provider,
        settings.manual_provider_label,
        settings.manual_model,
      );
      return;
    }
    this.aiSettings.load().subscribe({
      next: (loaded) =>
        apply(
          loaded.manual_ai_provider,
          loaded.manual_provider_label,
          loaded.manual_model,
        ),
      error: () => {
        // Configuration indisponible : le prompt reste copiable manuellement.
      },
    });
  }

  copyPrompt(): void {
    // L'écriture dans le presse-papier et l'ouverture de la fenêtre doivent
    // être déclenchées pendant le clic utilisateur : l'appel asynchrone après
    // un `await` fait perdre l'activation et finit bloqué par le navigateur.
    const copying = this.clipboard.copy(this.data.prompt);
    this.launchEngine();
    copying.then((ok) => this.copied.set(ok));
  }

  /** Ouvre le moteur IA configuré (le prompt est déjà dans le presse-papier). */
  launchEngine(): void {
    const url = this.engineUrl();
    if (!url) {
      return;
    }
    // Note : avec la feature 'noopener', window.open renvoie toujours null
    // (spec HTML), on neutralise donc opener manuellement pour pouvoir
    // détecter un blocage par le navigateur.
    const opened = window.open(url, '_blank');
    if (opened) {
      opened.opener = null;
      this.engineBlocked.set(false);
    } else {
      this.engineBlocked.set(true);
    }
  }

  async pasteResponse(): Promise<void> {
    const text = await this.clipboard.read();
    this.pasted.set(Boolean(text));
    this.pasteError.set(!text);
    if (text) {
      this.response.set(text);
    }
  }

  apply(): void {
    const yaml = this.response().trim();
    if (yaml) {
      this.ref.close({ yaml });
    }
  }
}
