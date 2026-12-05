from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Page

Environnement = Literal["INTERIEUR", "EXTERIEUR", "MIXTE"]
ModePose = Literal[
    "MURAL",
    "DRAPEAU",
    "SUSPENDU",
    "AUTOPORTANT",
    "VITROPHANIE",
    "SOL",
    "PLAFOND",
    "FACADE",
    "MAIN_COURANTE",
]
TypeEclairage = Literal[
    "AUCUN",
    "RETROECLAIRE_LED",
    "ECLAIRE_FACE",
    "ECLAIRE_TRANCHE",
    "ECRAN_DYNAMIQUE",
]

ENVIRONNEMENTS = ("INTERIEUR", "EXTERIEUR", "MIXTE")
MODES_POSE = (
    "MURAL",
    "DRAPEAU",
    "SUSPENDU",
    "AUTOPORTANT",
    "VITROPHANIE",
    "SOL",
    "PLAFOND",
    "FACADE",
    "MAIN_COURANTE",
)


class ElementCouleurRef(BaseModel):
    """Référence d'une couleur associée à un élément de signalétique."""

    nom: str | None = Field(default=None, max_length=120)
    hex: str | None = Field(default=None, max_length=20)
    reference: str | None = Field(default=None, max_length=120)


class ElementImageRef(BaseModel):
    """Référence d'une image associée à un élément de signalétique."""

    nom: str | None = Field(default=None, max_length=120)
    chemin: str | None = Field(default=None, max_length=500)
    format: str | None = Field(default=None, max_length=20)
    variante: str | None = Field(default=None, max_length=60)


MAX_COULEURS_REF = 50
MAX_IMAGES_REF = 50


class ElementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    parent_element_id: int | None = None
    parent_code_element: str | None = None
    projet_id: int | None = None
    code_element: str
    code_support: str | None = None
    categorie: str
    titre: str
    support_materiau: str | None = None
    decoration_standard: str | None = None
    dimensions_mm: dict | list | None = None
    typographie_standard: str | None = None
    fixation_standard: str | None = None
    description_support: str | None = None
    couleurs_ref: list[ElementCouleurRef] = Field(default_factory=list)
    images_ref: list[ElementImageRef] = Field(default_factory=list)
    environnement: str | None = None
    mode_pose: str | None = None
    nombre_faces: int | None = None
    poids_kg: float | None = None
    hauteur_pose_pmr_mm: int | None = None
    distance_visibilite_m: float | None = None
    distance_lisibilite_m: float | None = None
    hauteur_caractere_min_mm: int | None = None
    contraste_min_pct: int | None = None
    braille_obligatoire: bool | None = None
    relief_tactile: bool | None = None
    doublage_sonore: bool | None = None
    photoluminescent: bool | None = None
    classement_feu: str | None = None
    indice_ip: str | None = None
    indice_ik: str | None = None
    traitements_surface: list | dict | None = None
    resistance_desinfection: bool | None = None
    type_eclairage: str | None = None
    specs_electriques: dict | None = None
    note_calcul_requise: bool | None = None
    specs_structure: dict | None = None
    est_modulable: bool | None = None
    systeme_actualisation: str | None = None
    garantie_ans: int | None = None
    fabricant_defaut: str | None = None
    gamme_reference: str | None = None
    prix_unitaire_ref_ht: float | None = None
    eco_conception: dict | None = None
    ifc_class: str | None = None
    famille_bim_ref: str | None = None
    modele_3d_ref: str | None = None
    has_modele_3d: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ElementCreate(BaseModel):
    code_element: str = Field(min_length=1, max_length=60)
    projet_id: int | None = None
    code_support: str | None = Field(default=None, max_length=30)
    categorie: str = Field(min_length=1, max_length=120)
    titre: str = Field(min_length=1, max_length=255)
    support_materiau: str | None = None
    decoration_standard: str | None = None
    dimensions_mm: dict | list | None = None
    typographie_standard: str | None = Field(default=None, max_length=120)
    fixation_standard: str | None = None
    description_support: str | None = None
    couleurs_ref: list[ElementCouleurRef] = Field(
        default_factory=list, max_length=MAX_COULEURS_REF
    )
    images_ref: list[ElementImageRef] = Field(
        default_factory=list, max_length=MAX_IMAGES_REF
    )
    environnement: Environnement | None = "INTERIEUR"
    mode_pose: ModePose | None = None
    nombre_faces: int | None = Field(default=1, ge=1)
    poids_kg: Decimal | None = Field(default=None, ge=0)
    hauteur_pose_pmr_mm: int | None = Field(default=None, ge=0)
    distance_visibilite_m: Decimal | None = Field(default=None, ge=0)
    distance_lisibilite_m: Decimal | None = Field(default=None, ge=0)
    hauteur_caractere_min_mm: int | None = Field(default=None, ge=0)
    contraste_min_pct: int | None = Field(default=70, ge=0, le=100)
    braille_obligatoire: bool | None = False
    relief_tactile: bool | None = False
    doublage_sonore: bool | None = False
    photoluminescent: bool | None = False
    classement_feu: str | None = Field(default=None, max_length=30)
    indice_ip: str | None = Field(default=None, max_length=10)
    indice_ik: str | None = Field(default=None, max_length=10)
    traitements_surface: list | dict | None = None
    resistance_desinfection: bool | None = False
    type_eclairage: TypeEclairage | None = "AUCUN"
    specs_electriques: dict | None = None
    note_calcul_requise: bool | None = False
    specs_structure: dict | None = None
    est_modulable: bool | None = False
    systeme_actualisation: str | None = Field(default=None, max_length=80)
    garantie_ans: int | None = Field(default=2, ge=0)
    fabricant_defaut: str | None = Field(default=None, max_length=120)
    gamme_reference: str | None = Field(default=None, max_length=120)
    prix_unitaire_ref_ht: Decimal | None = Field(default=None, ge=0)
    eco_conception: dict | None = None
    ifc_class: str | None = Field(default=None, max_length=60)
    famille_bim_ref: str | None = Field(default=None, max_length=150)
    modele_3d_ref: str | None = Field(default=None, max_length=255)


