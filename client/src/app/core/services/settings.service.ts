import { DOCUMENT } from '@angular/common';
import { Injectable, inject, signal } from '@angular/core';

const COOKIE_CONFIRM_DELETE = 'signaldb_confirm_delete';
const COOKIE_DARK_THEME = 'signaldb_dark_theme';
const ONE_YEAR = 60 * 60 * 24 * 365;

@Injectable({ providedIn: 'root' })
export class SettingsService {
  private readonly document = inject(DOCUMENT);

  readonly confirmDelete = signal(this.readBoolean(COOKIE_CONFIRM_DELETE, true));
  readonly darkTheme = signal(this.readBoolean(COOKIE_DARK_THEME, false));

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
