from __future__ import annotations

from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.routers import admin, elements, exports, implantations, plans, projets
from app.routers import settings as settings_router

TABLES = ("projets", "plans", "elements_signaletique", "implantations")
VIEWS = (
    "v_implantations_detail",
    "v_synthese_quantitatif_projet",
    "v_synthese_par_plan",
)


class CachedStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope):  # type: ignore[override]
        response = await super().get_response(path, scope)
        if response.status_code < 400:
            response.headers.setdefault("Cache-Control", "public, max-age=86400")
        return response


settings.ensure_storage()

app = FastAPI(
    title="SignalDB API",
    version="1.0.0",
    description="Gestion de projets signalétiques, plans, catalogue et implantations.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount(
    "/static",
    CachedStaticFiles(directory=str(settings.storage_path)),
    name="static",
)

for module in (projets, plans, elements, implantations, exports, settings_router, admin):
    app.include_router(module.router, prefix="/api")


@app.get("/api/health")
def health(db: Session = Depends(get_db)) -> dict:
    database_ok = True
    detail: str | None = None
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        database_ok = False
        detail = str(exc)

    def exists(name: str) -> bool:
        try:
            return db.scalar(text("SELECT to_regclass(:name)"), {"name": f"public.{name}"}) is not None
        except SQLAlchemyError:
            return False

    tables = {name: exists(name) for name in TABLES}
    views = {name: exists(name) for name in VIEWS}
    schema_ok = all(tables.values()) and all(views.values())
    return {
        "status": "ok" if database_ok and schema_ok else "degraded",
        "database": database_ok,
        "detail": detail,
        "tables": tables,
        "views": views,
    }
