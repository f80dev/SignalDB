from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.sql import func as sql_func

from app.config import settings
from app.database import get_db
from app.models import ElementSignaletique, Implantation, Plan, Projet
from app.routers.projets import get_projet_or_404
from app.schemas.implantations import (
    ImplantationAiReport,
    ImplantationAiRequest,
    ImplantationCreate,
    ImplantationDuplicateRequest,
    ImplantationOut,
    ImplantationPage,
    ImplantationUpdate,
)
from app.services import implantation_ai
from app.services.implantation_ai import AiGenerationError

router = APIRouter(tags=["implantations"])

SAFE_RE = re.compile(r"[^A-Za-z0-9_-]+")


def sanitize_code_part(value: str) -> str:
    cleaned = SAFE_RE.sub("-", (value or "").strip()).strip("-")
    return cleaned or "ELT"


def _base_code(reference: str, code_element: str) -> str:
    return f"{sanitize_code_part(reference)}-{sanitize_code_part(code_element)}"[:85]


def next_code(db: Session, projet_id: int, base: str) -> str:
    existing = set(
        db.scalars(
            select(Implantation.code_implantation).where(
                Implantation.projet_id == projet_id,
                Implantation.code_implantation.like(f"{base}-%"),
            )
        ).all()
    )
    suffix = 1
    for code in existing:
        match = re.search(r"-(\d+)$", code)
        if match:
            suffix = max(suffix, int(match.group(1)) + 1)
    while f"{base}-{suffix:03d}" in existing:
        suffix += 1
    return f"{base}-{suffix:03d}"


def get_implantation_or_404(db: Session, implantation_id: int) -> Implantation:
    implantation = db.get(Implantation, implantation_id)
    if implantation is None:
        raise HTTPException(status_code=404, detail="implantation not found")
    return implantation


def to_out(
    implantation: Implantation,
    element: ElementSignaletique | None = None,
    plan: Plan | None = None,
) -> ImplantationOut:
    out = ImplantationOut.model_validate(implantation)
    if element is not None:
        out.code_element = element.code_element
        out.code_support = element.code_support
        out.categorie = element.categorie
        out.titre = element.titre
        out.environnement = element.environnement
        out.mode_pose = element.mode_pose
        out.prix_unitaire_ref_ht = element.prix_unitaire_ref_ht
    if plan is not None:
        out.code_plan = plan.code_plan
        out.plan_intitule = plan.intitule
    return out


@router.get(
    "/projets/{projet_id}/implantations", response_model=ImplantationPage
)
def list_implantations(
    projet_id: int,
    plan_id: int | None = Query(None),
    db: Session = Depends(get_db),
) -> ImplantationPage:
    get_projet_or_404(db, projet_id)
    statement = (
        select(Implantation, ElementSignaletique, Plan)
        .join(ElementSignaletique, ElementSignaletique.id == Implantation.element_id)
        .outerjoin(Plan, Plan.id == Implantation.plan_id)
        .where(Implantation.projet_id == projet_id)
        .order_by(Implantation.code_implantation)
    )
    if plan_id is not None:
        statement = statement.where(Implantation.plan_id == plan_id)
    rows = db.execute(statement).all()
    items = [to_out(implantation, element, plan) for implantation, element, plan in rows]
    return ImplantationPage(items=items, total=len(items))


