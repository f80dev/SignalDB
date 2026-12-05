from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func, text

from app.database import Base


class ElementSignaletique(Base):
    __tablename__ = "elements_signaletique"
    __table_args__ = (
        UniqueConstraint("code_element", name="elements_signaletique_code_element_key"),
        CheckConstraint(
            "environnement IN ('INTERIEUR', 'EXTERIEUR', 'MIXTE')",
            name="elements_signaletique_environnement_check",
        ),
        CheckConstraint(
            "mode_pose IN ('MURAL', 'DRAPEAU', 'SUSPENDU', 'AUTOPORTANT', "
            "'VITROPHANIE', 'SOL', 'PLAFOND', 'FACADE', 'MAIN_COURANTE')",
            name="elements_signaletique_mode_pose_check",
        ),
        CheckConstraint(
            "type_eclairage IN ('AUCUN', 'RETROECLAIRE_LED', 'ECLAIRE_FACE', "
            "'ECLAIRE_TRANCHE', 'ECRAN_DYNAMIQUE')",
            name="elements_signaletique_type_eclairage_check",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_element_id: Mapped[int | None] = mapped_column(
        ForeignKey("elements_signaletique.id", ondelete="SET NULL", name="elements_signaletique_parent_element_id_fkey"),
        nullable=True,
    )
    # Projet de rattachement : renseigné pour les éléments créés depuis un
    # projet, NULL pour les éléments du catalogue global (imports historiques).
    projet_id: Mapped[int | None] = mapped_column(
        ForeignKey("projets.id", ondelete="SET NULL", name="elements_signaletique_projet_id_fkey"),
        nullable=True,
    )
    code_element: Mapped[str] = mapped_column(String(60), nullable=False, unique=True)
    code_support: Mapped[str | None] = mapped_column(String(30))
    categorie: Mapped[str] = mapped_column(String(120), nullable=False)
    titre: Mapped[str] = mapped_column(String(255), nullable=False)

    support_materiau: Mapped[str | None] = mapped_column(Text)
    decoration_standard: Mapped[str | None] = mapped_column(Text)
    dimensions_mm: Mapped[dict | list | None] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    typographie_standard: Mapped[str | None] = mapped_column(String(120))
    fixation_standard: Mapped[str | None] = mapped_column(Text)
    # Description libre du support (nature, finition, usage).
    description_support: Mapped[str | None] = mapped_column(Text)
    # Ensemble de couleurs associées à l'élément (références charte ou libres) :
    # [{"nom": "Bleu signal", "hex": "#0055A4", "reference": "CH-01"}].
    couleurs_ref: Mapped[list | None] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb")
    )
    # Ensemble d'images associées (pictogrammes, logos, visuels) :
    # [{"nom": "Sortie", "chemin": "pictos/sortie.png", "format": "png"}].
    images_ref: Mapped[list | None] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb")
    )
    environnement: Mapped[str | None] = mapped_column(
        String(20), server_default=text("'INTERIEUR'")
    )
    mode_pose: Mapped[str | None] = mapped_column(String(40))
    nombre_faces: Mapped[int | None] = mapped_column(SmallInteger, server_default=text("1"))
    poids_kg: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))

    hauteur_pose_pmr_mm: Mapped[int | None] = mapped_column(Integer)
    distance_visibilite_m: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    distance_lisibilite_m: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    hauteur_caractere_min_mm: Mapped[int | None] = mapped_column(Integer)
    contraste_min_pct: Mapped[int | None] = mapped_column(SmallInteger, server_default=text("70"))
    braille_obligatoire: Mapped[bool | None] = mapped_column(Boolean, server_default=text("FALSE"))
    relief_tactile: Mapped[bool | None] = mapped_column(Boolean, server_default=text("FALSE"))
    doublage_sonore: Mapped[bool | None] = mapped_column(Boolean, server_default=text("FALSE"))
    photoluminescent: Mapped[bool | None] = mapped_column(Boolean, server_default=text("FALSE"))

    classement_feu: Mapped[str | None] = mapped_column(String(30))
    indice_ip: Mapped[str | None] = mapped_column(String(10))
    indice_ik: Mapped[str | None] = mapped_column(String(10))
    traitements_surface: Mapped[list | dict | None] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb")
    )
    resistance_desinfection: Mapped[bool | None] = mapped_column(
        Boolean, server_default=text("FALSE")
    )

    type_eclairage: Mapped[str | None] = mapped_column(
        String(30), server_default=text("'AUCUN'")
    )
    specs_electriques: Mapped[dict | None] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    note_calcul_requise: Mapped[bool | None] = mapped_column(Boolean, server_default=text("FALSE"))
    specs_structure: Mapped[dict | None] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )

    est_modulable: Mapped[bool | None] = mapped_column(Boolean, server_default=text("FALSE"))
    systeme_actualisation: Mapped[str | None] = mapped_column(String(80))
    garantie_ans: Mapped[int | None] = mapped_column(SmallInteger, server_default=text("2"))

    fabricant_defaut: Mapped[str | None] = mapped_column(String(120))
    gamme_reference: Mapped[str | None] = mapped_column(String(120))
    prix_unitaire_ref_ht: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    eco_conception: Mapped[dict | None] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    ifc_class: Mapped[str | None] = mapped_column(String(60), server_default=text("'IfcSignType'"))
    famille_bim_ref: Mapped[str | None] = mapped_column(String(150))
    modele_3d_ref: Mapped[str | None] = mapped_column(String(255))
    # Représentation 3D au format OBJ : contenu du maillage, palette de
    # couleurs par pièce et métadonnées de génération (fournisseur, modèle).
    modele_3d_obj: Mapped[str | None] = mapped_column(Text)
    modele_3d_palette: Mapped[dict | None] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    modele_3d_meta: Mapped[dict | None] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )

    created_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )
