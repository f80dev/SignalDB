import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { MatSnackBar } from '@angular/material/snack-bar';
import { catchError, throwError } from 'rxjs';
import { errorMessage } from '../utils/http-error';

export const errorInterceptor: HttpInterceptorFn = (request, next) => {
  const snackBar = inject(MatSnackBar);
  return next(request).pipe(
    catchError((error: HttpErrorResponse) => {
      snackBar.open(errorMessage(error), 'Fermer', {
        duration: 6000,
        panelClass: 'error-snackbar',
      });
      return throwError(() => error);
    }),
  );
};