@router.post(
    "/projets/{projet_id}/implantations",
    response_model=ImplantationOut,
    status_code=status.HTTP_201_CREATED,
)
def create_implantation(
    projet_id: int, payload: ImplantationCreate, db: Session = Depends(get_db)
) -> ImplantationOut:
    projet = get_projet_or_404(db, projet_id)
    element = db.get(ElementSignaletique, payload.element_id)
    if element is None:
        raise HTTPException(status_code=404, detail="element not found")
    plan = None
    if payload.plan_id is not None:
        plan = db.get(Plan, payload.plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail="plan not found")
        if plan.projet_id != projet_id:
            raise HTTPException(
                status_code=422,
                detail="plan does not belong to the project",
            )

    data = payload.model_dump(exclude={"code_implantation"})
    if not data.get("niveau") and plan is not None:
        data["niveau"] = plan.niveau
    explicit_code = (payload.code_implantation or "").strip()
    base = _base_code(projet.reference_affaire, element.code_element)

    implantation: Implantation | None = None
    last_error: IntegrityError | None = None
    for _ in range(5):
        data["code_implantation"] = explicit_code or next_code(
            db, projet_id, base
        )
        implantation = Implantation(projet_id=projet_id, **data)
        db.add(implantation)
        try:
            db.commit()
            last_error = None
            break
        except IntegrityError as exc:
            db.rollback()
            last_error = exc
            if explicit_code:
                raise HTTPException(
                    status_code=409, detail="code_implantation already exists"
                ) from exc
    if implantation is None or last_error is not None:
        raise HTTPException(
            status_code=409, detail="could not allocate a unique code_implantation"
        )
    db.refresh(implantation)
    return to_out(implantation, element, plan)


@router.patch("/implantations/{implantation_id}", response_model=ImplantationOut)
def update_implantation(
    implantation_id: int,
    payload: ImplantationUpdate,
    db: Session = Depends(get_db),
) -> ImplantationOut:
    implantation = get_implantation_or_404(db, implantation_id)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(implantation, key, value)
    if data:
        implantation.updated_at = sql_func.now()
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="code_implantation already exists for this project"
        ) from exc
    db.refresh(implantation)
    element = db.get(ElementSignaletique, implantation.element_id)
    plan = db.get(Plan, implantation.plan_id) if implantation.plan_id else None
    return to_out(implantation, element, plan)


@router.post(
    "/implantations/{implantation_id}/duplicate",
    response_model=ImplantationOut,
    status_code=status.HTTP_201_CREATED,
)
def duplicate_implantation(
    implantation_id: int,
    payload: ImplantationDuplicateRequest,
    db: Session = Depends(get_db),
) -> ImplantationOut:
    source = get_implantation_or_404(db, implantation_id)
    projet = db.get(Projet, source.projet_id)
    element = db.get(ElementSignaletique, source.element_id)
    plan = db.get(Plan, source.plan_id) if source.plan_id else None
    if projet is None or element is None:
        raise HTTPException(status_code=409, detail="source implantation is incomplete")

    if payload.contenu_specifique is not None:
        contenu = payload.contenu_specifique
    elif payload.texte is not None:
        contenu = dict(source.contenu_specifique or {})
        contenu["texte"] = payload.texte
    else:
        contenu = source.contenu_specifique

    data = {
        "projet_id": source.projet_id,
        "element_id": source.element_id,
        "plan_id": source.plan_id,
        "niveau": source.niveau,
        "zone": source.zone,
        "localisation": source.localisation,
        "quantite": payload.quantite if payload.quantite is not None else source.quantite,
        "couleurs_appliquees": source.couleurs_appliquees,
        "contenu_specifique": contenu,
        "cartouche_bat": source.cartouche_bat,
        "hauteur_pose_reelle_mm": source.hauteur_pose_reelle_mm,
        "coord_x": (
            float(source.coord_x) + payload.offset_x
            if source.coord_x is not None
            else None
        ),
        "coord_y": (
            float(source.coord_y) + payload.offset_y
            if source.coord_y is not None
            else None
        ),
        "coord_z": source.coord_z,
        "angle_deg": source.angle_deg,
        "statut": source.statut,
    }
    base = _base_code(projet.reference_affaire, element.code_element)
    explicit = (payload.code_implantation or "").strip()

    duplicate: Implantation | None = None
    for _ in range(5):
        data["code_implantation"] = explicit or next_code(db, source.projet_id, base)
        duplicate = Implantation(**data)
        db.add(duplicate)
        try:
            db.commit()
            break
        except IntegrityError as exc:
            db.rollback()
            duplicate = None
            if explicit:
                raise HTTPException(
                    status_code=409, detail="code_implantation already exists"
                ) from exc
    if duplicate is None:
        raise HTTPException(
            status_code=409, detail="could not allocate a unique code_implantation"
        )
    db.refresh(duplicate)
    return to_out(duplicate, element, plan)


