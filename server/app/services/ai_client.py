"""Appels aux fournisseurs IA (DeepSeek, Anthropic) et rendu des prompts.

Les services métier (`document_ai`, `modele_3d`…) s'appuient sur ce module pour
interroger le fournisseur configuré et pour injecter leurs données dans un
prompt. Chaque service traduit ensuite les erreurs dans sa propre exception
métier.

Les pièces jointes (PDF, images) ne passent jamais par le prompt :
- ``deepseek`` : les PDF sont déposés sur la Files API (purpose
  ``rich_layout_recognition``) puis référencés par leur ``file_id`` dans le
  message ; les images sont envoyées en ``file_data`` (data URL) ;
- ``claude``   : bloc ``document`` en base64.
"""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass
from typing import Any

from app.services.ai_settings import AiConfig

PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}")

DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_FILE_PURPOSES = ("rich_layout_recognition", "text_recognition")


class AiCallError(RuntimeError):
    """Échec de l'appel au fournisseur IA (clé absente ou API en erreur)."""


@dataclass(frozen=True)
class Attachment:
    """Pièce jointe envoyée au fournisseur IA (sans passer par le prompt)."""

    filename: str
    media_type: str
    data: bytes

    @property
    def base64_data(self) -> str:
        return base64.b64encode(self.data).decode("ascii")

    @property
    def data_url(self) -> str:
        return f"data:{self.media_type};base64,{self.base64_data}"


def render_template(template: str, values: dict[str, Any]) -> str:
    """Remplace chaque `{{champ}}` par sa valeur (inconnus remplacés par vide)."""

    def replace(match: re.Match[str]) -> str:
        value = values.get(match.group(1))
        return "" if value is None else str(value)

    return PLACEHOLDER_RE.sub(replace, template)


# ---------------------------------------------------------------------------
# DeepSeek : Files API + chat completions
# ---------------------------------------------------------------------------


def _deepseek_headers(config: AiConfig) -> dict[str, str]:
    api_key = (config.deepseek_api_key or "").strip()
    if not api_key:
        raise AiCallError("clé API DeepSeek non configurée")
    return {"Authorization": f"Bearer {api_key}"}


def _deepseek_upload(
    config: AiConfig, attachment: Attachment, purpose: str
) -> str:
    """Dépose un document sur la Files API DeepSeek et renvoie son `file_id`."""
    import httpx

    url = f"{DEEPSEEK_BASE_URL}/files"
    files = {"file": (attachment.filename, attachment.data, attachment.media_type)}
    try:
        response = httpx.post(
            url,
            headers=_deepseek_headers(config),
            files=files,
            data={"purpose": purpose},
            timeout=120,
        )
    except httpx.HTTPError as exc:
        raise AiCallError(f"dépôt du document chez DeepSeek échoué: {exc}") from exc
    if response.status_code >= 400:
        raise AiCallError(
            f"dépôt du document chez DeepSeek échoué: "
            f"{response.status_code} - {response.text[:300]}"
        )
    try:
        file_id = str(response.json()["id"])
    except (KeyError, TypeError, ValueError) as exc:
        raise AiCallError("réponse inattendue de la Files API DeepSeek") from exc
    return file_id


def upload_deepseek_document(config: AiConfig, attachment: Attachment) -> str:
    """Dépose un PDF chez DeepSeek (repli sur l'extraction texte si refusé)."""
    last_error: AiCallError | None = None
    for purpose in DEEPSEEK_FILE_PURPOSES:
        try:
            return _deepseek_upload(config, attachment, purpose)
        except AiCallError as exc:
            last_error = exc
    assert last_error is not None  # noqa: S101 - boucle non vide
    raise last_error


def delete_deepseek_file(config: AiConfig, file_id: str) -> None:
    """Supprime un fichier déposé chez DeepSeek (best effort)."""
    import httpx

    try:
        httpx.delete(
            f"{DEEPSEEK_BASE_URL}/files/{file_id}",
            headers=_deepseek_headers(config),
            timeout=30,
        )
    except (httpx.HTTPError, AiCallError):  # pragma: no cover - nettoyage best effort
        pass


