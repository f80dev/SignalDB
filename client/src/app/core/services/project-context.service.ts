import { computed, Injectable, signal } from '@angular/core';
import { Projet } from '../models';

const STORAGE_KEY = 'signaldb.activeProject';

@Injectable({ providedIn: 'root' })
export class ProjectContextService {
  private readonly state = signal<Projet | null>(this.readStored());

  readonly activeProject = this.state.asReadonly();
  readonly activeProjectId = computed(() => this.state()?.id ?? null);

  select(projet: Projet): void {
    this.state.set(projet);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(projet));
    } catch {
      /* storage unavailable */
    }
  }

  clear(): void {
    this.state.set(null);
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      /* storage unavailable */
    }
  }

  private readStored(): Projet | null {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      return raw ? (JSON.parse(raw) as Projet) : null;
    } catch {
      return null;
    }
  }
}
