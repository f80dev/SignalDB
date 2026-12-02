from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.sql import func as sql_func

from app.database import get_db
from app.models import ElementSignaletique, Implantation, Plan, Projet
from app.routers.projets import get_projet_or_404
from app.schemas.implantations import (
    ImplantationAiApplyRequest,
    ImplantationAiPrompt,
    ImplantationAiReport,
    ImplantationAiRequest,
    ImplantationCreate,
    ImplantationDuplicateRequest,
    ImplantationOut,
    ImplantationPage,
    ImplantationUpdate,
)
from app.services import ai_settings, implantation_ai
from app.services.implantation_ai import AiGenerationError

router = APIRouter(tags=["implantations"])

SAFE_RE = re.compile(r"[^A-Za-z0-9_-]+")

_FAKE_YAML_RESPONSE = """
```yaml
signaletique:
  - reference: BAT-011
    objectif: "Identification de l'entrée principale du bâtiment (Bâtiment A) - Point de départ de la chaîne d'information"
    position_x: 450
    position_y: 620
    hauteur_mm: 1600
    orientation_deg: 0
    justification: "Implantation en vitrophanie sur la façade de l'entrée principale, visible depuis l'extérieur. Positionnée à 1600mm du sol pour une lecture PMR. Marque le début du parcours de wayfinding et identifie clairement le bâtiment."

  - reference: BAT-030
    objectif: "Identification du service d'accueil et d'orientation générale - Point de décision principal"
    position_x: 520
    position_y: 700
    hauteur_mm: 1100
    orientation_deg: 0
    justification: "Enseigne de service implantée en main courante à l'entrée du hall d'accueil. Positionnée à hauteur de lecture PMR (1100mm) pour être accessible à tous. Permet l'orientation initiale vers les différents services."

  - reference: BAT-035
    objectif: "Identification des admissions - Guidage vers le service d'admission"
    position_x: 680
    position_y: 780
    hauteur_mm: 1500
    orientation_deg: 0
    justification: "Identification murale du service des admissions, positionnée à 1500mm du sol (hauteur PMR). Placée à proximité immédiate de l'entrée du service pour une identification directe depuis la circulation principale."

  - reference: BAT-034
    objectif: "Identification des ascenseurs - Point de décision vertical"
    position_x: 380
    position_y: 850
    hauteur_mm: 1600
    orientation_deg: 0
    justification: "Pictogramme normalisé ISO 7001 pour les ascenseurs, implanté en murale à 1600mm. Positionné à l'entrée de la zone des ascenseurs, visible depuis le hall principal. Équipement prioritaire PMR clairement identifié."

  - reference: BAT-036
    objectif: "Identification des consultations - Guidage vers le pôle consultations"
    position_x: 750
    position_y: 920
    hauteur_mm: 1500
    orientation_deg: 0
    justification: "Identification murale des consultations avec chiffres de 500mm de hauteur pour une lisibilité à distance. Positionnée à l'entrée du secteur consultations, à un point de décision majeur de la circulation."

  - reference: BAT-033
    objectif: "Identification des espaces - Repérage des zones fonctionnelles"
    position_x: 620
    position_y: 1050
    hauteur_mm: 1600
    orientation_deg: 0
    justification: "Identification d'espace implantée en murale à 1600mm (hauteur PMR). Positionnée dans la circulation principale pour permettre le repérage des différentes zones du bâtiment."

  - reference: BAT-037
    objectif: "Identification des salles d'intervention - Repérage des blocs opératoires"
    position_x: 850
    position_y: 1100
    hauteur_mm: 1600
    orientation_deg: 0
    justification: "Identification murale à l'entrée du secteur des salles d'intervention. Positionnée à 1600mm pour une visibilité optimale depuis la circulation. Zone à accès réglementé clairement identifiée."

  - reference: BAT-038
    objectif: "Identification des salles de soins - Repérage des unités de soins"
    position_x: 700
    position_y: 1200
    hauteur_mm: 1600
    orientation_deg: 0
    justification: "Identification murale à l'entrée du secteur des salles de soins. Positionnée à 1600mm dans la circulation principale, en continuité de la chaîne d'information depuis l'accueil."

  - reference: BAT-039
    objectif: "Identification des salles de réunions - Repérage des espaces de travail"
    position_x: 550
    position_y: 1150
    hauteur_mm: 1600
    orientation_deg: 0
    justification: "Identification murale à l'entrée du secteur des salles de réunions. Positionnée à 1600mm, en retrait de la circulation principale pour ne pas créer d'obstacle visuel."

  - reference: BAT-032
    objectif: "Enseignes intérieures - Signalétique directionnelle complémentaire"
    position_x: 480
    position_y: 980
    hauteur_mm: 1600
    orientation_deg: 0
    justification: "Enseigne intérieure murale positionnée à un carrefour de circulation pour renforcer le guidage. Complète la chaîne d'information entre l'accueil et les services. Hauteur 1600mm pour visibilité PMR."

  - reference: BAT-010
    objectif: "Lettres relief auvent - Identification extérieure du bâtiment"
    position_x: 450
    position_y: 580
    hauteur_mm: 450
    orientation_deg: 0
    justification: "Lettres en relief implantées sur l'auvent de l'entrée principale. Identification extérieure du bâtiment visible depuis l'extérieur. Hauteur des lettres 450mm pour une lisibilité à distance."
```
"""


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


