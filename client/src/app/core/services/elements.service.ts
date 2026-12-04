import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import {
  ElementCreatePayload,
  ElementDuplicatePayload,
  ElementFilters,
  ElementImageAnalysis,
  ElementImportReport,
  ElementModele3D,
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

  /**
   * Supprime un élément. `force` supprime aussi les implantations qui le
   * référencent (le serveur refuse la suppression sinon, en 409).
   */
  delete(id: number, force = false): Observable<void> {
    return this.http.delete<void>(`${this.base}/${id}`, {
      params: { force },
    });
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

  /** Analyse un document PDF par l'IA et crée l'élément de signalétique correspondant. */
  importDocument(file: File): Observable<ElementSignaletique> {
    const form = new FormData();
    form.append('file', file);
    return this.http.post<ElementSignaletique>(`${this.base}/import-document`, form);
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

  /** Représentation 3D (OBJ) déjà enregistrée pour l'élément. */
  modele3d(id: number): Observable<ElementModele3D> {
    return this.http.get<ElementModele3D>(`${this.base}/${id}/modele-3d`);
  }

  /** Génère la représentation 3D de l'élément avec l'IA. */
  generateModele3d(id: number): Observable<ElementModele3D> {
    return this.http.post<ElementModele3D>(`${this.base}/${id}/modele-3d`, {});
  }

  /** Remplace la représentation 3D par un fichier OBJ fourni manuellement. */
  uploadModele3d(id: number, file: File): Observable<ElementModele3D> {
    const form = new FormData();
    form.append('file', file);
    return this.http.post<ElementModele3D>(
      `${this.base}/${id}/modele-3d/upload`,
      form,
    );
  }

  /** Supprime la représentation 3D de l'élément. */
  deleteModele3d(id: number): Observable<void> {
    return this.http.delete<void>(`${this.base}/${id}/modele-3d`);
  }
}
