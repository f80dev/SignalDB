from __future__ import annotations

try:  # the "fitz" alias can be shadowed by another distribution
    import pymupdf as fitz
except ImportError:  # pragma: no cover - older PyMuPDF layout
    import fitz

from app.services.pdf_service import (
    count_pages,
    extract_niveau,
    render_pdf_to_png,
)


def _make_pdf(path):
    doc = fitz.open()
    page1 = doc.new_page(width=300, height=200)
    page1.insert_text((20, 40), "PLAN RDC - Rez-de-chaussee", fontsize=12)
    page2 = doc.new_page(width=300, height=200)
    page2.insert_text((20, 40), "NIVEAU 2 - Etage", fontsize=12)
    doc.save(str(path))
    doc.close()


def test_render_two_page_pdf(tmp_path):
    pdf_path = tmp_path / "sample.pdf"
    _make_pdf(pdf_path)
    assert count_pages(pdf_path) == 2

    pages = render_pdf_to_png(pdf_path, tmp_path / "out", dpi=100, file_stem="abc")
    assert len(pages) == 2
    assert [page.page for page in pages] == [1, 2]
    assert all(page.path.exists() for page in pages)
    assert all(page.path.suffix == ".png" for page in pages)
    assert all(page.width > 0 and page.height > 0 for page in pages)
    assert pages[0].width == 417  # 300px * 100/72 rounded


def test_extract_niveau():
    assert extract_niveau("Plan RDC") == "RDC"
    assert extract_niveau("Niveau 3") == "NIVEAU 3"
    assert extract_niveau("R+2") == "R+2"
    assert extract_niveau("aucun niveau ici") is None
