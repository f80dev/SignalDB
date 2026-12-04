"""Analyse d'un document PDF de signalétique par un modèle de texte (IA).

Le texte du PDF est extrait avec PyMuPDF puis injecté dans le prompt
`app/analyse_element.md`. La réponse JSON du modèle est normalisée avec les
mêmes règles que l'analyse d'image (`app.services.element_vision`), afin que
l'interface puisse pré-remplir la fiche élément.

Fournisseurs supportés (via la configuration IA persistée) :
- ``deepseek`` : API DeepSeek (API compatible OpenAI) ;
- ``claude``   : API Anthropic.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from app.schemas.elements import ElementImageAnalysis
from app.services.ai_settings import AiConfig, get_ai_config
from app.services.element_vision import extract_json, normalize_analysis

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).resolve().parent.parent / "analyse_element.md"

PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}")

MAX_TEXT_CHARS = 60000
MAX_DOCUMENT_NAME = 255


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


def render_template(template: str, values: dict[str, Any]) -> str:
    def replace(match: re.Match[str]) -> str:
        value = values.get(match.group(1))
        return "" if value is None else str(value)

    return PLACEHOLDER_RE.sub(replace, template)


def build_prompt(
    *,
    document_text: str,
    document_name: str,
    template: str | None = None,
) -> str:
    base = template if template is not None else load_template()
    return render_template(
        base,
        {
            "document_text": document_text,
            "document_name": (document_name or "document.pdf")[:MAX_DOCUMENT_NAME],
        },
    )


# ---------------------------------------------------------------------------
# Appels aux modèles
# ---------------------------------------------------------------------------


def _call_deepseek(config: AiConfig, prompt: str) -> str:
    api_key = (config.deepseek_api_key or "").strip()
    if not api_key:
        raise DocumentAnalysisError(
            "analyse de document non configurée : renseignez la clé DeepSeek"
        )

    from openai import OpenAI

    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
    try:
        response = client.chat.completions.create(
            model=config.deepseek_model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0,
        )
    except Exception as exc:  # noqa: BLE001 - erreur traduite en erreur HTTP
        raise DocumentAnalysisError(f"appel DeepSeek échoué: {exc}") from exc
    return response.choices[0].message.content or ""


def _call_claude(config: AiConfig, prompt: str) -> str:
    api_key = (config.anthropic_api_key or "").strip()
    if not api_key:
        raise DocumentAnalysisError(
            "analyse de document non configurée : renseignez la clé Anthropic"
        )

    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
    try:
        response = client.messages.create(
            model=config.anthropic_model,
            max_tokens=4096,
            messages=[{"role": "user", "content": prompt}],
        )
    except Exception as exc:  # noqa: BLE001 - erreur traduite en erreur HTTP
        raise DocumentAnalysisError(f"appel Claude échoué: {exc}") from exc
    parts = [
        getattr(block, "text", "")
        for block in response.content
        if getattr(block, "type", "") == "text"
    ]
    return "".join(parts)


def call_model(prompt: str, config: AiConfig | None = None) -> str:
    """Appelle le fournisseur IA configuré et renvoie le texte de la réponse."""
    config = config or get_ai_config()
    provider = (config.ai_provider or "").strip().lower()
    if provider == "deepseek":
        return _call_deepseek(config, prompt)
    if provider == "claude":
        return _call_claude(config, prompt)
    raise DocumentAnalysisError(
        "analyse de document indisponible : configurez un fournisseur IA "
        "(DeepSeek ou Claude) dans les paramètres"
    )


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
    """Analyse un document PDF et renvoie les paramètres de l'élément."""
    config = config or get_ai_config()
    text = extract_pdf_text(content, max_pages=max_pages)
    prompt = build_prompt(document_text=text, document_name=document_name)
    logger.info("Analyse de document (%d caractères) via %s", len(text), config.ai_provider)
    content_response = call_model(prompt, config)
    data = normalize_analysis(extract_json(content_response))
    return ElementImageAnalysis(
        **data,
        provider=config.ai_provider,
        model=(
            config.deepseek_model
            if (config.ai_provider or "").strip().lower() == "deepseek"
            else config.anthropic_model
        ),
    )
