from __future__ import annotations

import io
from datetime import datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, get_db
from app.schemas.admin import DatabaseInfo, RestoreResult
from app.services.backup_service import BackupError, create_backup, restore_backup

router = APIRouter(tags=["admin"])

ZIP_MIME = "application/zip"
MAX_BACKUP_MB = 200


def _database_info(db: Session) -> DatabaseInfo:
    url = make_url(settings.database_uri)
    counts: dict[str, int] = {}
    for table in Base.metadata.sorted_tables:
        counts[table.name] = int(
            db.execute(select(func.count()).select_from(table)).scalar() or 0
        )

    base = settings.api_base_url.rstrip("/")
    return DatabaseInfo(
        engine=url.get_backend_name(),
        host=url.host or "",
        port=url.port,
        database=url.database,
        user=url.username,
        url=url.render_as_string(hide_password=True),
        api_base_url=f"{base}/api",
        health_url=f"{base}/api/health",
        backup_url=f"{base}/api/admin/backup",
        tables=counts,
    )


@router.get("/admin/database", response_model=DatabaseInfo)
def read_database_info(db: Session = Depends(get_db)) -> DatabaseInfo:
    """Retourne le chemin d'accès à la base de données et l'état des tables."""
    return _database_info(db)


@router.get("/admin/backup")
def download_backup(db: Session = Depends(get_db)) -> StreamingResponse:
    """Déclenche un backup de la base et le renvoie sous forme d'archive ZIP."""
    try:
        archive = create_backup(db)
    except Exception as exc:  # pragma: no cover - dépend de la connectivité
        raise HTTPException(status_code=500, detail=f"Backup impossible : {exc}") from exc

    filename = f"signaldb_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
    headers = {
        "Content-Disposition": (
            f"attachment; filename=\"{filename}\"; "
            f"filename*=UTF-8''{quote(filename)}"
        )
    }
    return StreamingResponse(
        io.BytesIO(archive), media_type=ZIP_MIME, headers=headers
    )


@router.post("/admin/restore", response_model=RestoreResult)
async def restore_database(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> RestoreResult:
    """Recharge la base à partir d'une archive ZIP de sauvegarde."""
    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Le fichier doit être une archive ZIP.")

    content = await file.read()
    if len(content) > MAX_BACKUP_MB * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"Archive trop volumineuse (maximum {MAX_BACKUP_MB} Mo).",
        )
    if not content:
        raise HTTPException(status_code=400, detail="Archive vide.")

    try:
        restored = restore_backup(db, content)
    except BackupError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500, detail=f"Restauration impossible : {exc}"
        ) from exc

    return RestoreResult(status="ok", restored_tables=restored)
