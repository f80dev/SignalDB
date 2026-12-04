from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

try:  # PyMuPDF >= 1.24 exposes the "pymupdf" module (the "fitz" alias can be shadowed)
    import pymupdf as fitz
except ImportError:  # pragma: no cover - older PyMuPDF layout
    import fitz

NIVEAU_RE = re.compile(
    r"\b(RDJ|RDC|R\+\d{1,2}|N\d{1,2}|NIVEAU\s*\d{1,2}|EXT|SSR)\b",
    re.IGNORECASE,
)


THUMBNAIL_MAX_WIDTH = 480
THUMBNAIL_QUALITY = 72


@dataclass
class RenderedPage:
    page: int
    path: Path
    width: int
    height: int
    text: str
    thumbnail_path: Path | None = None


def count_pages(pdf_path: Path) -> int:
    with fitz.open(str(pdf_path)) as doc:
        return doc.page_count


def extract_niveau(text: str) -> str | None:
    match = NIVEAU_RE.search(text or "")
    if not match:
        return None
    value = re.sub(r"\s+", " ", match.group(1).strip()).upper()
    return value or None


def _write_jpeg(pixmap, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(pixmap.tobytes("jpg", jpg_quality=THUMBNAIL_QUALITY))
    return destination


def _thumbnail_scale(width: float, max_width: int) -> float:
    if width <= 0:
        return 1.0
    return min(1.0, max_width / width)


def render_pdf_to_png(
    pdf_path: Path,
    out_dir: Path,
    dpi: int,
    file_stem: str,
    thumb_dir: Path | None = None,
    thumbnail_max_width: int = THUMBNAIL_MAX_WIDTH,
) -> list[RenderedPage]:
    """Render every PDF page to a lossless PNG at the requested DPI.

    When ``thumb_dir`` is provided, a small JPEG thumbnail is produced for each
    page so that galleries never download the full-resolution PNG.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    rendered: list[RenderedPage] = []
    matrix = fitz.Matrix(dpi / 72.0, dpi / 72.0)
    with fitz.open(str(pdf_path)) as doc:
        for page_index in range(doc.page_count):
            page = doc.load_page(page_index)
            pixmap = page.get_pixmap(matrix=matrix, alpha=False)
            page_number = page_index + 1
            image_path = out_dir / f"{file_stem}_page_{page_number}.png"
            pixmap.save(str(image_path))
            thumbnail_path: Path | None = None
            if thumb_dir is not None:
                thumbnail_path = _write_jpeg(
                    page.get_pixmap(
                        matrix=fitz.Matrix(
                            _thumbnail_scale(page.rect.width, thumbnail_max_width),
                            _thumbnail_scale(page.rect.width, thumbnail_max_width),
                        ),
                        alpha=False,
                    ),
                    thumb_dir / f"{file_stem}_page_{page_number}.jpg",
                )
            rendered.append(
                RenderedPage(
                    page=page_number,
                    path=image_path,
                    width=pixmap.width,
                    height=pixmap.height,
                    text=page.get_text("text") or "",
                    thumbnail_path=thumbnail_path,
                )
            )
    return rendered


def create_thumbnail(source: Path, destination: Path, max_width: int = THUMBNAIL_MAX_WIDTH) -> Path:
    """Build a small JPEG thumbnail from an already rendered plan image."""
    with fitz.open(str(source)) as doc:
        page = doc.load_page(0)
        scale = _thumbnail_scale(page.rect.width, max_width)
        pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
    return _write_jpeg(pixmap, destination)


def is_pdf_header(data: bytes) -> bool:
    return data[:5] == b"%PDF-"
