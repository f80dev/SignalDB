from __future__ import annotations

import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased, defer

import yaml

from app.config import settings
from app.database import get_db
from app.models import ElementSignaletique, Implantation, Projet
from app.schemas.elements import (
    ElementCreate,
    ElementDocumentImportError,
    ElementDocumentImportReport,
    ElementDuplicateRequest,
    ElementImageAnalysis,
    ElementImportReport,
    ElementModele3D,
    ElementModele3DApply,
    ElementModele3DPrompt,
    ElementOut,
    ElementPage,
    ElementUpdate,
)
from app.services import ai_settings, yaml_service
from app.services.ai_service import build_enricher
from app.services.duplication import build_duplicates
from app.services.document_ai import (
    DocumentAnalysisError,
    analyze_document,
    build_prompt,
    extract_pdf_text,
)
from app.services.element_vision import (
    VisionError,
    VisionNotConfigured,
    analyze_image,
    normalize_analysis,
    resolve_provider,
)
from app.services.modele_3d import (
    Modele3DError,
    build_prompt as build_modele_3d_prompt,
    generate_modele_3d,
    modele_3d_from_response,
)

router = APIRouter(tags=["elements"])

MAX_YAML_BYTES = settings.max_yaml_mb * 1024 * 1024
MAX_OBJ_BYTES = 4 * 1024 * 1024
MAX_DOCUMENTS_PER_IMPORT = 20


def get_element_or_404(db: Session, element_id: int) -> ElementSignaletique:
    element = db.get(ElementSignaletique, element_id)
    if element is None:
        raise HTTPException(status_code=404, detail="element not found")
    return element


def check_projet(db: Session, projet_id: int | None) -> int | None:
    """Vérifie qu'un projet existe avant de rattacher un élément à celui-ci."""
    if projet_id is None:
        return None
    if db.get(Projet, projet_id) is None:
        raise HTTPException(status_code=404, detail="projet not found")
    return projet_id


def _parent_code(db: Session, element: ElementSignaletique) -> str | None:
    """Code du parent de l'élément (None s'il n'en a pas)."""
    if not element.parent_element_id:
        return None
    parent = db.get(ElementSignaletique, element.parent_element_id)
    return parent.code_element if parent else None


def _provider_status(
    config: ai_settings.AiConfig, *, allow_manual: bool
) -> dict[str, object]:
    """Décrit la disponibilité du fournisseur IA configuré.

    Le mode « copier / coller » (`manual`) n'est disponible que si `allow_manual`
    est vrai : il n'a pas besoin de clé API mais n'a de sens que là où l'IA peut
    être interrogée manuellement.
    """
    provider = (config.ai_provider or "").strip().lower()
    if provider == "deepseek":
        configured = bool(config.deepseek_api_key.strip())
        model = config.deepseek_model
    elif provider == "claude":
        configured = bool(config.anthropic_api_key.strip())
        model = config.anthropic_model
    elif provider == "manual" and allow_manual:
        configured = True
        model = ""
    else:
        configured = False
        model = ""
    return {
        "configured": configured,
        "provider": provider or None,
        "model": model if configured and model else None,
    }


def _to_out(
    element: ElementSignaletique,
    parent_code: str | None,
    has_modele_3d: bool | None = None,
) -> ElementOut:
    out = ElementOut.model_validate(element)
    out.parent_code_element = parent_code
    if has_modele_3d is None:
        has_modele_3d = bool(element.modele_3d_obj)
    out.has_modele_3d = has_modele_3d
    return out


def _apply_filters(statement, categorie, code_support, environnement, search, projet_id):
    if categorie:
        statement = statement.where(ElementSignaletique.categorie == categorie)
    if code_support:
        statement = statement.where(ElementSignaletique.code_support == code_support)
    if environnement:
        statement = statement.where(
            ElementSignaletique.environnement == environnement
        )
    if projet_id is not None:
        statement = statement.where(ElementSignaletique.projet_id == projet_id)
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
    projet_id: int | None = None,
    db: Session = Depends(get_db),
) -> ElementPage:
    parent = aliased(ElementSignaletique)
    # Le maillage OBJ est volumineux : on ne le charge pas dans les listes,
    # seule la présence du modèle est exposée.
    statement = (
        select(
            ElementSignaletique,
            parent.code_element,
            ElementSignaletique.modele_3d_obj.is_not(None).label("has_3d"),
        )
        .outerjoin(parent, ElementSignaletique.parent_element_id == parent.id)
        .options(defer(ElementSignaletique.modele_3d_obj))
        .order_by(ElementSignaletique.code_element)
    )
    count_statement = select(func.count()).select_from(ElementSignaletique)

    statement = _apply_filters(
        statement, categorie, code_support, environnement, search, projet_id
    )
    count_statement = _apply_filters(
        count_statement, categorie, code_support, environnement, search, projet_id
    )

    total = db.scalar(count_statement) or 0
    rows = db.execute(
        statement.offset((page - 1) * page_size).limit(page_size)
    ).all()
    items = [
        _to_out(element, parent_code, bool(has_3d))
        for element, parent_code, has_3d in rows
    ]
    return ElementPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/elements/categories", response_model=list[str])
