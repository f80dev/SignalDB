import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { MatSnackBar } from '@angular/material/snack-bar';
import { catchError, throwError } from 'rxjs';

function messageFor(error: HttpErrorResponse): string {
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

export const errorInterceptor: HttpInterceptorFn = (request, next) => {
  const snackBar = inject(MatSnackBar);
  return next(request).pipe(
    catchError((error: HttpErrorResponse) => {
      snackBar.open(messageFor(error), 'Fermer', {
        duration: 6000,
        panelClass: 'error-snackbar',
      });
      return throwError(() => error);
    }),
  );
};
