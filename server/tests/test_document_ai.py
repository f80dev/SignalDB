from __future__ import annotations

import json

import pytest

from app.services import document_ai
from app.services.document_ai import (
    DocumentAnalysisError,
    analyze_document,
    build_prompt,
    extract_pdf_text,
    render_template,
)


def _pdf_bytes(text: str = "Panneau de signalétique PLAQUE-01") -> bytes:
    try:
        import pymupdf as fitz
    except ImportError:  # pragma: no cover - older PyMuPDF layout
        import fitz

    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 100), text, fontsize=14)
    data = document.tobytes()
    document.close()
    return data


def test_extract_pdf_text_returns_page_content():
    text = extract_pdf_text(_pdf_bytes(), max_pages=5)
    assert "Panneau de signalétique" in text
    assert "Page 1" in text


def test_extract_pdf_text_rejects_scanned_document():
    try:
        import pymupdf as fitz
    except ImportError:  # pragma: no cover - older PyMuPDF layout
        import fitz

    document = fitz.open()
    document.new_page()
    data = document.tobytes()
    document.close()
    with pytest.raises(DocumentAnalysisError):
        extract_pdf_text(data)


def test_render_template_replaces_placeholders():
    rendered = render_template("a={{x}} b={{y}}", {"x": 1})
    assert rendered == "a=1 b="


def test_build_prompt_includes_document_text_and_name():
    prompt = build_prompt(document_text="CONTENU", document_name="fiche.pdf")
    assert "CONTENU" in prompt
    assert "fiche.pdf" in prompt


def test_prompt_file_is_available():
    template = document_ai.load_template()
    assert "{{document_text}}" in template
    assert "code_element" in template


def test_analyze_document_normalizes_model_answer(monkeypatch):
    answer = json.dumps(
        {
            "code_element": "PLAQUE-01",
            "titre": "Plaque de porte",
            "categorie": "Signalétique de sécurité",
            "environnement": "interieur",
            "mode_pose": "mural",
            "nombre_faces": 1,
            "hauteur_pose_pmr_mm": 1450,
            "dimensions_mm": {"largeur_mm": 300, "hauteur_mm": 100},
            "est_modulable": False,
            "champs_deduits": ["mode_pose"],
            "notes": [],
            "confiance": 0.8,
        }
    )
    captured: dict[str, object] = {}

    def _fake_call(prompt, config=None, *, attachments=None):
        captured["prompt"] = prompt
        captured["attachments"] = attachments
        return answer

    monkeypatch.setattr(document_ai, "call_model", _fake_call)

    from app.services.ai_settings import AiConfig

    config = AiConfig(
        ai_provider="deepseek",
        deepseek_api_key="key",
        deepseek_model="deepseek-chat",
    )
    analysis = analyze_document(_pdf_bytes(), "fiche.pdf", config=config)

    assert analysis.code_element == "PLAQUE-01"
    assert analysis.titre == "Plaque de porte"
    assert analysis.environnement == "INTERIEUR"
    assert analysis.mode_pose == "MURAL"
    assert analysis.hauteur_pose_pmr_mm == 1450
    assert analysis.dimensions_mm == {"largeur_mm": 300, "hauteur_mm": 100}
    assert analysis.provider == "deepseek"

    # Le document est transmis en pièce jointe, pas dans le prompt.
    attachments = captured["attachments"]
    assert attachments is not None and len(attachments) == 1
    assert attachments[0].filename == "fiche.pdf"
    assert attachments[0].media_type == "application/pdf"
    assert attachments[0].data.startswith(b"%PDF-")
    prompt = str(captured["prompt"])
    assert "Panneau de signalétique" not in prompt
    assert "fiche.pdf" in prompt