def list_element_categories(
    projet_id: int | None = None,
    db: Session = Depends(get_db),
) -> list[str]:
    statement = (
        select(ElementSignaletique.categorie)
        .where(ElementSignaletique.categorie.is_not(None))
        .distinct()
        .order_by(ElementSignaletique.categorie)
    )
    if projet_id is not None:
        statement = statement.where(ElementSignaletique.projet_id == projet_id)
    rows = db.scalars(statement).all()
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


@router.get("/elements/document-status")
def document_status() -> dict[str, object]:
    """Indique si l'analyse de document PDF est disponible et avec quel fournisseur."""
    return _provider_status(ai_settings.get_ai_config(), allow_manual=False)


@router.get("/elements/modele-3d-status")
def modele_3d_status() -> dict[str, object]:
    """Indique comment la génération 3D est disponible.

    Le mode « copier / coller » (`manual`) est considéré comme disponible : le
    client affiche alors le prompt `gen_3d.md` dans la boîte de dialogue dédiée.
    """
    return _provider_status(ai_settings.get_ai_config(), allow_manual=True)


@router.get("/elements/{element_id}", response_model=ElementOut)
def get_element(element_id: int, db: Session = Depends(get_db)) -> ElementOut:
    element = get_element_or_404(db, element_id)
    return _to_out(element, _parent_code(db, element))


@router.post(
    "/elements", response_model=ElementOut, status_code=status.HTTP_201_CREATED
)
def create_element(payload: ElementCreate, db: Session = Depends(get_db)) -> ElementOut:
    check_projet(db, payload.projet_id)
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
    if "projet_id" in data:
        check_projet(db, data["projet_id"])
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
    return _to_out(element, _parent_code(db, element))


@router.delete(
    "/elements/{element_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
)
def delete_element(
    element_id: int,
    force: bool = Query(
        False, description="Supprime également les implantations qui référencent l'élément"
    ),
    db: Session = Depends(get_db),
) -> None:
    element = get_element_or_404(db, element_id)
    referencing = db.execute(
        select(Implantation.id, Implantation.code_implantation)
        .where(Implantation.element_id == element_id)
    ).all()
    if referencing and not force:
        raise HTTPException(
            status_code=409,
            detail={
                "message": (
                    f"Élément référencé par {len(referencing)} implantation(s) : "
                    "supprimez-les ou confirmez la suppression forcee."
                ),
                "conflicts": [code for _, code in referencing],
            },
        )
    for implantation_id, _code in referencing:
        implantation = db.get(Implantation, implantation_id)
        if implantation is not None:
            db.delete(implantation)
    # Les implantations doivent partir avant l'élément (FK RESTRICT).
    db.flush()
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


@router.post("/elements/analyze-document", response_model=ElementImageAnalysis)
def analyze_element_document(file: UploadFile = File(...)) -> ElementImageAnalysis:
    """Analyse un document PDF et renvoie les paramètres à pré-remplir.

    Contrairement à `/elements/import-document`, aucun élément n'est créé : le
    client renvoie les champs extraits dans le formulaire d'édition.
    """
    content, filename = _read_pdf(file)
    try:
        return analyze_document(
            content, filename, max_pages=max(1, settings.max_pdf_pages)
        )
    except DocumentAnalysisError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _slug_code(value: str) -> str:
    """Normalise un libellé en code d'élément (majuscules, sans accent)."""
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", value or "").strip("_").upper()
    return cleaned[:60] or "ELEMENT"


def _unique_code(db: Session, code: str) -> str:
    """Renvoie un `code_element` libre dans le catalogue."""
    candidate = code
    index = 2
    while db.scalar(
        select(func.count())
        .select_from(ElementSignaletique)
        .where(ElementSignaletique.code_element == candidate)
    ):
        suffix = f"_{index}"
        candidate = f"{code[: 60 - len(suffix)]}{suffix}"
        index += 1
    return candidate