def _deepseek_content(
    prompt: str, attachments: list[Attachment], file_ids: list[str]
) -> list[dict[str, Any]]:
    """Construit le contenu du message DeepSeek (texte + pièces jointes).

    L'API DeepSeek attend des parts plates : ``{"type": "file", "file_id": …}``
    pour un document déposé, ``{"type": "file", "file_data": …}`` pour une
    image.
    """
    parts: list[dict[str, Any]] = []
    for file_id in file_ids:
        parts.append({"type": "file", "file_id": file_id})
    for attachment in attachments:
        if attachment.media_type == "application/pdf":
            continue  # déjà déposé : référencé par son file_id
        parts.append({"type": "file", "file_data": attachment.data_url})
    parts.append({"type": "text", "text": prompt})
    return parts


def _claude_content(prompt: str, attachments: list[Attachment]) -> Any:
    """Construit le contenu du message Anthropic (texte + documents)."""
    if not attachments:
        return prompt
    parts: list[dict[str, Any]] = []
    for attachment in attachments:
        parts.append(
            {
                "type": "document",
                "source": {
                    "type": "base64",
                    "media_type": attachment.media_type,
                    "data": attachment.base64_data,
                },
            }
        )
    parts.append({"type": "text", "text": prompt})
    return parts


def call_deepseek(
    config: AiConfig, prompt: str, attachments: list[Attachment] | None = None
) -> str:
    """Appelle l'API DeepSeek (compatible OpenAI) et renvoie la réponse."""
    import httpx

    attachments = attachments or []
    file_ids: list[str] = []
    try:
        for attachment in attachments:
            if attachment.media_type == "application/pdf":
                file_ids.append(upload_deepseek_document(config, attachment))

        content: Any = (
            _deepseek_content(prompt, attachments, file_ids)
            if attachments
            else prompt
        )
        payload = {
            "model": config.deepseek_model,
            "messages": [{"role": "user", "content": content}],
            "response_format": {"type": "json_object"},
            "temperature": 0,
        }
        response = httpx.post(
            f"{DEEPSEEK_BASE_URL}/chat/completions",
            headers={**_deepseek_headers(config), "Content-Type": "application/json"},
            json=payload,
            timeout=300,
        )
    except httpx.HTTPError as exc:
        raise AiCallError(f"appel DeepSeek échoué: {exc}") from exc
    finally:
        for file_id in file_ids:
            delete_deepseek_file(config, file_id)

    if response.status_code >= 400:
        raise AiCallError(
            f"appel DeepSeek échoué: {response.status_code} - {response.text[:300]}"
        )
    try:
        return str(response.json()["choices"][0]["message"]["content"] or "")
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise AiCallError("réponse inattendue de l'API DeepSeek") from exc


def call_claude(
    config: AiConfig, prompt: str, attachments: list[Attachment] | None = None
) -> str:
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
            messages=[
                {
                    "role": "user",
                    "content": _claude_content(prompt, attachments or []),
                }
            ],
        )
    except Exception as exc:  # noqa: BLE001 - erreur traduite en erreur métier
        raise AiCallError(f"appel Claude échoué: {exc}") from exc
    return "".join(
        getattr(block, "text", "")
        for block in response.content
        if getattr(block, "type", "") == "text"
    )


def call_model(
    prompt: str,
    config: AiConfig,
    *,
    unsupported: str,
    attachments: list[Attachment] | None = None,
) -> str:
    """Appelle le fournisseur IA configuré et renvoie le texte de la réponse.

    Les pièces jointes (PDF, images…) sont transmises comme pièces jointes du
    message, et non injectées dans le prompt.
    """
    provider = (config.ai_provider or "").strip().lower()
    if provider == "deepseek":
        return call_deepseek(config, prompt, attachments)
    if provider == "claude":
        return call_claude(config, prompt, attachments)
    raise AiCallError(unsupported)