def _allowed_element_ids(payload: ImplantationAiRequest) -> set[int] | None:
    if payload.element_ids is None:
        return None
    allowed = set(payload.element_ids)
    if not allowed:
        raise HTTPException(
            status_code=422, detail="aucun élément autorisé pour le placement IA"
        )
    return allowed


def _create_implantations_from_yaml(
    db: Session,
    projet: Projet,
    plan: Plan,
    content: str,
    payload: ImplantationAiRequest,
    allowed_ids: set[int] | None,
) -> ImplantationAiReport:
    """Crée les implantations à partir d'une réponse YAML de l'IA."""
    catalogue = implantation_ai.load_catalogue(db)
    raw_items = implantation_ai.parse_yaml_response(content)

    index = implantation_ai.build_elements_index(catalogue)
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
        if allowed_ids is not None and element.id not in allowed_ids:
            skipped.append(
                f"{item['reference']}: placement IA non autorisé pour cet élément"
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
            projet_id=projet.id,
            element_id=element.id,
            plan_id=plan.id,
            code_implantation=next_code(db, projet.id, base),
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


def _plan_and_project(
    db: Session, projet_id: int, plan_id: int
) -> tuple[Projet, Plan]:
    projet = get_projet_or_404(db, projet_id)
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="plan not found")
    if plan.projet_id != projet_id:
        raise HTTPException(
            status_code=422, detail="plan does not belong to the project"
        )
    return projet, plan


def _csv_for_request(
    db: Session, allowed_ids: set[int] | None
) -> str:
    catalogue = implantation_ai.load_catalogue(db)
    if allowed_ids is None:
        elements = catalogue
    else:
        elements = [element for element in catalogue if element.id in allowed_ids]
    return implantation_ai.build_elements_csv(elements)


@router.post(
    "/projets/{projet_id}/implantations/generate-ai",
    response_model=ImplantationAiReport,
    status_code=status.HTTP_201_CREATED,
)
def generate_implantations_ai(
    projet_id: int,
    payload: ImplantationAiRequest,
    db: Session = Depends(get_db),
    fake: bool = Query(False),
) -> ImplantationAiReport:
    """Génère les implantations d'un plan via le fournisseur IA configuré."""
    config = ai_settings.get_ai_config()
    if config.ai_provider == "manual" and not fake:
        raise HTTPException(
            status_code=409,
            detail=(
                "le mode manuel est actif : copiez le prompt puis collez la réponse "
                "via /implantations/ai-prompt et /implantations/ai-apply"
            ),
        )

    projet, plan = _plan_and_project(db, projet_id, payload.plan_id)
    allowed_ids = _allowed_element_ids(payload)

    try:
        plan_base64 = implantation_ai.plan_to_base64(plan)
        csv_elements = _csv_for_request(db, allowed_ids)
        if fake:
            content = _FAKE_YAML_RESPONSE
        elif config.ai_provider == "claude":
            prompt = implantation_ai.build_prompt_without_image(
                csv_elements=csv_elements,
                type_batiment=projet.type_batiment,
                image_mention="(image du plan jointe au message)",
            )
            content = implantation_ai.call_claude(
                prompt,
                api_key=config.anthropic_api_key,
                model=config.anthropic_model,
                plan_base64=plan_base64,
            )
        else:
            prompt = implantation_ai.build_prompt(
                plan_base64=plan_base64,
                csv_elements=csv_elements,
                type_batiment=projet.type_batiment,
            )
            content = implantation_ai.call_deepseek(
                prompt,
                api_key=config.deepseek_api_key,
                model=config.deepseek_model,
            )
    except AiGenerationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    try:
        return _create_implantations_from_yaml(
            db, projet, plan, content, payload, allowed_ids
        )
    except AiGenerationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post(
    "/projets/{projet_id}/implantations/ai-prompt",
    response_model=ImplantationAiPrompt,
)
def build_ai_prompt(
    projet_id: int,
    payload: ImplantationAiRequest,
    db: Session = Depends(get_db),
) -> ImplantationAiPrompt:
    """Retourne le prompt à copier dans le presse-papier (mode manuel)."""
    projet, plan = _plan_and_project(db, projet_id, payload.plan_id)
    allowed_ids = _allowed_element_ids(payload)
    csv_elements = _csv_for_request(db, allowed_ids)
    prompt = implantation_ai.build_prompt_without_image(
        csv_elements=csv_elements,
        type_batiment=projet.type_batiment,
        image_mention=(
            "L'image du plan est fournie séparément (fichier du plan : "
            f"{plan.url_fichier or 'non disponible'})."
        ),
    )
    return ImplantationAiPrompt(
        prompt=prompt,
        plan_url=plan.url_fichier,
        plan_code=plan.code_plan,
    )


@router.post(
    "/projets/{projet_id}/implantations/ai-apply",
    response_model=ImplantationAiReport,
    status_code=status.HTTP_201_CREATED,
)
def apply_ai_response(
    projet_id: int,
    payload: ImplantationAiApplyRequest,
    db: Session = Depends(get_db),
) -> ImplantationAiReport:
    """Applique une réponse YAML collée manuellement (mode manuel)."""
    projet, plan = _plan_and_project(db, projet_id, payload.plan_id)
    allowed_ids = _allowed_element_ids(payload)
    content = (payload.yaml or "").strip()
    if not content:
        raise HTTPException(status_code=422, detail="réponse YAML vide")
    try:
        return _create_implantations_from_yaml(
            db, projet, plan, content, payload, allowed_ids
        )
    except AiGenerationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
