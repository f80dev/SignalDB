from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Statut = Literal["BROUILLON", "BAT_VALIDE", "VALIDE_MOA", "POSE", "MODIFIE"]
STATUTS = ("BROUILLON", "BAT_VALIDE", "VALIDE_MOA", "POSE", "MODIFIE")


class ImplantationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    projet_id: int
    element_id: int
    plan_id: int | None = None
    code_implantation: str
    niveau: str | None = None
    zone: str | None = None
    localisation: str | None = None
    quantite: int
    couleurs_appliquees: list | None = None
    contenu_specifique: dict | None = None
    cartouche_bat: dict | None = None
    hauteur_pose_reelle_mm: int | None = None
    coord_x: float | None = None
    coord_y: float | None = None
    coord_z: float | None = None
    angle_deg: float | None = None
    statut: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    code_element: str | None = None
    code_support: str | None = None
    categorie: str | None = None
    titre: str | None = None
    environnement: str | None = None
    mode_pose: str | None = None
    prix_unitaire_ref_ht: float | None = None
    code_plan: str | None = None
    plan_intitule: str | None = None


class ImplantationCreate(BaseModel):
    element_id: int
    plan_id: int | None = None
    code_implantation: str | None = Field(default=None, max_length=100)
    niveau: str | None = Field(default=None, max_length=50)
    zone: str | None = Field(default=None, max_length=80)
    localisation: str | None = None
    quantite: int = Field(default=1, ge=0)
    couleurs_appliquees: list | None = None
    contenu_specifique: dict | None = None
    cartouche_bat: dict | None = None
    hauteur_pose_reelle_mm: int | None = Field(default=None, ge=0)
    coord_x: float | None = None
    coord_y: float | None = None
    coord_z: float | None = None
    angle_deg: float = Field(default=0, ge=0, le=360)
    statut: Statut = "BAT_VALIDE"


class ImplantationUpdate(BaseModel):
    code_implantation: str | None = Field(default=None, min_length=1, max_length=100)
    niveau: str | None = Field(default=None, max_length=50)
    zone: str | None = Field(default=None, max_length=80)
    localisation: str | None = None
    quantite: int | None = Field(default=None, ge=0)
    couleurs_appliquees: list | None = None
    contenu_specifique: dict | None = None
    cartouche_bat: dict | None = None
    hauteur_pose_reelle_mm: int | None = Field(default=None, ge=0)
    coord_x: float | None = None
    coord_y: float | None = None
    coord_z: float | None = None
    angle_deg: float | None = Field(default=None, ge=0, le=360)
    statut: Statut | None = None


class ImplantationDuplicateRequest(BaseModel):
    code_implantation: str | None = Field(default=None, max_length=100)
    texte: str | None = None
    contenu_specifique: dict | None = None
    quantite: int | None = Field(default=None, ge=0)
    offset_x: float = 20
    offset_y: float = 20


class ImplantationPage(BaseModel):
    items: list[ImplantationOut]
    total: int


class ImplantationAiRequest(BaseModel):
    plan_id: int
    statut: Statut = "BROUILLON"
    element_ids: list[int] | None = None
    """Éléments du catalogue autorisés à être positionnés par l'IA (None = tous)."""


class ImplantationAiReport(BaseModel):
    items: list[ImplantationOut]
    created: int
    skipped: list[str]
    warnings: list[str]
    yaml: str


class ImplantationAiPrompt(BaseModel):
    """Prompt prêt à être copié dans le presse-papier (mode manuel)."""

    prompt: str
    plan_url: str | None = None
    plan_code: str | None = None


class ImplantationAiApplyRequest(BaseModel):
    """Réponse YAML collée manuellement."""

    plan_id: int
    statut: Statut = "BROUILLON"
    element_ids: list[int] | None = None
    yaml: str
