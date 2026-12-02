import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { Projet, ProjetPayload } from '../models';

@Injectable({ providedIn: 'root' })
export class ProjetsService {
  private readonly http = inject(HttpClient);
  private readonly base = '/api/projets';

  list(): Observable<Projet[]> {
    return this.http.get<Projet[]>(this.base);
  }

  get(id: number): Observable<Projet> {
    return this.http.get<Projet>(`${this.base}/${id}`);
  }

  create(payload: ProjetPayload): Observable<Projet> {
    return this.http.post<Projet>(this.base, payload);
  }

  update(id: number, payload: Partial<ProjetPayload>): Observable<Projet> {
    return this.http.put<Projet>(`${this.base}/${id}`, payload);
  }

  delete(id: number): Observable<void> {
    return this.http.delete<void>(`${this.base}/${id}`);
  }
}
