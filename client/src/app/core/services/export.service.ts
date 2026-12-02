import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable, map } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ExportService {
  private readonly http = inject(HttpClient);

  download(projetId: number, reference: string): Observable<void> {
    return this.http
      .get(`/api/projets/${projetId}/export-excel`, { responseType: 'blob' })
      .pipe(
        map((blob) => {
          this.saveBlob(blob, `export_signaletique_${reference}.xlsx`);
        }),
      );
  }

  downloadPlanSvg(planId: number, codePlan: string): Observable<void> {
    return this.http
      .get(`/api/plans/${planId}/export-svg`, { responseType: 'blob' })
      .pipe(
        map((blob) => {
          this.saveBlob(blob, `${codePlan}_implantations.svg`);
        }),
      );
  }

  private saveBlob(blob: Blob, filename: string): void {
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    anchor.click();
    URL.revokeObjectURL(url);
  }
}