class ElementUpdate(BaseModel):
    code_element: str | None = Field(default=None, min_length=1, max_length=60)
    projet_id: int | None = None
    code_support: str | None = Field(default=None, max_length=30)
    categorie: str | None = Field(default=None, min_length=1, max_length=120)
    titre: str | None = Field(default=None, min_length=1, max_length=255)
    support_materiau: str | None = None
    decoration_standard: str | None = None
    dimensions_mm: dict | list | None = None
    typographie_standard: str | None = Field(default=None, max_length=120)
    fixation_standard: str | None = None
    description_support: str | None = None
    couleurs_ref: list[ElementCouleurRef] = Field(
        default_factory=list, max_length=MAX_COULEURS_REF
    )
    images_ref: list[ElementImageRef] = Field(
        default_factory=list, max_length=MAX_IMAGES_REF
    )
    environnement: Environnement | None = None
    mode_pose: ModePose | None = None
    nombre_faces: int | None = Field(default=None, ge=1)
    poids_kg: Decimal | None = Field(default=None, ge=0)
    hauteur_pose_pmr_mm: int | None = Field(default=None, ge=0)
    distance_visibilite_m: Decimal | None = Field(default=None, ge=0)
    distance_lisibilite_m: Decimal | None = Field(default=None, ge=0)
    hauteur_caractere_min_mm: int | None = Field(default=None, ge=0)
    contraste_min_pct: int | None = Field(default=None, ge=0, le=100)
    braille_obligatoire: bool | None = None
    relief_tactile: bool | None = None
    doublage_sonore: bool | None = None
    photoluminescent: bool | None = None
    classement_feu: str | None = Field(default=None, max_length=30)
    indice_ip: str | None = Field(default=None, max_length=10)
    indice_ik: str | None = Field(default=None, max_length=10)
    traitements_surface: list | dict | None = None
    resistance_desinfection: bool | None = None
    type_eclairage: TypeEclairage | None = None
    specs_electriques: dict | None = None
    note_calcul_requise: bool | None = None
    specs_structure: dict | None = None
    est_modulable: bool | None = None
    systeme_actualisation: str | None = Field(default=None, max_length=80)
    garantie_ans: int | None = Field(default=None, ge=0)
    fabricant_defaut: str | None = Field(default=None, max_length=120)
    gamme_reference: str | None = Field(default=None, max_length=120)
    prix_unitaire_ref_ht: Decimal | None = Field(default=None, ge=0)
    eco_conception: dict | None = None
    ifc_class: str | None = Field(default=None, max_length=60)
    famille_bim_ref: str | None = Field(default=None, max_length=150)
    modele_3d_ref: str | None = Field(default=None, max_length=255)


