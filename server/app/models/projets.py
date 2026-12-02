from __future__ import annotations

from datetime import datetime

from sqlalchemy import Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func, text

from app.database import Base


class Projet(Base):
    __tablename__ = "projets"
    __table_args__ = (
        UniqueConstraint("reference_affaire", name="projets_reference_affaire_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference_affaire: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    nom: Mapped[str] = mapped_column(String(255), nullable=False)
    objet: Mapped[str | None] = mapped_column(Text)
    adresse: Mapped[str | None] = mapped_column(Text)
    client_groupe: Mapped[str | None] = mapped_column(String(120))
    client_entite: Mapped[str | None] = mapped_column(String(255))
    maitrise_oeuvre: Mapped[str | None] = mapped_column(String(150))
    type_batiment: Mapped[str | None] = mapped_column(String(30))
    fabricant: Mapped[dict | None] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    nuancier_charte: Mapped[dict | None] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    metadonnees_dossier: Mapped[dict | None] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )
