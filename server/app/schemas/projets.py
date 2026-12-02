from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TypeBatiment = Literal["MAIRIE", "HOPITAL", "IMMEUBLE_BUREAUX", "MUSEUM"]


class ProjetBase(BaseModel):
    reference_affaire: str = Field(min_length=1, max_length=80)
    nom: str = Field(min_length=1, max_length=255)
    objet: str | None = None
    adresse: str | None = None
    client_groupe: str | None = None
    client_entite: str | None = None
    maitrise_oeuvre: str | None = None
    type_batiment: TypeBatiment | None = None
    fabricant: dict | None = None
    nuancier_charte: dict | None = None
    metadonnees_dossier: dict | None = None


class ProjetCreate(ProjetBase):
    pass


class ProjetUpdate(BaseModel):
    reference_affaire: str | None = Field(default=None, min_length=1, max_length=80)
    nom: str | None = Field(default=None, min_length=1, max_length=255)
    objet: str | None = None
    adresse: str | None = None
    client_groupe: str | None = None
    client_entite: str | None = None
    maitrise_oeuvre: str | None = None
    type_batiment: TypeBatiment | None = None
    fabricant: dict | None = None
    nuancier_charte: dict | None = None
    metadonnees_dossier: dict | None = None


class ProjetOut(ProjetBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime | None = None
    updated_at: datetime | None = None