class ElementPage(Page[ElementOut]):
    pass


class BatchVariation(BaseModel):
    suffixe_code: str = Field(min_length=1)
    champ: str = Field(min_length=1)
    valeur: Any


class ElementDuplicateRequest(BaseModel):
    new_code_element: str | None = Field(default=None, max_length=60)
    code_template: str | None = None
    variations: dict[str, Any] = Field(default_factory=dict)
    batch_variations: list[BatchVariation] = Field(default_factory=list)


class ElementImportItem(BaseModel):
    code_element: str
    status: Literal["created", "updated", "error"]
    message: str | None = None


class ElementImageAnalysis(BaseModel):
    """Paramètres extraits d'une image par un modèle de vision.

    Tous les champs sont facultatifs : le modèle ne renvoie que ce qu'il a pu
    lire ou déduire, et l'opérateur complète dans l'écran de création.
    """

    code_element: str | None = None
    titre: str | None = None
    categorie: str | None = None
    code_support: str | None = None
    support_materiau: str | None = None
    decoration_standard: str | None = None
    typographie_standard: str | None = None
    fixation_standard: str | None = None
    description_support: str | None = None
    couleurs_ref: list[ElementCouleurRef] = Field(default_factory=list)
    images_ref: list[ElementImageRef] = Field(default_factory=list)
    environnement: Environnement | None = None
    mode_pose: ModePose | None = None
    nombre_faces: int | None = None
    hauteur_pose_pmr_mm: int | None = None
    dimensions_mm: dict | list | None = None
    est_modulable: bool | None = None
    champs_deduits: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    confiance: float | None = None
    provider: str | None = None
    model: str | None = None


class ElementImportReport(BaseModel):
    created: int
    updated: int
    errors: list[str] = Field(default_factory=list)
    items: list[ElementImportItem] = Field(default_factory=list)
    ai_used: bool = False
    warnings: list[str] = Field(default_factory=list)


class ElementDocumentImportError(BaseModel):
    """Erreur survenue pour un document lors d'un import multiple."""

    filename: str
    detail: str


class ElementDocumentImportReport(BaseModel):
    """Résultat d'un import de plusieurs documents PDF."""

    created: list[ElementOut] = Field(default_factory=list)
    errors: list[ElementDocumentImportError] = Field(default_factory=list)


class ElementModele3D(BaseModel):
    """Représentation 3D (OBJ) d'un élément de signalétique."""

    element_id: int
    obj: str
    palette: dict[str, str] = Field(default_factory=dict)
    meta: dict[str, Any] = Field(default_factory=dict)
    has_modele_3d: bool = True


class ElementModele3DPrompt(BaseModel):
    """Prompt `gen_3d.md` à copier pour générer un modèle 3D (mode manuel)."""

    prompt: str


class ElementModele3DApply(BaseModel):
    """Réponse brute d'un modèle (copiée / collée) à convertir en 3D."""

    response: str = Field(min_length=1)
