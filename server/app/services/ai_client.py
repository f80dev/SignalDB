"""Appels aux fournisseurs IA (DeepSeek, Anthropic) et rendu des prompts.

Les services métier (`document_ai`, `modele_3d`…) s'appuient sur ce module pour
interroger le fournisseur configuré et pour injecter leurs données dans un
prompt. Chaque service traduit ensuite les erreurs dans sa propre exception
métier.
"""

from __future__ import annotations

import re
from typing import Any

from app.services.ai_settings import AiConfig

PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}")


class AiCallError(RuntimeError):
    """Échec de l'appel au fournisseur IA (clé absente ou API en erreur)."""


def render_template(template: str, values: dict[str, Any]) -> str:
    """Remplace chaque `{{champ}}` par sa valeur (inconnus remplacés par vide)."""

    def replace(match: re.Match[str]) -> str:
        value = values.get(match.group(1))
        return "" if value is None else str(value)

    return PLACEHOLDER_RE.sub(replace, template)


def call_deepseek(config: AiConfig, prompt: str) -> str:
    """Appelle l'API DeepSeek (compatible OpenAI) et renvoie la réponse."""
    api_key = (config.deepseek_api_key or "").strip()
    if not api_key:
        raise AiCallError("clé API DeepSeek non configurée")
    from openai import OpenAI

    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
    try:
        response = client.chat.completions.create(
            model=config.deepseek_model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0,
        )
    except Exception as exc:  # noqa: BLE001 - erreur traduite en erreur métier
        raise AiCallError(f"appel DeepSeek échoué: {exc}") from exc
    return response.choices[0].message.content or ""


def call_claude(config: AiConfig, prompt: str) -> str:
    """Appelle l'API Anthropic et renvoie la réponse."""
    api_key = (config.anthropic_api_key or "").strip()
    if not api_key:
        raise AiCallError("clé API Anthropic non configurée")
    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
    try:
        response = client.messages.create(
            model=config.anthropic_model,
            max_tokens=4096,
            messages=[{"role": "user", "content": prompt}],
        )
    except Exception as exc:  # noqa: BLE001 - erreur traduite en erreur métier
        raise AiCallError(f"appel Claude échoué: {exc}") from exc
    return "".join(
        getattr(block, "text", "")
        for block in response.content
        if getattr(block, "type", "") == "text"
    )


def call_model(prompt: str, config: AiConfig, *, unsupported: str) -> str:
    """Appelle le fournisseur IA configuré et renvoie le texte de la réponse."""
    provider = (config.ai_provider or "").strip().lower()
    if provider == "deepseek":
        return call_deepseek(config, prompt)
    if provider == "claude":
        return call_claude(config, prompt)
    raise AiCallError(unsupported)
