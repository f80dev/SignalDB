import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable, map } from 'rxjs';
import { DatabaseInfo, RestoreResult } from '../models';

@Injectable({ providedIn: 'root' })
export class AdminService {
  private readonly http = inject(HttpClient);
  private readonly base = '/api/admin';

  getDatabaseInfo(): Observable<DatabaseInfo> {
    return this.http.get<DatabaseInfo>(`${this.base}/database`);
  }

  downloadBackup(): Observable<void> {
    return this.http
      .get(`${this.base}/backup`, { responseType: 'blob' })
      .pipe(
        map((blob) => {
          this.saveBlob(blob, `signaldb_backup_${this.timestamp()}.zip`);
        }),
      );
  }

  restore(file: File): Observable<RestoreResult> {
    const form = new FormData();
    form.append('file', file, file.name);
    return this.http.post<RestoreResult>(`${this.base}/restore`, form);
  }

  private timestamp(): string {
    const now = new Date();
    const pad = (value: number) => value.toString().padStart(2, '0');
    return (
      `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}` +
      `_${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}`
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
