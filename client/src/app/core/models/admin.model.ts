export interface DatabaseInfo {
  engine: string;
  host: string;
  port: number | null;
  database: string | null;
  user: string | null;
  url: string;
  api_base_url: string;
  health_url: string;
  backup_url: string;
  tables: Record<string, number>;
}

export interface RestoreResult {
  status: string;
  restored_tables: Record<string, number>;
}
