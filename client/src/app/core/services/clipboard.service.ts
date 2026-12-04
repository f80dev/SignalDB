import { DOCUMENT } from '@angular/common';
import { Injectable, inject } from '@angular/core';

/** Copie de texte dans le presse-papier (avec repli pour les contextes non sécurisés). */
@Injectable({ providedIn: 'root' })
export class ClipboardService {
  private readonly document = inject(DOCUMENT);

  async copy(text: string): Promise<boolean> {
    const value = text ?? '';
    const navigatorRef = this.document.defaultView?.navigator;
    if (navigatorRef?.clipboard?.writeText) {
      try {
        await navigatorRef.clipboard.writeText(value);
        return true;
      } catch {
        // Repli sur execCommand.
      }
    }
    return this.copyFallback(value);
  }

  /** Lit le contenu texte du presse-papier (chaîne vide si non disponible). */
  async read(): Promise<string> {
    const navigatorRef = this.document.defaultView?.navigator;
    if (navigatorRef?.clipboard?.readText) {
      try {
        return (await navigatorRef.clipboard.readText()) ?? '';
      } catch {
        return '';
      }
    }
    return '';
  }

  private copyFallback(text: string): boolean {
    const doc = this.document;
    if (!doc?.body) {
      return false;
    }
    const textarea = doc.createElement('textarea');
    textarea.value = text;
    textarea.setAttribute('readonly', '');
    textarea.style.position = 'fixed';
    textarea.style.opacity = '0';
    doc.body.appendChild(textarea);
    textarea.select();
    try {
      return doc.execCommand('copy');
    } catch {
      return false;
    } finally {
      doc.body.removeChild(textarea);
    }
  }
}
