import { TestBed } from '@angular/core/testing';
import { describe, expect, it, beforeEach } from 'vitest';
import { SettingsService } from './settings.service';

function clearCookies(): void {
  for (const part of document.cookie.split(';')) {
    const name = part.split('=')[0]?.trim();
    if (name) {
      document.cookie = `${name}=; path=/; max-age=0; SameSite=Lax`;
    }
  }
}

describe('SettingsService', () => {
  beforeEach(() => {
    clearCookies();
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({ providers: [SettingsService] });
  });

  function createService(): SettingsService {
    return TestBed.inject(SettingsService);
  }

  it('defaults the manual AI engine to deepseek', () => {
    const service = createService();
    expect(service.manualAiProvider()).toBe('deepseek');
    expect(service.readStoredManualAiProvider()).toBeNull();
  });

  it('persists the manual AI engine in a cookie', () => {
    const service = createService();
    service.setManualAiProvider('gemini');
    expect(service.manualAiProvider()).toBe('gemini');
    expect(document.cookie).toContain('signaldb_manual_ai_provider=gemini');
  });

  it('restores the manual AI engine from the cookie', () => {
    createService().setManualAiProvider('claude');

    TestBed.resetTestingModule();
    TestBed.configureTestingModule({ providers: [SettingsService] });
    const restored = createService();
    expect(restored.manualAiProvider()).toBe('claude');
    expect(restored.readStoredManualAiProvider()).toBe('claude');
  });

  it('ignores an unknown engine stored in the cookie', () => {
    document.cookie =
      'signaldb_manual_ai_provider=unknown; path=/; max-age=3600; SameSite=Lax';

    const service = createService();
    expect(service.manualAiProvider()).toBe('deepseek');
    expect(service.readStoredManualAiProvider()).toBeNull();
  });
});
