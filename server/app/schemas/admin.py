from __future__ import annotations

from pydantic import BaseModel


class DatabaseInfo(BaseModel):
    engine: str
    host: str
    port: int | None
    database: str | None
    user: str | None
    url: str
    api_base_url: str
    health_url: str
    backup_url: str
    tables: dict[str, int]


class RestoreResult(BaseModel):
    status: str
    restored_tables: dict[str, int]
