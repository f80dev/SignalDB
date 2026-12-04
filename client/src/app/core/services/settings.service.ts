import { DOCUMENT } from '@angular/common';
import { Injectable, inject, signal } from '@angular/core';
import { MANUAL_AI_PROVIDERS, ManualAiProvider } from '../models/ai-settings.model';

const COOKIE_CONFIRM_DELETE = 'signaldb_confirm_delete';
const COOKIE_DARK_THEME = 'signaldb_dark_theme';
const COOKIE_MANUAL_AI_PROVIDER = 'signaldb_manual_ai_provider';
const ONE_YEAR = 60 * 60 * 24 * 365;

const MANUAL_AI_PROVIDER_VALUES = MANUAL_AI_PROVIDERS.map((option) => option.value);

@Injectable({ providedIn: 'root' })
export class SettingsService {
  private readonly document = inject(DOCUMENT);

  readonly confirmDelete = signal(this.readBoolean(COOKIE_CONFIRM_DELETE, true));
  readonly darkTheme = signal(this.readBoolean(COOKIE_DARK_THEME, false));
  /** Moteur IA lancé en mode copier / coller (préférence propre au navigateur). */
  readonly manualAiProvider = signal<ManualAiProvider>(
    this.readManualAiProvider() ?? 'deepseek',
  );

  constructor() {
    this.applyTheme();
  }

  setConfirmDelete(value: boolean): void {
    this.confirmDelete.set(value);
    this.writeCookie(COOKIE_CONFIRM_DELETE, value ? '1' : '0');
  }

  setDarkTheme(value: boolean): void {
    this.darkTheme.set(value);
    this.writeCookie(COOKIE_DARK_THEME, value ? '1' : '0');
    this.applyTheme();
  }

  setManualAiProvider(value: ManualAiProvider): void {
    this.manualAiProvider.set(value);
    this.writeCookie(COOKIE_MANUAL_AI_PROVIDER, value);
  }

  /** Moteur mémorisé dans les cookies, ou null si aucun cookie valide. */
  readStoredManualAiProvider(): ManualAiProvider | null {
    return this.readManualAiProvider();
  }

  private applyTheme(): void {
    const root = this.document.documentElement;
    if (this.darkTheme()) {
      root.classList.add('dark-theme');
    } else {
      root.classList.remove('dark-theme');
    }
  }

  private readBoolean(name: string, fallback: boolean): boolean {
    const raw = this.readCookie(name);
    if (raw === null) {
      return fallback;
    }
    return raw === '1';
  }

  private readManualAiProvider(): ManualAiProvider | null {
    const raw = this.readCookie(COOKIE_MANUAL_AI_PROVIDER);
    if (raw === null) {
      return null;
    }
    return MANUAL_AI_PROVIDER_VALUES.includes(raw as ManualAiProvider)
      ? (raw as ManualAiProvider)
      : null;
  }

  private readCookie(name: string): string | null {
    const all = this.document.cookie ?? '';
    for (const part of all.split(';')) {
      const [key, ...rest] = part.trim().split('=');
      if (key === name) {
        return decodeURIComponent(rest.join('='));
      }
    }
    return null;
  }

  private writeCookie(name: string, value: string): void {
    this.document.cookie = `${name}=${encodeURIComponent(value)}; path=/; max-age=${ONE_YEAR}; SameSite=Lax`;
  }
}