def _read_pdf(file: UploadFile) -> tuple[bytes, str]:
    """Valide un envoi PDF et renvoie son contenu et son nom de fichier."""
    filename = (file.filename or "").strip()
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="only .pdf files are accepted")

    max_bytes = max(1, settings.max_pdf_mb) * 1024 * 1024
    content = file.file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"PDF exceeds maximum size of {settings.max_pdf_mb} MB",
        )
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="invalid PDF file")
    return content, filename


def _create_element_from_analysis(
    db: Session,
    analysis: ElementImageAnalysis,
    fallback_name: str,
    projet_id: int | None = None,
) -> ElementOut:
    """Crée un élément à partir des paramètres extraits d'un document."""
    stem = Path(fallback_name).stem or "document"
    code_element = _unique_code(db, _slug_code(analysis.code_element or stem))
    titre = (analysis.titre or stem).strip()[:255] or stem[:255]
    categorie = (analysis.categorie or "Signalétique").strip()[:120] or "Signalétique"

    element = ElementSignaletique(
        code_element=code_element,
        projet_id=check_projet(db, projet_id),
        code_support=analysis.code_support,
        categorie=categorie,
        titre=titre,
        support_materiau=analysis.support_materiau,
        decoration_standard=analysis.decoration_standard,
        typographie_standard=analysis.typographie_standard,
        fixation_standard=analysis.fixation_standard,
        description_support=analysis.description_support,
        couleurs_ref=[
            couleur.model_dump(exclude_none=True) for couleur in analysis.couleurs_ref
        ],
        images_ref=[
            image.model_dump(exclude_none=True) for image in analysis.images_ref
        ],
        environnement=analysis.environnement,
        mode_pose=analysis.mode_pose,
        nombre_faces=analysis.nombre_faces,
        hauteur_pose_pmr_mm=analysis.hauteur_pose_pmr_mm,
        dimensions_mm=analysis.dimensions_mm,
        est_modulable=analysis.est_modulable,
    )
    db.add(element)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="code_element already exists") from exc
    db.refresh(element)
    return _to_out(element, None)


@router.post("/elements/document-prompt")
def document_prompt(file: UploadFile = File(...)) -> dict[str, str]:
    """Rend le prompt `analyse_element.md` pour un document PDF.

    Utilisé en mode « copier / coller » : le client affiche ce prompt, puis
    renvoie la réponse de l'IA sous forme de fichier YAML.
    """
    content, filename = _read_pdf(file)
    try:
        text = extract_pdf_text(content, max_pages=max(1, settings.max_pdf_pages))
        prompt = build_prompt(document_text=text, document_name=filename)
    except DocumentAnalysisError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"prompt": prompt, "document_name": filename}


