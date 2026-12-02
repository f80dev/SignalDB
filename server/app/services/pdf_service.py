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


@dataclass
class RenderedPage:
    page: int
    path: Path
    width: int
    height: int
    text: str


def count_pages(pdf_path: Path) -> int:
    with fitz.open(str(pdf_path)) as doc:
        return doc.page_count


def extract_niveau(text: str) -> str | None:
    match = NIVEAU_RE.search(text or "")
    if not match:
        return None
    value = re.sub(r"\s+", " ", match.group(1).strip()).upper()
    return value or None


def render_pdf_to_png(
    pdf_path: Path, out_dir: Path, dpi: int, file_stem: str
) -> list[RenderedPage]:
    """Render every PDF page to a lossless PNG at the requested DPI."""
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
            rendered.append(
                RenderedPage(
                    page=page_number,
                    path=image_path,
                    width=pixmap.width,
                    height=pixmap.height,
                    text=page.get_text("text") or "",
                )
            )
    return rendered


def is_pdf_header(data: bytes) -> bool:
    return data[:5] == b"%PDF-"
