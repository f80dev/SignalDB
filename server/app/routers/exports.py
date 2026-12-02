from __future__ import annotations

from datetime import datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Projet
from app.routers.plans import get_plan_or_404
from app.routers.projets import get_projet_or_404
from app.services.excel_service import generate_export
from app.services.svg_export import (
    build_plan_svg,
    collect_markers,
    read_plan_background,
)

router = APIRouter(tags=["exports"])

XLSX_MIME = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)
SVG_MIME = "image/svg+xml"


@router.get("/projets/{projet_id}/export-excel")
def export_excel(projet_id: int, db: Session = Depends(get_db)) -> StreamingResponse:
    projet = get_projet_or_404(db, projet_id)
    stream = generate_export(db, projet)
    filename = f"export_signaletique_{projet.reference_affaire}.xlsx"
    headers = {
        "Content-Disposition": (
            f"attachment; filename=\"{filename}\"; "
            f"filename*=UTF-8''{quote(filename)}"
        )
    }
    return StreamingResponse(stream, media_type=XLSX_MIME, headers=headers)


@router.get("/plans/{plan_id}/export-svg")
def export_plan_svg(
    plan_id: int,
    fond: bool = Query(True, description="inclure le fond du plan"),
    y_axis: str = Query("down", pattern="^(down|up)$"),
    statuts: str | None = Query(None, description="statuts filtres, séparés par des virgules"),
    db: Session = Depends(get_db),
) -> Response:
    plan = get_plan_or_404(db, plan_id)
    projet = db.get(Projet, plan.projet_id)
    filtres = [item.strip().upper() for item in statuts.split(",") if item.strip()] if statuts else None
    markers = collect_markers(db, plan, statuts=filtres)
    background = read_plan_background(plan) if fond else None

    title = f"{projet.reference_affaire} — {plan.code_plan}" if projet else plan.code_plan
    subtitle = " — ".join(
        part for part in (plan.niveau, plan.intitule) if part
    )
    scale_label = f"Échelle : {plan.echelle}" if plan.echelle else None
    generated_at = f"Export du {datetime.now().strftime('%d/%m/%Y %H:%M')}"

    svg = build_plan_svg(
        plan,
        markers,
        background=background,
        y_axis=y_axis,
        title=title,
        subtitle=subtitle,
        scale_label=scale_label,
        generated_at=generated_at,
    )
    filename = f"{plan.code_plan}_implantations.svg"
    headers = {
        "Content-Disposition": (
            f"attachment; filename=\"{filename}\"; "
            f"filename*=UTF-8''{quote(filename)}"
        )
    }
    return Response(content=svg, media_type=SVG_MIME, headers=headers)

