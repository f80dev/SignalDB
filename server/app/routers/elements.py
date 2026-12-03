from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

import yaml

from app.config import settings
from app.database import get_db
from app.models import ElementSignaletique, Implantation
from app.schemas.elements import (
    ElementCreate,
    ElementDuplicateRequest,
    ElementImageAnalysis,
    ElementImportReport,
    ElementOut,
    ElementPage,
    ElementUpdate,
)
from app.services import ai_settings, yaml_service
from app.services.ai_service import build_enricher
from app.services.duplication import build_duplicates
from app.services.element_vision import (
    VisionError,
    VisionNotConfigured,
    analyze_image,
    resolve_provider,
)

router = APIRouter(tags=["elements"])

MAX_YAML_BYTES = settings.max_yaml_mb * 1024 * 1024


def get_element_or_404(db: Session, element_id: int) -> ElementSignaletique:
    element = db.get(ElementSignaletique, element_id)
    if element is None:
        raise HTTPException(status_code=404, detail="element not found")
    return element


def _to_out(element: ElementSignaletique, parent_code: str | None) -> ElementOut:
    out = ElementOut.model_validate(element)
    out.parent_code_element = parent_code
    return out


def _apply_filters(statement, categorie, code_support, environnement, search):
    if categorie:
        statement = statement.where(ElementSignaletique.categorie == categorie)
    if code_support:
        statement = statement.where(ElementSignaletique.code_support == code_support)
    if environnement:
        statement = statement.where(
            ElementSignaletique.environnement == environnement
        )
    if search:
        like = f"%{search.strip()}%"
        statement = statement.where(
            or_(
                ElementSignaletique.code_element.ilike(like),
                ElementSignaletique.titre.ilike(like),
                ElementSignaletique.decoration_standard.ilike(like),
            )
        )
    return statement


@router.get("/elements", response_model=ElementPage)
def list_elements(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    categorie: str | None = None,
    code_support: str | None = None,
    environnement: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
) -> ElementPage:
    parent = aliased(ElementSignaletique)
    statement = (
        select(ElementSignaletique, parent.code_element)
        .outerjoin(parent, ElementSignaletique.parent_element_id == parent.id)
        .order_by(ElementSignaletique.code_element)
    )
    count_statement = select(func.count()).select_from(ElementSignaletique)

    statement = _apply_filters(
        statement, categorie, code_support, environnement, search
    )
    count_statement = _apply_filters(
        count_statement, categorie, code_support, environnement, search
    )

    total = db.scalar(count_statement) or 0
    rows = db.execute(
        statement.offset((page - 1) * page_size).limit(page_size)
    ).all()
    items = [_to_out(element, parent_code) for element, parent_code in rows]
    return ElementPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/elements/categories", response_model=list[str])
def list_element_categories(db: Session = Depends(get_db)) -> list[str]:
    rows = db.scalars(
        select(ElementSignaletique.categorie)
        .where(ElementSignaletique.categorie.is_not(None))
        .distinct()
        .order_by(ElementSignaletique.categorie)
    ).all()
    return [value for value in rows if value]


@router.get("/elements/vision-status")
def vision_status() -> dict[str, object]:
    """Indique si l'analyse d'image est disponible et avec quel fournisseur."""
    provider = resolve_provider()
    return {
        "configured": bool(provider),
        "provider": provider or None,
        "model": (settings.vision_model or None) if provider else None,
    }


@router.get("/elements/{element_id}", response_model=ElementOut)
def get_element(element_id: int, db: Session = Depends(get_db)) -> ElementOut:
    element = get_element_or_404(db, element_id)
    parent_code = None
    if element.parent_element_id:
        parent = db.get(ElementSignaletique, element.parent_element_id)
        parent_code = parent.code_element if parent else None
    return _to_out(element, parent_code)


@router.post(
    "/elements", response_model=ElementOut, status_code=status.HTTP_201_CREATED
)
def create_element(payload: ElementCreate, db: Session = Depends(get_db)) -> ElementOut:
    element = ElementSignaletique(**payload.model_dump())
    db.add(element)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="code_element already exists") from exc
    db.refresh(element)
    return _to_out(element, None)


