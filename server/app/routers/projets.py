from __future__ import annotations

import shutil

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from app.config import settings
from app.database import get_db
from app.models import Projet
from app.schemas.projets import ProjetCreate, ProjetOut, ProjetUpdate
from app.services.charte import merge_nuancier

router = APIRouter(tags=["projets"])


def get_projet_or_404(db: Session, projet_id: int) -> Projet:
    projet = db.get(Projet, projet_id)
    if projet is None:
        raise HTTPException(status_code=404, detail="projet not found")
    return projet


@router.get("/projets", response_model=list[ProjetOut])
def list_projets(db: Session = Depends(get_db)) -> list[Projet]:
    return list(db.scalars(select(Projet).order_by(Projet.reference_affaire)).all())


@router.get("/projets/{projet_id}", response_model=ProjetOut)
def get_projet(projet_id: int, db: Session = Depends(get_db)) -> Projet:
    return get_projet_or_404(db, projet_id)


@router.post("/projets", response_model=ProjetOut, status_code=status.HTTP_201_CREATED)
def create_projet(payload: ProjetCreate, db: Session = Depends(get_db)) -> Projet:
    # ``mode="json"`` transforme le sous-modèle NuancierCharte en dict
    # sérialisable par la colonne JSONB.
    projet = Projet(**payload.model_dump(mode="json"))
    db.add(projet)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="reference_affaire already exists"
        ) from exc
    db.refresh(projet)
    return projet


@router.put("/projets/{projet_id}", response_model=ProjetOut)
def update_projet(
    projet_id: int, payload: ProjetUpdate, db: Session = Depends(get_db)
) -> Projet:
    projet = get_projet_or_404(db, projet_id)
    data = payload.model_dump(exclude_unset=True, mode="json")
    for key, value in data.items():
        if key == "nuancier_charte":
            # Les clés inconnues d'un nuancier existant (format plat legacy)
            # sont conservées lors de la mise à jour.
            projet.nuancier_charte = (
                None if value is None else merge_nuancier(projet.nuancier_charte, value)
            )
            continue
        setattr(projet, key, value)
    if data:
        projet.updated_at = func.now()
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="reference_affaire already exists"
        ) from exc
    db.refresh(projet)
    return projet


@router.delete("/projets/{projet_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_projet(projet_id: int, db: Session = Depends(get_db)) -> Response:
    projet = get_projet_or_404(db, projet_id)
    db.delete(projet)
    db.commit()

    for sub in ("pdfs", "plans"):
        directory = settings.storage_path / sub / str(projet_id)
        try:
            if directory.exists():
                shutil.rmtree(directory)
        except OSError:
            pass
    return Response(status_code=status.HTTP_204_NO_CONTENT)
