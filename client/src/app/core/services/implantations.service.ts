import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import {
  Implantation,
  ImplantationAiApplyRequest,
  ImplantationAiPrompt,
  ImplantationAiReport,
  ImplantationAiRequest,
  ImplantationCreate,
  ImplantationDuplicatePayload,
  ImplantationPage,
  ImplantationUpdate,
} from '../models';

@Injectable({ providedIn: 'root' })
export class ImplantationsService {
  private readonly http = inject(HttpClient);
  private readonly base = '/api';

  list(projetId: number, planId?: number | null): Observable<ImplantationPage> {
    const suffix = planId ? `?plan_id=${planId}` : '';
    return this.http.get<ImplantationPage>(
      `${this.base}/projets/${projetId}/implantations${suffix}`,
    );
  }

  create(projetId: number, payload: ImplantationCreate): Observable<Implantation> {
    return this.http.post<Implantation>(
      `${this.base}/projets/${projetId}/implantations`,
      payload,
    );
  }

  update(id: number, payload: ImplantationUpdate): Observable<Implantation> {
    return this.http.patch<Implantation>(
      `${this.base}/implantations/${id}`,
      payload,
    );
  }

  duplicate(
    id: number,
    payload: ImplantationDuplicatePayload,
  ): Observable<Implantation> {
    return this.http.post<Implantation>(
      `${this.base}/implantations/${id}/duplicate`,
      payload,
    );
  }

  delete(id: number): Observable<void> {
    return this.http.delete<void>(`${this.base}/implantations/${id}`);
  }

  generateAi(
    projetId: number,
    payload: ImplantationAiRequest,
  ): Observable<ImplantationAiReport> {
    return this.http.post<ImplantationAiReport>(
      `${this.base}/projets/${projetId}/implantations/generate-ai`,
      payload,
    );
  }

  /** Récupère le prompt à copier dans le presse-papier (mode manuel). */
  aiPrompt(
    projetId: number,
    payload: ImplantationAiRequest,
  ): Observable<ImplantationAiPrompt> {
    return this.http.post<ImplantationAiPrompt>(
      `${this.base}/projets/${projetId}/implantations/ai-prompt`,
      payload,
    );
  }

  /** Applique une réponse YAML collée manuellement. */
  applyAi(
    projetId: number,
    payload: ImplantationAiApplyRequest,
  ): Observable<ImplantationAiReport> {
    return this.http.post<ImplantationAiReport>(
      `${this.base}/projets/${projetId}/implantations/ai-apply`,
      payload,
    );
  }
}
