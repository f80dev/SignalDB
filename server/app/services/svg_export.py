from __future__ import annotations

import base64
import html
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence, TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings

if TYPE_CHECKING:  # pragma: no cover
    from app.models import Plan

MM_PER_INCH = 25.4
DEFAULT_DPI = 96.0
DEFAULT_WIDTH_PX = 1600.0
DEFAULT_HEIGHT_PX = 1200.0

COLOR_MARKER = "#1f4e78"
COLOR_TEXT = "#ffffff"
COLOR_LABEL = "#1f4e78"
COLOR_CARTOUCHE = "#5b6770"

STATUT_COLORS = {
    "BROUILLON": "#9e9e9e",
    "BAT_VALIDE": "#1f4e78",
    "VALIDE_MOA": "#2e7d32",
    "POSE": "#6a1b9a",
    "MODIFIE": "#ef6c00",
}

DEFAULT_MARKER_RADIUS_MM = 5.0
MIN_MARKER_RADIUS_MM = 8.0
MAX_MARKER_RADIUS_MM = 20.0
DEFAULT_FONT_SIZE_MM = 3.0
DEFAULT_LABEL_FONT_SIZE_MM = 2.2
DEFAULT_STROKE_MM = 0.3

SAFE_ID_RE = re.compile(r"[^A-Za-z0-9_-]+")


@dataclass(frozen=True)
class Marker:
    code_implantation: str
    code_support: str
    libelle: str
    x: float
    y: float
    angle_deg: float
    quantite: int = 1
    statut: str | None = None
    texte: str | None = None


def plan_emprise(plan: Plan) -> tuple[float, float, float]:
    emprise = plan.emprise_cad_svg or {}
    width = float(emprise.get("width") or 0) or DEFAULT_WIDTH_PX
    height = float(emprise.get("height") or 0) or DEFAULT_HEIGHT_PX
    dpi = float(emprise.get("dpi") or 0) or DEFAULT_DPI
    return width, height, dpi


def collect_markers(
    db: Session, plan: Plan, statuts: Sequence[str] | None = None
) -> list[Marker]:
    from app.models import ElementSignaletique, Implantation

    statement = (
        select(Implantation, ElementSignaletique)
        .join(ElementSignaletique, ElementSignaletique.id == Implantation.element_id)
        .where(Implantation.plan_id == plan.id)
        .order_by(Implantation.code_implantation)
    )
    if statuts:
        statement = statement.where(Implantation.statut.in_(list(statuts)))
    markers: list[Marker] = []
    for implantation, element in db.execute(statement).all():
        contenu = implantation.contenu_specifique or {}
        texte = contenu.get("texte") if isinstance(contenu, dict) else None
        markers.append(
            Marker(
                code_implantation=implantation.code_implantation,
                code_support=element.code_support or element.code_element or "",
                libelle=element.titre or "",
                x=float(implantation.coord_x or 0),
                y=float(implantation.coord_y or 0),
                angle_deg=float(implantation.angle_deg or 0),
                quantite=int(implantation.quantite or 0),
                statut=implantation.statut,
                texte=texte if isinstance(texte, str) else None,
            )
        )
    return markers


def plan_background_path(plan: Plan) -> Path | None:
    if not plan.url_fichier:
        return None
    name = plan.url_fichier.rsplit("/", 1)[-1]
    candidate = settings.storage_path / "plans" / str(plan.projet_id) / name
    if candidate.is_file():
        return candidate
    fallback = settings.storage_path / name
    if fallback.is_file():
        return fallback
    return None


def read_plan_background(plan: Plan, max_width_px: int | None = 4000) -> bytes | None:
    path = plan_background_path(plan)
    if path is None:
        return None
    data = path.read_bytes()
    if max_width_px is None:
        return data
    return resize_background(data, max_width_px)


def resize_background(data: bytes, max_width_px: int) -> bytes:
    """Downscale the embedded plan image to keep the exported SVG lightweight."""
    try:
        try:
            import pymupdf as pdf_lib
        except ImportError:  # pragma: no cover - older PyMuPDF layout
            import fitz as pdf_lib

        with pdf_lib.open(stream=data, filetype="png") as document:
            if document.page_count == 0:
                return data
            page = document[0]
            width = page.rect.width or 0
            if width <= max_width_px or width == 0:
                return data
            zoom = max_width_px / width
            pixmap = page.get_pixmap(matrix=pdf_lib.Matrix(zoom, zoom), alpha=False)
            return pixmap.tobytes("png")
    except Exception:  # noqa: BLE001
        return data


def _esc(value: object) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _fmt(value: float) -> str:
    if value == 0:
        return "0"
    return f"{value:.3f}".rstrip("0").rstrip(".")


def _marker_id(code: str) -> str:
    return f"IMP-{SAFE_ID_RE.sub('-', code).strip('-')}"


def _text_block(x: float, y: float, content: str, size: float, color: str, **attrs) -> str:
    attributes = " ".join(f'{key.replace("_", "-")}="{_esc(value)}"' for key, value in attrs.items())
    suffix = f" {attributes}" if attributes else ""
    return (
        f'<text x="{_fmt(x)}" y="{_fmt(y)}" font-family="Arial, Helvetica, sans-serif" '
        f'font-size="{_fmt(size)}" fill="{color}"{suffix}>{_esc(content)}</text>'
    )


