import { HttpErrorResponse } from '@angular/common/http';

/**
 * Détail textuel renvoyé par l'API dans le corps d'une erreur HTTP.
 *
 * Le serveur expose toujours son message via `detail` (FastAPI) ; les autres
 * formes de réponse sont ignorées.
 */
export function errorDetail(error: unknown, fallback: string): string {
  const detail = (error as { error?: { detail?: unknown } })?.error?.detail;
  return typeof detail === 'string' ? detail : fallback;
}

/** Message lisible d'une erreur HTTP (détail de l'API prioritaire). */
export function errorMessage(error: HttpErrorResponse): string {
  const detail = error.error?.detail;
  if (typeof detail === 'string') {
    return detail;
  }
  if (detail && typeof detail === 'object') {
    if (Array.isArray(detail.conflicts)) {
      return `${detail.message ?? 'Conflict'}: ${detail.conflicts.join(', ')}`;
    }
    return detail.message ?? JSON.stringify(detail);
  }
  if (error.status === 0) {
    return 'Serveur injoignable (vérifiez le backend sur le port 8000).';
  }
  return error.message || `Erreur HTTP ${error.status}`;
}
