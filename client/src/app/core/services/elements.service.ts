import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import {
  ElementCreatePayload,
  ElementDuplicatePayload,
  ElementFilters,
  ElementImageAnalysis,
  ElementImportReport,
  ElementPage,
  ElementSignaletique,
  ElementUpdate,
  VisionStatus,
} from '../models';

@Injectable({ providedIn: 'root' })
export class ElementsService {
  private readonly http = inject(HttpClient);
  private readonly base = '/api/elements';

  list(filters: ElementFilters = {}): Observable<ElementPage> {
    let params = new HttpParams();
    for (const [key, value] of Object.entries(filters)) {
      if (value !== null && value !== undefined && value !== '') {
        params = params.set(key, String(value));
      }
    }
    return this.http.get<ElementPage>(this.base, { params });
  }

  categories(): Observable<string[]> {
    return this.http.get<string[]>(`${this.base}/categories`);
  }

  create(payload: ElementCreatePayload): Observable<ElementSignaletique> {
    return this.http.post<ElementSignaletique>(this.base, payload);
  }

  visionStatus(): Observable<VisionStatus> {
    return this.http.get<VisionStatus>(`${this.base}/vision-status`);
  }

  /** Envoie une photo d'élément au modèle de vision pour extraction des champs. */
  analyzeImage(file: File): Observable<ElementImageAnalysis> {
    const form = new FormData();
    form.append('file', file);
    return this.http.post<ElementImageAnalysis>(
      `${this.base}/analyze-image`,
      form,
    );
  }

  get(id: number): Observable<ElementSignaletique> {
    return this.http.get<ElementSignaletique>(`${this.base}/${id}`);
  }

  update(id: number, payload: ElementUpdate): Observable<ElementSignaletique> {
    return this.http.patch<ElementSignaletique>(`${this.base}/${id}`, payload);
  }

  delete(id: number): Observable<void> {
    return this.http.delete<void>(`${this.base}/${id}`);
  }

  importYaml(file: File, useAi: boolean): Observable<ElementImportReport> {
    const form = new FormData();
    form.append('file', file);
    form.append('use_ai_enrichment', String(useAi));
    return this.http.post<ElementImportReport>(
      `${this.base}/import-yaml`,
      form,
    );
  }

  duplicate(
    id: number,
    payload: ElementDuplicatePayload,
  ): Observable<ElementSignaletique[]> {
    return this.http.post<ElementSignaletique[]>(
      `${this.base}/${id}/duplicate`,
      payload,
    );
  }
}