def build_plan_svg(
    plan: Plan,
    markers: Sequence[Marker],
    *,
    background: bytes | None = None,
    y_axis: str = "down",
    include_labels: bool = True,
    marker_radius_mm: float | None = None,
    font_size_mm: float | None = None,
    label_font_size_mm: float | None = None,
    stroke_mm: float = DEFAULT_STROKE_MM,
    title: str = "",
    subtitle: str = "",
    scale_label: str | None = None,
    generated_at: str | None = None,
) -> str:
    """Build an Illustrator-ready SVG for a plan and its implantations.

    The document is sized in millimetres (so Illustrator opens it at the real
    physical scale) while the user unit stays the plan pixel, which is the
    coordinate system used by ``implantations.coord_x`` / ``coord_y``.
    """
    width_px, height_px, dpi = plan_emprise(plan)
    mm_per_px = MM_PER_INCH / dpi
    width_mm = width_px * mm_per_px
    height_mm = height_px * mm_per_px

    to_user_x = (lambda value: value)
    to_user_y = (lambda value: value)
    if y_axis == "up":
        to_user_y = lambda value: height_px - value  # noqa: E731

    if marker_radius_mm is None:
        marker_radius_mm = min(max(width_mm * 0.006, MIN_MARKER_RADIUS_MM), MAX_MARKER_RADIUS_MM)
    if font_size_mm is None:
        font_size_mm = marker_radius_mm * 0.62
    if label_font_size_mm is None:
        label_font_size_mm = marker_radius_mm * 0.45

    radius = marker_radius_mm / mm_per_px
    font_size = font_size_mm / mm_per_px
    label_font_size = label_font_size_mm / mm_per_px
    stroke = stroke_mm / mm_per_px

    parts: list[str] = []
    parts.append('<?xml version="1.0" encoding="UTF-8"?>')
    parts.append(
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{_fmt(width_mm)}mm" height="{_fmt(height_mm)}mm" '
        f'viewBox="0 0 {_fmt(width_px)} {_fmt(height_px)}">'
    )
    parts.append("<title>" + _esc(title or plan.code_plan) + "</title>")

    if background:
        encoded = base64.b64encode(background).decode("ascii")
        parts.append('<g id="FOND">')
        parts.append(
            f'<image x="0" y="0" width="{_fmt(width_px)}" height="{_fmt(height_px)}" '
            f'preserveAspectRatio="none" xlink:href="data:image/png;base64,{encoded}"/>'
        )
        parts.append("</g>")

    parts.append('<g id="MARQUEURS">')
    for marker in markers:
        x = to_user_x(marker.x)
        y = to_user_y(marker.y)
        angle = marker.angle_deg if y_axis != "up" else -marker.angle_deg
        color = STATUT_COLORS.get((marker.statut or "").upper(), COLOR_MARKER)
        parts.append(f'<g id="{_esc(_marker_id(marker.code_implantation))}">')
        parts.append(f"<title>{_esc(marker.code_implantation)}</title>")
        parts.append(
            f'<g transform="translate({_fmt(x)},{_fmt(y)})">'
        )
        parts.append(
            f'<circle cx="0" cy="0" r="{_fmt(radius)}" fill="{color}" '
            f'stroke="{COLOR_TEXT}" stroke-width="{_fmt(stroke)}"/>'
        )
        parts.append(
            _text_block(
                0,
                font_size * 0.35,
                marker.code_support,
                font_size,
                COLOR_TEXT,
                text_anchor="middle",
                font_weight="bold",
            )
        )
        arrow = radius * 1.2
        parts.append(f'<g transform="rotate({_fmt(angle)})">')
        parts.append(
            f'<line x1="{_fmt(arrow)}" y1="0" x2="{_fmt(arrow * 1.85)}" y2="0" '
            f'stroke="{color}" stroke-width="{_fmt(stroke * 2)}"/>'
        )
        parts.append(
            f'<polygon points="{_fmt(arrow * 1.85)},0 {_fmt(arrow * 1.55)},'
            f'{_fmt(-radius * 0.28)} {_fmt(arrow * 1.55)},{_fmt(radius * 0.28)}" fill="{color}"/>'
        )
        parts.append("</g>")
        parts.append("</g>")
        parts.append("</g>")
    parts.append("</g>")

    if include_labels:
        parts.append('<g id="ETIQUETTES">')
        for marker in markers:
            x = to_user_x(marker.x)
            y = to_user_y(marker.y)
            label_y = y + radius + label_font_size * 1.2
            details = marker.code_implantation
            if marker.quantite > 1:
                details += f" x{marker.quantite}"
            parts.append(
                _text_block(
                    x,
                    label_y,
                    details,
                    label_font_size,
                    COLOR_LABEL,
                    text_anchor="middle",
                )
            )
            if marker.texte:
                parts.append(
                    _text_block(
                        x,
                        label_y + label_font_size * 1.25,
                        marker.texte,
                        label_font_size,
                        COLOR_LABEL,
                        text_anchor="middle",
                    )
                )
        parts.append("</g>")

    parts.append('<g id="INFOS">')
    info_lines = [line for line in (title, subtitle, scale_label, generated_at) if line]
    for index, line in enumerate(info_lines):
        parts.append(
            _text_block(
                8,
                16 + index * label_font_size * 1.4,
                line,
                label_font_size,
                COLOR_CARTOUCHE,
            )
        )
    legend = sorted(
        {(marker.statut or "").upper() for marker in markers if marker.statut}
    )
    for index, statut in enumerate(legend):
        color = STATUT_COLORS.get(statut, COLOR_MARKER)
        legend_y = 16 + (len(info_lines) + index) * label_font_size * 1.4
        parts.append(
            f'<rect x="8" y="{_fmt(legend_y - label_font_size * 0.8)}" '
            f'width="{_fmt(label_font_size * 0.9)}" height="{_fmt(label_font_size * 0.9)}" fill="{color}"/>'
        )
        parts.append(
            _text_block(
                8 + label_font_size * 1.3,
                legend_y,
                statut,
                label_font_size,
                COLOR_CARTOUCHE,
            )
        )
    parts.append("</g>")

    parts.append("</svg>")
    return "\n".join(parts)
