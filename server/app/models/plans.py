from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func, text

from app.database import Base


class Plan(Base):
    __tablename__ = "plans"
    __table_args__ = (
        UniqueConstraint(
            "projet_id", "code_plan", "indice", name="plans_projet_id_code_plan_indice_key"
        ),
        UniqueConstraint("id", "projet_id", name="plans_id_projet_id_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    projet_id: Mapped[int] = mapped_column(
        ForeignKey("projets.id", ondelete="CASCADE", name="plans_projet_id_fkey"),
        nullable=False,
    )
    code_plan: Mapped[str] = mapped_column(String(80), nullable=False)
    indice: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'00'")
    )
    niveau: Mapped[str] = mapped_column(String(50), nullable=False)
    batiment_zone: Mapped[str | None] = mapped_column(String(80))
    intitule: Mapped[str] = mapped_column(String(255), nullable=False)
    phase: Mapped[str | None] = mapped_column(String(30))
    emetteur: Mapped[str | None] = mapped_column(String(150))
    date_plan: Mapped[date | None] = mapped_column(Date)
    echelle: Mapped[str | None] = mapped_column(String(30))
    fichier_source: Mapped[str | None] = mapped_column(String(255))
    format_fichier: Mapped[str | None] = mapped_column(String(20))
    url_fichier: Mapped[str | None] = mapped_column(Text)
    emprise_cad_svg: Mapped[dict | None] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    est_actif: Mapped[bool | None] = mapped_column(Boolean, server_default=text("TRUE"))
    created_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )
