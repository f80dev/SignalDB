import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Observable, tap } from 'rxjs';
import { AiSettings, AiSettingsUpdate } from '../models';

@Injectable({ providedIn: 'root' })
export class AiSettingsService {
  private readonly http = inject(HttpClient);
  private readonly base = '/api';

  /** Configuration IA courante (chargée depuis le serveur). */
  readonly settings = signal<AiSettings | null>(null);

  load(): Observable<AiSettings> {
    return this.http.get<AiSettings>(`${this.base}/settings/ai`).pipe(
      tap((settings) => this.settings.set(settings)),
    );
  }

  save(payload: AiSettingsUpdate): Observable<AiSettings> {
    return this.http.put<AiSettings>(`${this.base}/settings/ai`, payload).pipe(
      tap((settings) => this.settings.set(settings)),
    );
  }

  /** Fournisseur IA actif (DeepSeek, Claude ou manuel). */
  provider(): AiSettings['ai_provider'] {
    return this.settings()?.ai_provider ?? 'deepseek';
  }
}