@router.delete(
    "/implantations/{implantation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
)
def delete_implantation(implantation_id: int, db: Session = Depends(get_db)) -> None:
    implantation = get_implantation_or_404(db, implantation_id)
    db.delete(implantation)
    db.commit()


@router.post(
    "/projets/{projet_id}/implantations/generate-ai",
    response_model=ImplantationAiReport,
    status_code=status.HTTP_201_CREATED,
)
def generate_implantations_ai(
    projet_id: int,
    payload: ImplantationAiRequest,
    db: Session = Depends(get_db),
) -> ImplantationAiReport:
    """Génère les implantations d'un plan via DeepSeek (prompt `add_elements.md`)."""
    projet = get_projet_or_404(db, projet_id)
    plan = db.get(Plan, payload.plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="plan not found")
    if plan.projet_id != projet_id:
        raise HTTPException(
            status_code=422, detail="plan does not belong to the project"
        )

    try:
        plan_base64 = implantation_ai.plan_to_base64(plan)
        elements = implantation_ai.load_catalogue(db)
        csv_elements = implantation_ai.build_elements_csv(elements)
        prompt = implantation_ai.build_prompt(
            plan_base64=plan_base64,
            csv_elements=csv_elements,
            type_batiment=projet.type_batiment,
        )
        content = implantation_ai.call_deepseek(
            prompt,
            api_key=settings.deepseek_api_key,
            model=settings.deepseek_model,
        )
        raw_items = implantation_ai.parse_yaml_response(content)
    except AiGenerationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    index = implantation_ai.build_elements_index(elements)
    created: list[Implantation] = []
    skipped: list[str] = []
    warnings: list[str] = []

    for raw in raw_items:
        item = implantation_ai.normalize_item(raw)
        if item is None:
            skipped.append("élément sans référence")
            continue
        element = implantation_ai.match_element(item["reference"], index)
        if element is None:
            skipped.append(
                f"{item['reference']}: élément introuvable dans le catalogue"
            )
            continue
        if item["position_x_pct"] is None or item["position_y_pct"] is None:
            skipped.append(f"{item['reference']}: position manquante")
            continue

        coord_x, coord_y = implantation_ai.percent_to_pixels(
            item["position_x_pct"], item["position_y_pct"], plan
        )
        contenu: dict = {
            "objectif": item["objectif"],
            "justification": item["justification"],
            "position_x_pct": item["position_x_pct"],
            "position_y_pct": item["position_y_pct"],
            "source": "IA",
        }
        base = _base_code(projet.reference_affaire, element.code_element)
        implantation = Implantation(
            projet_id=projet_id,
            element_id=element.id,
            plan_id=plan.id,
            code_implantation=next_code(db, projet_id, base),
            niveau=plan.niveau,
            localisation=item["justification"],
            quantite=1,
            contenu_specifique=contenu,
            hauteur_pose_reelle_mm=item["hauteur_mm"],
            coord_x=coord_x,
            coord_y=coord_y,
            angle_deg=item["orientation_deg"] if item["orientation_deg"] is not None else 0,
            statut=payload.statut,
        )
        db.add(implantation)
        db.flush()
        created.append(implantation)

    db.commit()
    for implantation in created:
        db.refresh(implantation)

    items = [
        to_out(
            implantation,
            db.get(ElementSignaletique, implantation.element_id),
            plan,
        )
        for implantation in created
    ]
    if skipped:
        warnings.append(f"{len(skipped)} élément(s) ignoré(s)")
    return ImplantationAiReport(
        items=items,
        created=len(items),
        skipped=skipped,
        warnings=warnings,
        yaml=content,
    )
