import { HttpClient, HttpEvent } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { Plan, PlanPatch, PlanUploadOptions } from '../models';

@Injectable({ providedIn: 'root' })
export class PlansService {
  private readonly http = inject(HttpClient);
  private readonly base = '/api';

  listByProject(projetId: number): Observable<Plan[]> {
    return this.http.get<Plan[]>(`${this.base}/projets/${projetId}/plans`);
  }

  get(planId: number): Observable<Plan> {
    return this.http.get<Plan>(`${this.base}/plans/${planId}`);
  }

  upload(
    projetId: number,
    file: File,
    options: PlanUploadOptions,
  ): Observable<HttpEvent<Plan[]>> {
    const form = new FormData();
    form.append('file', file);
    form.append('prefixe_code', options.prefixe_code);
    form.append('dpi', String(options.dpi));
    if (options.niveau_defaut) {
      form.append('niveau_defaut', options.niveau_defaut);
    }
    return this.http.post<Plan[]>(
      `${this.base}/projets/${projetId}/plans/upload-pdf`,
      form,
      { reportProgress: true, observe: 'events' },
    );
  }

  patch(planId: number, payload: PlanPatch): Observable<Plan> {
    return this.http.patch<Plan>(`${this.base}/plans/${planId}`, payload);
  }

  thumbnailUrl(planId: number): string {
    return `${this.base}/plans/${planId}/thumbnail`;
  }
}
