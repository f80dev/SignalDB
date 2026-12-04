import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import {
  ElementCreatePayload,
  ElementDocumentImportReport,
  ElementDuplicatePayload,
  ElementFilters,
  ElementImageAnalysis,
  ElementImportReport,
  ElementModele3D,
  ElementModele3DPrompt,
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

  documentStatus(): Observable<VisionStatus> {
    return this.http.get<VisionStatus>(`${this.base}/document-status`);
  }

  /** Envoie un PDF au modèle de texte pour extraire les paramètres de l'élément. */
  analyzeDocument(file: File): Observable<ElementImageAnalysis> {
    const form = new FormData();
    form.append('file', file);
    return this.http.post<ElementImageAnalysis>(
      `${this.base}/analyze-document`,
      form,
    );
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

  importYaml(
    file: File,
    useAi: boolean,
    projetId?: number | null,
  ): Observable<ElementImportReport> {
    const form = new FormData();
    form.append('file', file);
    form.append('use_ai_enrichment', String(useAi));
    if (projetId !== null && projetId !== undefined) {
      form.append('projet_id', String(projetId));
    }
    return this.http.post<ElementImportReport>(
      `${this.base}/import-yaml`,
      form,
    );
  }

  /** Analyse un document PDF par l'IA et crée l'élément de signalétique correspondant. */
  importDocument(
    file: File,
    projetId?: number | null,
  ): Observable<ElementSignaletique> {
    const form = new FormData();
    form.append('file', file);
    if (projetId !== null && projetId !== undefined) {
      form.append('projet_id', String(projetId));
    }
    return this.http.post<ElementSignaletique>(`${this.base}/import-document`, form);
  }

  /**
   * Analyse plusieurs documents PDF par l'IA et crée un élément par document.
   */
  importDocuments(
    files: File[],
    projetId?: number | null,
  ): Observable<ElementDocumentImportReport> {
    const form = new FormData();
    for (const file of files) {
      form.append('files', file, file.name);
    }
    if (projetId !== null && projetId !== undefined) {
      form.append('projet_id', String(projetId));
    }
    return this.http.post<ElementDocumentImportReport>(
      `${this.base}/import-documents`,
      form,
    );
  }

  /** Rend le prompt `analyse_element.md` pour un document PDF (mode manuel). */
  documentPrompt(file: File): Observable<{ prompt: string; document_name: string }> {
    const form = new FormData();
    form.append('file', file);
    return this.http.post<{ prompt: string; document_name: string }>(
      `${this.base}/document-prompt`,
      form,
    );
  }

  /** Normalise une réponse YAML/JSON de l'IA sans créer d'élément (mode manuel). */
  parseAnalysisYaml(file: File): Observable<ElementImageAnalysis> {
    const form = new FormData();
    form.append('file', file);
    return this.http.post<ElementImageAnalysis>(
      `${this.base}/parse-analysis-yaml`,
      form,
    );
  }

  /** Crée un élément depuis la réponse YAML/JSON de l'IA (mode manuel). */
  importAnalysisYaml(
    file: File,
    projetId?: number | null,
  ): Observable<ElementSignaletique> {
    const form = new FormData();
    form.append('file', file);
    if (projetId !== null && projetId !== undefined) {
      form.append('projet_id', String(projetId));
    }
    return this.http.post<ElementSignaletique>(
      `${this.base}/import-analysis-yaml`,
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

  /** Représentation 3D (OBJ) déjà enregistrée pour l'élément. */
  modele3d(id: number): Observable<ElementModele3D> {
    return this.http.get<ElementModele3D>(`${this.base}/${id}/modele-3d`);
  }

  /** Génère la représentation 3D de l'élément avec l'IA. */
  generateModele3d(id: number): Observable<ElementModele3D> {
    return this.http.post<ElementModele3D>(`${this.base}/${id}/modele-3d`, {});
  }

  /** Indique comment la génération 3D est disponible (IA ou copier / coller). */
  modele3dStatus(): Observable<VisionStatus> {
    return this.http.get<VisionStatus>(`${this.base}/modele-3d-status`);
  }

  /** Rend le prompt `gen_3d.md` pour l'élément (mode copier / coller). */
  modele3dPrompt(id: number): Observable<ElementModele3DPrompt> {
    return this.http.get<ElementModele3DPrompt>(
      `${this.base}/${id}/modele-3d/prompt`,
    );
  }

  /** Convertit une réponse IA collée et l'enregistre comme modèle 3D. */
  applyModele3d(id: number, response: string): Observable<ElementModele3D> {
    return this.http.post<ElementModele3D>(
      `${this.base}/${id}/modele-3d/apply`,
      { response },
    );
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
