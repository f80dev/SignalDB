import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import {
  MAT_DIALOG_DATA,
  MatDialog,
  MatDialogModule,
  MatDialogRef,
} from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { map, Observable } from 'rxjs';
import { ClipboardService } from '../core/services/clipboard.service';
import { AiSettingsService } from '../core/services/ai-settings.service';
import { SettingsService } from '../core/services/settings.service';
import {
  MANUAL_AI_PROVIDER_LABELS,
  MANUAL_AI_PROVIDER_URLS,
  AiSettings,
  ManualAiProvider,
  manualAiModel,
} from '../core/models/ai-settings.model';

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

/**
 * Ouvre la boîte de dialogue « prompt à copier » et renvoie la réponse collée
 * (chaîne vide si l'utilisateur annule).
 */
export function openPromptClipboardDialog(
  dialog: MatDialog,
  data: PromptClipboardDialogData,
): Observable<string> {
  return dialog
    .open(PromptClipboardDialogComponent, {
      data,
      width: '760px',
      maxWidth: '95vw',
    })
    .afterClosed()
    .pipe(map((result) => result?.yaml ?? ''));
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
  private readonly settings = inject(SettingsService);

  readonly response = signal('');
  readonly copied = signal(false);
  readonly pasted = signal(false);
  readonly pasteError = signal(false);

  /** Moteur IA lancé au moment où le prompt est copié. */
  readonly engineLabel = signal<string>('');
  readonly engineModel = signal<string>('');
  readonly engineUrl = signal<string>('');
  /** Vrai si le navigateur a bloqué l'ouverture automatique de la fenêtre. */
  readonly engineBlocked = signal(false);

  constructor() {
    this.resolveEngine();
  }

  private resolveEngine(): void {
    if (this.data.engineProvider) {
      this.applyEngine(
        this.data.engineProvider,
        this.data.engineLabel ?? this.data.engineProvider,
        this.data.engineModel ?? '',
      );
      return;
    }
    // Le moteur mémorisé dans les cookies du navigateur est prioritaire.
    const stored = this.settings.readStoredManualAiProvider();
    const settings = this.aiSettings.settings();
    if (settings) {
      this.applyConfiguredEngine(settings, stored);
      return;
    }
    this.aiSettings.load().subscribe({
      next: (loaded) => this.applyConfiguredEngine(loaded, stored),
      error: () => {
        // Configuration indisponible : le prompt reste copiable manuellement.
      },
    });
  }

  private applyConfiguredEngine(
    settings: AiSettings,
    stored: ManualAiProvider | null,
  ): void {
    const provider = stored ?? settings.manual_ai_provider;
    this.applyEngine(
      provider,
      MANUAL_AI_PROVIDER_LABELS[provider] ?? settings.manual_provider_label,
      manualAiModel(settings, provider),
    );
  }

  private applyEngine(provider: string, label: string, model: string): void {
    this.engineLabel.set(label);
    this.engineModel.set(model);
    this.engineUrl.set(
      MANUAL_AI_PROVIDER_URLS[provider as ManualAiProvider] ?? '',
    );
  }

  copyPrompt(): void {
    // L'écriture dans le presse-papier et l'ouverture de la fenêtre doivent
    // être déclenchées pendant le clic utilisateur : l'appel asynchrone après
    // un `await` fait perdre l'activation et finit bloqué par le navigateur.
    this.clipboard.copy(this.data.prompt).then((ok) => this.copied.set(ok));
    this.launchEngine();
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
