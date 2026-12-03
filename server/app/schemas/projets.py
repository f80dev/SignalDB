from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

TypeBatiment = Literal["MAIRIE", "HOPITAL", "IMMEUBLE_BUREAUX", "MUSEUM"]

# Liste de libellés libres (usages d'une couleur, d'une police, ...).
Usage = Annotated[str, Field(max_length=120)]

# Nombre maximal d'éléments acceptés dans une collection de charte.
MAX_ELEMENTS = 200


class PoliceFichier(BaseModel):
    """Un fichier de police référencé par son chemin (aucun upload)."""

    chemin: str = Field(min_length=1, max_length=500)
    format: str = Field(default="", max_length=20)
    poids: str | None = Field(default=None, max_length=60)
    style: str | None = Field(default=None, max_length=60)


class Police(BaseModel):
    nom: str = Field(min_length=1, max_length=120)
    usages: list[Usage] = Field(default_factory=list, max_length=MAX_ELEMENTS)
    fichiers: list[PoliceFichier] = Field(
        default_factory=list, max_length=MAX_ELEMENTS
    )


class Couleur(BaseModel):
    nom: str = Field(min_length=1, max_length=120)
    hex: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    usages: list[Usage] = Field(default_factory=list, max_length=MAX_ELEMENTS)
    reference: str | None = Field(default=None, max_length=120)
    ordre: int = 0


class Representation(BaseModel):
    """Une représentation (variante) d'un pictogramme, référencée par son chemin."""

    chemin: str = Field(min_length=1, max_length=500)
    format: str = Field(default="", max_length=20)
    variante: str | None = Field(default=None, max_length=60)


class Pictogramme(BaseModel):
    nom: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    representations: list[Representation] = Field(
        default_factory=list, max_length=MAX_ELEMENTS
    )


class NuancierCharte(BaseModel):
    """Charte graphique d'un projet (polices, palette, pictogrammes)."""

    version: int = 1
    polices: list[Police] = Field(default_factory=list, max_length=MAX_ELEMENTS)
    couleurs: list[Couleur] = Field(default_factory=list, max_length=MAX_ELEMENTS)
    pictogrammes: list[Pictogramme] = Field(
        default_factory=list, max_length=MAX_ELEMENTS
    )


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
    nuancier_charte: NuancierCharte | None = None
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
    nuancier_charte: NuancierCharte | None = None
    metadonnees_dossier: dict | None = None


class ProjetOut(ProjetBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime | None = None
    updated_at: datetime | None = None
