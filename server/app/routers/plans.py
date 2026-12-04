from __future__ import annotations

import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Plan, Projet
from app.routers.projets import get_projet_or_404
from app.schemas.plans import PlanOut, PlanPatch
from app.services import pdf_service

router = APIRouter(tags=["plans"])

MAX_PAGES = settings.max_pdf_pages
MAX_BYTES = settings.max_pdf_mb * 1024 * 1024
CHUNK = 1024 * 1024


def get_plan_or_404(db: Session, plan_id: int) -> Plan:
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="plan not found")
    return plan


def _next_code(existing: set[str], prefix: str) -> str:
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    max_suffix = 0
    for code in existing:
        match = pattern.match(code)
        if match:
            max_suffix = max(max_suffix, int(match.group(1)))
    suffix = max_suffix + 1
    while f"{prefix}{suffix:02d}" in existing:
        suffix += 1
    return f"{prefix}{suffix:02d}"


def _save_upload(upload: UploadFile, destination: Path) -> int:
    total = 0
    first = b""
    upload.file.seek(0)
    with destination.open("wb") as handle:
        while True:
            chunk = upload.file.read(CHUNK)
            if not chunk:
                break
            if not first:
                first = chunk[:5]
            total += len(chunk)
            if total > MAX_BYTES:
                handle.close()
                destination.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=413,
                    detail=f"PDF exceeds maximum size of {settings.max_pdf_mb} MB",
                )
            handle.write(chunk)
    if first != b"%PDF-":
        destination.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="file is not a valid PDF")
    return total


@router.get("/projets/{projet_id}/plans", response_model=list[PlanOut])
def list_plans(projet_id: int, db: Session = Depends(get_db)) -> list[Plan]:
    get_projet_or_404(db, projet_id)
    return list(
        db.scalars(
            select(Plan)
            .where(Plan.projet_id == projet_id)
            .order_by(Plan.code_plan, Plan.indice)
        ).all()
    )


@router.get("/plans/{plan_id}", response_model=PlanOut)
def get_plan(plan_id: int, db: Session = Depends(get_db)) -> Plan:
    return get_plan_or_404(db, plan_id)


@router.post(
    "/projets/{projet_id}/plans/upload-pdf",
    response_model=list[PlanOut],
    status_code=status.HTTP_201_CREATED,
)
def upload_pdf(
    projet_id: int,
    file: UploadFile = File(...),
    prefixe_code: str = Form("PLAN-P"),
    niveau_defaut: str | None = Form(None),
    dpi: int = Form(settings.pdf_render_dpi),
    db: Session = Depends(get_db),
) -> list[Plan]:
    projet = get_projet_or_404(db, projet_id)
    filename = file.filename or ""
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="only .pdf files are accepted")
    dpi = max(72, min(600, int(dpi)))

    file_id = uuid.uuid4().hex
    pdf_dir = settings.storage_path / "pdfs" / str(projet_id)
    plan_dir = settings.storage_path / "plans" / str(projet_id)
    thumb_dir = settings.storage_path / "thumbs" / str(projet_id)
    pdf_dir.mkdir(parents=True, exist_ok=True)
    plan_dir.mkdir(parents=True, exist_ok=True)
    thumb_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = pdf_dir / f"{file_id}.pdf"

    _save_upload(file, pdf_path)

    try:
        page_count = pdf_service.count_pages(pdf_path)
    except Exception as exc:  # noqa: BLE001
        pdf_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"cannot read PDF: {exc}") from exc
    if page_count < 1:
        pdf_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="PDF has no pages")
    if page_count > MAX_PAGES:
        pdf_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=413,
            detail=f"PDF has {page_count} pages, maximum is {MAX_PAGES}",
        )

    try:
        rendered = pdf_service.render_pdf_to_png(
            pdf_path, plan_dir, dpi, file_id, thumb_dir=thumb_dir
        )
    except Exception as exc:  # noqa: BLE001
        pdf_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"PDF rendering failed: {exc}") from exc

    existing_codes = set(
        db.scalars(select(Plan.code_plan).where(Plan.projet_id == projet_id)).all()
    )
    prefixe = (prefixe_code or "PLAN-P").strip() or "PLAN-P"
    stem = Path(filename).stem[:200]

    plans: list[Plan] = []
    try:
        for page in rendered:
            code = _next_code(existing_codes, prefixe)
            existing_codes.add(code)
            niveau = (
                pdf_service.extract_niveau(page.text)
                or (niveau_defaut.strip() if niveau_defaut and niveau_defaut.strip() else None)
                or f"NIVEAU_{page.page}"
            )
            image_name = page.path.name
            plans.append(
                Plan(
                    projet_id=projet.id,
                    code_plan=code,
                    indice="00",
                    niveau=niveau,
                    intitule=f"{stem} - Page {page.page}"[:255],
                    fichier_source=filename[:255],
                    format_fichier="PNG",
                    url_fichier=f"/static/plans/{projet_id}/{image_name}",
                    emprise_cad_svg={
                        "width": page.width,
                        "height": page.height,
                        "dpi": dpi,
                    },
                    est_actif=True,
                )
            )
        db.add_all(plans)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        for plan in plans:
            if plan.url_fichier:
                (settings.storage_path / "plans" / str(projet_id) / Path(plan.url_fichier).name).unlink(
                    missing_ok=True
                )
        pdf_path.unlink(missing_ok=True)
        raise HTTPException(status_code=409, detail="plan code conflict, retry upload") from exc
    except Exception:
        db.rollback()
        raise

    for plan in plans:
        db.refresh(plan)
    return plans


@router.get("/plans/{plan_id}/thumbnail")
def get_plan_thumbnail(plan_id: int, db: Session = Depends(get_db)) -> FileResponse:
    """Serve a small JPEG thumbnail of the plan (generated on demand)."""
    plan = get_plan_or_404(db, plan_id)
    if not plan.url_fichier:
        raise HTTPException(status_code=404, detail="plan has no image")

    source_name = Path(plan.url_fichier).name
    source_path = settings.storage_path / "plans" / str(plan.projet_id) / source_name
    if not source_path.exists():
        raise HTTPException(status_code=404, detail="plan image not found")

    thumb_path = (
        settings.storage_path / "thumbs" / str(plan.projet_id) / f"{source_path.stem}.jpg"
    )
    if not thumb_path.exists():
        try:
            pdf_service.create_thumbnail(source_path, thumb_path)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(
                status_code=500, detail=f"thumbnail generation failed: {exc}"
            ) from exc

    return FileResponse(
        thumb_path,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=604800, immutable"},
    )


@router.patch("/plans/{plan_id}", response_model=PlanOut)
def patch_plan(
    plan_id: int, payload: PlanPatch, db: Session = Depends(get_db)
) -> Plan:
    plan = get_plan_or_404(db, plan_id)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(plan, key, value)
    if data:
        from sqlalchemy.sql import func

        plan.updated_at = func.now()
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="code_plan already exists for this project"
        ) from exc
    db.refresh(plan)
    return plan