def _read_analysis_yaml(file: UploadFile) -> ElementImageAnalysis:
    """Lit une réponse YAML/JSON de l'IA et la normalise en analyse d'élément."""
    filename = (file.filename or "").strip()
    if not filename.lower().endswith((".yaml", ".yml", ".json")):
        raise HTTPException(
            status_code=400, detail="only .yaml/.yml/.json files are accepted"
        )

    content = file.file.read(MAX_YAML_BYTES + 1)
    if len(content) > MAX_YAML_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"YAML exceeds maximum size of {settings.max_yaml_mb} MB",
        )

    try:
        text = content.decode("utf-8").strip()
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="invalid YAML file") from exc
    # Les modèles encadrent souvent leur réponse d'un bloc markdown.
    text = re.sub(r"^```(?:json|yaml|yml)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    try:
        document = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise HTTPException(status_code=400, detail=f"invalid YAML: {exc}") from exc

    try:
        data = normalize_analysis(document)
    except VisionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return ElementImageAnalysis(**data)


@router.post("/elements/parse-analysis-yaml", response_model=ElementImageAnalysis)
def parse_analysis_yaml(file: UploadFile = File(...)) -> ElementImageAnalysis:
    """Normalise une réponse YAML/JSON de l'IA sans créer d'élément.

    Utilisé en mode « copier / coller » depuis l'éditeur d'élément : les
    paramètres extraits pré-remplissent le formulaire.
    """
    return _read_analysis_yaml(file)


@router.post(
    "/elements/import-analysis-yaml",
    response_model=ElementOut,
    status_code=status.HTTP_201_CREATED,
)
def import_analysis_yaml(
    file: UploadFile = File(...),
    projet_id: int | None = Form(None),
    db: Session = Depends(get_db),
) -> ElementOut:
    """Crée un élément depuis la réponse YAML/JSON de l'IA (mode manuel).

    Le fichier contient l'objet décrit par `analyse_element.md` ; JSON est
    accepté car il s'agit d'un sous-ensemble de YAML.
    """
    analysis = _read_analysis_yaml(file)
    return _create_element_from_analysis(
        db, analysis, (file.filename or "").strip(), projet_id
    )


@router.post("/elements/import-document", response_model=ElementOut, status_code=status.HTTP_201_CREATED)
def import_document(
    file: UploadFile = File(...),
    projet_id: int | None = Form(None),
    db: Session = Depends(get_db),
) -> ElementOut:
    """Analyse un document PDF et crée l'élément de signalétique correspondant.

    Le document est analysé par l'IA (prompt `app/analyse_element.md`) ; les
    paramètres extraits servent à créer l'élément, que le client ouvre ensuite
    immédiatement en mode édition.
    """
    content, filename = _read_pdf(file)
    try:
        analysis = analyze_document(
            content, filename, max_pages=max(1, settings.max_pdf_pages)
        )
    except DocumentAnalysisError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return _create_element_from_analysis(db, analysis, filename, projet_id)


@router.post(
    "/elements/import-documents",
    response_model=ElementDocumentImportReport,
    status_code=status.HTTP_201_CREATED,
)
def import_documents(
    files: list[UploadFile] = File(...),
    projet_id: int | None = Form(None),
    db: Session = Depends(get_db),
) -> ElementDocumentImportReport:
    """Analyse plusieurs documents PDF et crée un élément par document.

    Les documents sont traités successivement : une erreur sur un document
    n'interrompt pas les suivants. Le rapport liste les éléments créés et les
    erreurs rencontrées, avec le nom du fichier concerné.
    """
    if not files:
        raise HTTPException(status_code=400, detail="no file provided")
    if len(files) > MAX_DOCUMENTS_PER_IMPORT:
        raise HTTPException(
            status_code=400,
            detail=f"at most {MAX_DOCUMENTS_PER_IMPORT} documents can be imported at once",
        )

    created: list[ElementOut] = []
    errors: list[ElementDocumentImportError] = []
    for file in files:
        filename = (file.filename or "").strip()
        try:
            content, filename = _read_pdf(file)
            analysis = analyze_document(
                content, filename, max_pages=max(1, settings.max_pdf_pages)
            )
            created.append(
                _create_element_from_analysis(db, analysis, filename, projet_id)
            )
        except HTTPException as exc:
            db.rollback()
            errors.append(
                ElementDocumentImportError(
                    filename=filename or "document.pdf", detail=str(exc.detail)
                )
            )
        except DocumentAnalysisError as exc:
            db.rollback()
            errors.append(
                ElementDocumentImportError(
                    filename=filename or "document.pdf", detail=str(exc)
                )
            )

    return ElementDocumentImportReport(created=created, errors=errors)


@router.post("/elements/import-yaml", response_model=ElementImportReport)
def import_yaml(
    file: UploadFile = File(...),
    use_ai_enrichment: bool = Form(True),
    projet_id: int | None = Form(None),
    db: Session = Depends(get_db),
) -> ElementImportReport:
    filename = (file.filename or "").lower()
    if not (
        filename.endswith(".yaml")
        or filename.endswith(".yml")
        or filename.endswith(".json")
    ):
        raise HTTPException(
            status_code=400, detail="only .yaml/.yml/.json files are accepted"
        )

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
    projet_id = check_projet(db, projet_id)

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

    created, updated, upsert_errors, items = yaml_service.upsert_rows(
        db, rows, projet_id
    )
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


def _modele_3d_out(element: ElementSignaletique) -> ElementModele3D:
    """Construit la réponse 3D d'un élément à partir de ses colonnes."""
    return ElementModele3D(
        element_id=element.id,
        obj=element.modele_3d_obj or "",
        palette=dict(element.modele_3d_palette or {}),
        meta=dict(element.modele_3d_meta or {}),
    )


@router.get("/elements/{element_id}/modele-3d", response_model=ElementModele3D)
def get_element_modele_3d(
    element_id: int, db: Session = Depends(get_db)
) -> ElementModele3D:
    """Renvoie la représentation 3D (OBJ) enregistrée pour l'élément."""
    element = get_element_or_404(db, element_id)
    if not element.modele_3d_obj:
        raise HTTPException(status_code=404, detail="no 3D model for this element")
    return _modele_3d_out(element)


def _persist_modele_3d(
    db: Session, element: ElementSignaletique, result: dict
) -> ElementModele3D:
    """Enregistre une représentation 3D générée et la renvoie au client."""
    element.modele_3d_obj = result["obj"]
    element.modele_3d_palette = result["palette"]
    element.modele_3d_meta = {
        "provider": result.get("provider"),
        "model": result.get("model"),
        "notes": result.get("notes") or [],
        "pieces": [
            {
                "nom": part["nom"],
                "couleur": part["couleur"],
                "largeur_mm": part["largeur_mm"],
                "hauteur_mm": part["hauteur_mm"],
                "profondeur_mm": part["profondeur_mm"],
            }
            for part in result.get("parts") or []
        ],
    }
    element.updated_at = func.now()
    db.commit()
    db.refresh(element)
    return _modele_3d_out(element)


@router.post("/elements/{element_id}/modele-3d", response_model=ElementModele3D)
def generate_element_modele_3d(
    element_id: int, db: Session = Depends(get_db)
) -> ElementModele3D:
    """Génère la représentation 3D de l'élément avec l'IA et l'enregistre."""
    element = get_element_or_404(db, element_id)
    try:
        result = generate_modele_3d(element)
    except Modele3DError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return _persist_modele_3d(db, element, result)


@router.get(
    "/elements/{element_id}/modele-3d/prompt",
    response_model=ElementModele3DPrompt,
)
def get_element_modele_3d_prompt(
    element_id: int, db: Session = Depends(get_db)
) -> ElementModele3DPrompt:
    """Renvoie le prompt `gen_3d.md` à copier (mode « copier / coller »)."""
    element = get_element_or_404(db, element_id)
    try:
        prompt = build_modele_3d_prompt(element)
    except Modele3DError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return ElementModele3DPrompt(prompt=prompt)


@router.post(
    "/elements/{element_id}/modele-3d/apply",
    response_model=ElementModele3D,
)
def apply_element_modele_3d(
    element_id: int,
    payload: ElementModele3DApply,
    db: Session = Depends(get_db),
) -> ElementModele3D:
    """Convertit une réponse IA collée manuellement et l'enregistre.

    La réponse est la maquette JSON décrite par `gen_3d.md` ; elle est
    normalisée puis convertie en OBJ avant d'être attachée à l'élément.
    """
    element = get_element_or_404(db, element_id)
    content = (payload.response or "").strip()
    if not content:
        raise HTTPException(status_code=422, detail="réponse IA vide")
    try:
        result = modele_3d_from_response(element, content)
    except Modele3DError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _persist_modele_3d(db, element, result)


@router.post("/elements/{element_id}/modele-3d/upload", response_model=ElementModele3D)
def upload_element_modele_3d(
    element_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> ElementModele3D:
    """Remplace la représentation 3D par un fichier OBJ fourni manuellement."""
    element = get_element_or_404(db, element_id)
    filename = (file.filename or "").strip()
    if not filename.lower().endswith(".obj"):
        raise HTTPException(status_code=400, detail="only .obj files are accepted")

    content = file.file.read(MAX_OBJ_BYTES + 1)
    if len(content) > MAX_OBJ_BYTES:
        raise HTTPException(status_code=413, detail="OBJ file is too large")
    try:
        obj = content.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="invalid OBJ file") from exc
    if "v " not in obj or "f " not in obj:
        raise HTTPException(status_code=422, detail="OBJ file without vertices or faces")

    element.modele_3d_obj = obj
    element.modele_3d_palette = {
        "modele_3d_ref": element.modele_3d_ref or "",
    }
    element.modele_3d_meta = {
        "source": "upload",
        "filename": filename[:255],
        "provider": None,
        "model": None,
        "notes": [],
    }
    element.updated_at = func.now()
    db.commit()
    db.refresh(element)

    return _modele_3d_out(element)


@router.delete(
    "/elements/{element_id}/modele-3d",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
)
def delete_element_modele_3d(
    element_id: int, db: Session = Depends(get_db)
) -> None:
    """Supprime la représentation 3D de l'élément."""
    element = get_element_or_404(db, element_id)
    element.modele_3d_obj = None
    element.modele_3d_palette = {}
    element.modele_3d_meta = {}
    element.updated_at = func.now()
    db.commit()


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