@router.patch("/elements/{element_id}", response_model=ElementOut)
def update_element(
    element_id: int, payload: ElementUpdate, db: Session = Depends(get_db)
) -> ElementOut:
    element = get_element_or_404(db, element_id)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(element, key, value)
    if data:
        element.updated_at = func.now()
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="code_element already exists") from exc
    db.refresh(element)
    parent_code = None
    if element.parent_element_id:
        parent = db.get(ElementSignaletique, element.parent_element_id)
        parent_code = parent.code_element if parent else None
    return _to_out(element, parent_code)


@router.delete(
    "/elements/{element_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
)
def delete_element(element_id: int, db: Session = Depends(get_db)) -> None:
    element = get_element_or_404(db, element_id)
    referenced = db.scalar(
        select(func.count())
        .select_from(Implantation)
        .where(Implantation.element_id == element_id)
    )
    if referenced:
        raise HTTPException(
            status_code=409, detail="element referenced by implantations"
        )
    db.delete(element)
    db.commit()


@router.post("/elements/analyze-image", response_model=ElementImageAnalysis)
def analyze_element_image(file: UploadFile = File(...)) -> ElementImageAnalysis:
    """Analyse une photo d'élément et renvoie les paramètres à pré-remplir."""
    max_bytes = max(1, settings.max_image_mb) * 1024 * 1024
    content = file.file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"image exceeds maximum size of {settings.max_image_mb} MB",
        )
    try:
        return analyze_image(content, file.content_type or "", config=settings)
    except VisionNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except VisionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/elements/import-yaml", response_model=ElementImportReport)
def import_yaml(
    file: UploadFile = File(...),
    use_ai_enrichment: bool = Form(True),
    db: Session = Depends(get_db),
) -> ElementImportReport:
    filename = (file.filename or "").lower()
    if not (filename.endswith(".yaml") or filename.endswith(".yml")):
        raise HTTPException(status_code=400, detail="only .yaml/.yml files are accepted")

    content = file.file.read()
    if len(content) > MAX_YAML_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"YAML exceeds maximum size of {settings.max_yaml_mb} MB",
        )

    try:
        document = yaml.safe_load(content)
    except yaml.YAMLError as exc:
        raise HTTPException(status_code=400, detail=f"invalid YAML: {exc}") from exc

    rows, errors = yaml_service.build_rows(document)
    warnings: list[str] = []

    ai_config = ai_settings.get_ai_config()
    enricher = build_enricher(ai_config) if use_ai_enrichment else None
    if use_ai_enrichment and enricher is None:
        warnings.append(
            "AI enrichment requested but no provider key is configured; deterministic fallback used"
        )
    elif not use_ai_enrichment:
        warnings.append("AI enrichment disabled by request; deterministic fallback used")

    rows, ai_used, ai_warnings = yaml_service.apply_ai_enrichment(rows, enricher)
    warnings.extend(ai_warnings)
    rows = yaml_service.clean_rows(rows)

    created, updated, upsert_errors, items = yaml_service.upsert_rows(db, rows)
    errors.extend(upsert_errors)
    db.commit()

    return ElementImportReport(
        created=created,
        updated=updated,
        errors=errors,
        items=items,
        ai_used=ai_used,
        warnings=warnings,
    )


@router.post("/elements/{element_id}/duplicate", response_model=list[ElementOut])
def duplicate_element(
    element_id: int,
    payload: ElementDuplicateRequest,
    db: Session = Depends(get_db),
) -> list[ElementOut]:
    source = get_element_or_404(db, element_id)
    try:
        variants = build_duplicates(source, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    codes = [variant["code_element"] for variant in variants]
    conflicts = set(
        db.scalars(
            select(ElementSignaletique.code_element).where(
                ElementSignaletique.code_element.in_(codes)
            )
        ).all()
    )
    if conflicts:
        raise HTTPException(
            status_code=409,
            detail={"message": "code_element already exists", "conflicts": sorted(conflicts)},
        )

    created: list[ElementSignaletique] = []
    try:
        for variant in variants:
            element = ElementSignaletique(**variant)
            db.add(element)
            created.append(element)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="code_element conflict") from exc

    results: list[ElementOut] = []
    for element in created:
        db.refresh(element)
        results.append(_to_out(element, source.code_element))
    return results
