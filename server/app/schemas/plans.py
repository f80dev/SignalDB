from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    projet_id: int
    code_plan: str
    indice: str
    niveau: str
    batiment_zone: str | None = None
    intitule: str
    phase: str | None = None
    emetteur: str | None = None
    date_plan: date | None = None
    echelle: str | None = None
    fichier_source: str | None = None
    format_fichier: str | None = None
    url_fichier: str | None = None
    emprise_cad_svg: dict | None = None
    est_actif: bool | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class PlanPatch(BaseModel):
    code_plan: str | None = Field(default=None, min_length=1, max_length=80)
    niveau: str | None = Field(default=None, min_length=1, max_length=50)
    batiment_zone: str | None = Field(default=None, max_length=80)
    intitule: str | None = Field(default=None, min_length=1, max_length=255)
