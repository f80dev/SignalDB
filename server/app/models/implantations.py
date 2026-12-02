from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func, text

from app.database import Base


class Implantation(Base):
    __tablename__ = "implantations"
    __table_args__ = (
        UniqueConstraint(
            "projet_id",
            "code_implantation",
            name="implantations_projet_id_code_implantation_key",
        ),
        CheckConstraint("quantite >= 0", name="implantations_quantite_check"),
        ForeignKeyConstraint(
            ["plan_id", "projet_id"],
            ["plans.id", "plans.projet_id"],
            name="fk_implantations_plan_meme_projet",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    projet_id: Mapped[int] = mapped_column(
        ForeignKey("projets.id", ondelete="CASCADE", name="implantations_projet_id_fkey"),
        nullable=False,
    )
    element_id: Mapped[int] = mapped_column(
        ForeignKey(
            "elements_signaletique.id",
            ondelete="RESTRICT",
            name="implantations_element_id_fkey",
        ),
        nullable=False,
    )
    plan_id: Mapped[int | None] = mapped_column(Integer)
    code_implantation: Mapped[str] = mapped_column(String(100), nullable=False)
    niveau: Mapped[str | None] = mapped_column(String(50))
    zone: Mapped[str | None] = mapped_column(String(80))
    localisation: Mapped[str | None] = mapped_column(Text)
    quantite: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    couleurs_appliquees: Mapped[list | None] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb")
    )
    contenu_specifique: Mapped[dict | None] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    cartouche_bat: Mapped[dict | None] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    hauteur_pose_reelle_mm: Mapped[int | None] = mapped_column(Integer)
    coord_x: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    coord_y: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    coord_z: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    angle_deg: Mapped[Decimal | None] = mapped_column(
        Numeric(6, 2), server_default=text("0")
    )
    statut: Mapped[str | None] = mapped_column(
        String(40), server_default=text("'BAT_VALIDE'")
    )
    created_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )
