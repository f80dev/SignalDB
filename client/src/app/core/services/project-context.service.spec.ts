import { describe, expect, it, beforeEach } from 'vitest';
import { Projet } from '../models';
import { ProjectContextService } from './project-context.service';

const PROJET: Projet = {
  id: 12,
  reference_affaire: '788393',
  nom: 'Hôpital Privé du Grand Narbonne',
};

describe('ProjectContextService', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('starts with no active project', () => {
    const service = new ProjectContextService();
    expect(service.activeProject()).toBeNull();
    expect(service.activeProjectId()).toBeNull();
  });

  it('persists and restores the selected project', () => {
    const service = new ProjectContextService();
    service.select(PROJET);
    expect(service.activeProject()).toEqual(PROJET);
    expect(service.activeProjectId()).toBe(12);

    const restored = new ProjectContextService();
    expect(restored.activeProject()?.reference_affaire).toBe('788393');
  });

  it('clears the active project', () => {
    const service = new ProjectContextService();
    service.select(PROJET);
    service.clear();
    expect(service.activeProject()).toBeNull();
    expect(localStorage.getItem('signaldb.activeProject')).toBeNull();
  });
});
