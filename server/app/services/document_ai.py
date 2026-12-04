"""Analyse d'un document PDF de signalétique par un modèle de texte (IA).

Le PDF est envoyé au fournisseur IA comme **pièce jointe** du message (jamais
sous forme de texte injecté dans le prompt). Le prompt `app/analyse_element.md`
ne contient donc que les consignes d'analyse et le nom du document. La réponse
JSON du modèle est normalisée avec les mêmes règles que l'analyse d'image
(`app.services.element_vision`), afin que l'interface puisse pré-remplir la
fiche élément.

L'extraction du texte (`extract_pdf_text`) reste utilisée par le mode
« copier / coller », où l'utilisateur colle le prompt rendu dans une IA
externe : le texte du document doit alors figurer dans le prompt.

Fournisseurs supportés (via la configuration IA persistée) :
- ``deepseek`` : API DeepSeek (API compatible OpenAI) ; le PDF est déposé sur
  la Files API puis référencé par son ``file_id`` ;
- ``claude``   : API Anthropic (bloc document base64).
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from app.schemas.elements import ElementImageAnalysis
from app.services import ai_client
from app.services.ai_client import Attachment, render_template
from app.services.ai_settings import AiConfig, get_ai_config
from app.services.element_vision import extract_json, normalize_analysis

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).resolve().parent.parent / "analyse_element.md"

MAX_TEXT_CHARS = 60000
MAX_DOCUMENT_NAME = 255
PDF_MEDIA_TYPE = "application/pdf"


class DocumentAnalysisError(RuntimeError):
    """Échec de l'analyse d'un document (extraction ou appel modèle)."""


# ---------------------------------------------------------------------------
# Extraction du texte
# ---------------------------------------------------------------------------


def extract_pdf_text(content: bytes, *, max_pages: int = 50) -> str:
    """Extrait le texte des premières pages du PDF."""
    if not content:
        raise DocumentAnalysisError("document vide")

    try:
        import pymupdf as fitz
    except ImportError:  # pragma: no cover - older PyMuPDF layout
        import fitz

    try:
        document = fitz.open(stream=content, filetype="pdf")
    except Exception as exc:  # noqa: BLE001 - erreur traduite en erreur HTTP
        raise DocumentAnalysisError(f"PDF illisible: {exc}") from exc

    pages: list[str] = []
    try:
        for index in range(min(document.page_count, max(1, max_pages))):
            text = document.load_page(index).get_text("text") or ""
            text = re.sub(r"[ \t]+", " ", text).strip()
            if text:
                pages.append(f"--- Page {index + 1} ---\n{text}")
    finally:
        document.close()

    if not pages:
        raise DocumentAnalysisError(
            "aucun texte extractible du PDF (document scanné non pris en charge)"
        )
    return "\n\n".join(pages)[:MAX_TEXT_CHARS]


# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------


def load_template(path: Path | None = None) -> str:
    target = path or PROMPT_PATH
    try:
        return target.read_text(encoding="utf-8")
    except OSError as exc:  # pragma: no cover - dépend du déploiement
        raise DocumentAnalysisError(f"prompt introuvable: {target}") from exc


def build_prompt(
    *,
    document_text: str = "",
    document_name: str = "",
    template: str | None = None,
) -> str:
    """Rend le prompt d'analyse.

    ``document_text`` n'est renseigné que pour le mode « copier / coller » ;
    lors d'un appel direct au fournisseur IA, le document est transmis en
    pièce jointe et le prompt ne contient que les consignes.
    """
    base = template if template is not None else load_template()
    return render_template(
        base,
        {
            "document_text": document_text,
            "document_name": (document_name or "document.pdf")[:MAX_DOCUMENT_NAME],
        },
    )


def build_attachment(content: bytes, document_name: str) -> Attachment:
    """Construit la pièce jointe PDF envoyée au fournisseur IA."""
    if not content:
        raise DocumentAnalysisError("document vide")
    return Attachment(
        filename=(document_name or "document.pdf")[:MAX_DOCUMENT_NAME],
        media_type=PDF_MEDIA_TYPE,
        data=content,
    )


# ---------------------------------------------------------------------------
# Appels aux modèles
# ---------------------------------------------------------------------------


def call_model(
    prompt: str,
    config: AiConfig | None = None,
    *,
    attachments: list[Attachment] | None = None,
) -> str:
    """Appelle le fournisseur IA configuré et renvoie le texte de la réponse."""
    config = config or get_ai_config()
    try:
        return ai_client.call_model(
            prompt,
            config,
            unsupported=(
                "analyse de document indisponible : configurez un fournisseur IA "
                "(DeepSeek ou Claude) dans les paramètres"
            ),
            attachments=attachments,
        )
    except ai_client.AiCallError as exc:
        raise DocumentAnalysisError(str(exc)) from exc


# ---------------------------------------------------------------------------
# Point d'entrée
# ---------------------------------------------------------------------------


def analyze_document(
    content: bytes,
    document_name: str,
    *,
    max_pages: int = 50,
    config: AiConfig | None = None,
) -> ElementImageAnalysis:
    """Analyse un document PDF et renvoie les paramètres de l'élément.

    Le PDF est transmis comme pièce jointe au fournisseur IA : son contenu
    n'est jamais injecté dans le prompt. ``max_pages`` est conservé pour
    compatibilité (il ne s'applique qu'au mode « copier / coller »).
    """
    config = config or get_ai_config()
    attachment = build_attachment(content, document_name)
    prompt = build_prompt(document_name=document_name)
    logger.info(
        "Analyse de document (%d octets) en pièce jointe via %s",
        len(content),
        config.ai_provider,
    )
    content_response = call_model(prompt, config, attachments=[attachment])
    data = normalize_analysis(extract_json(content_response))
    return ElementImageAnalysis(
        **data,
        provider=config.ai_provider,
        model=config.provider_model,
    )
