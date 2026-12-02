from __future__ import annotations

import json
import logging
import re
from typing import Any, Protocol

from app.config import Settings
from app.schemas.elements import ENVIRONNEMENTS, MODES_POSE

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Tu es un ingénieur en signalétique. À partir de spécifications techniques "
    "brutes d'éléments de signalétique, tu dois déduire quatre champs normalisés. "
    "Réponds UNIQUEMENT avec un objet JSON valide de la forme "
    '{"items": [{"environnement": "...", "mode_pose": "...", '
    '"hauteur_pose_pmr_mm": 0, "est_modulable": true}]} '
    "dans le même ordre que les éléments fournis. "
    f"environnement doit être parmi {list(ENVIRONNEMENTS)}. "
    f"mode_pose doit être parmi {list(MODES_POSE)}. "
    "hauteur_pose_pmr_mm est un entier en millimètres ou null. "
    "est_modulable est un booléen. N'ajoute aucun texte hors du JSON."
)

FIELDS = ("environnement", "mode_pose", "hauteur_pose_pmr_mm", "est_modulable")


class AIEnricher(Protocol):
    def enrich(self, items: list[dict[str, Any]]) -> list[dict[str, Any]] | None:
        ...


def build_user_prompt(items: list[dict[str, Any]]) -> str:
    return json.dumps({"items": items}, ensure_ascii=False)


def _extract_json(content: str) -> Any:
    text = (content or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"(\{.*\}|\[.*\])", text, re.DOTALL)
        if not match:
            raise
        return json.loads(match.group(1))


def normalize_response(payload: Any, expected: int) -> list[dict[str, Any]] | None:
    if isinstance(payload, dict):
        payload = payload.get("items")
    if not isinstance(payload, list) or len(payload) != expected:
        return None
    normalized: list[dict[str, Any]] = []
    for entry in payload:
        if not isinstance(entry, dict):
            return None
        env = str(entry.get("environnement", "")).strip().upper()
        mode = str(entry.get("mode_pose", "")).strip().upper()
        if env not in ENVIRONNEMENTS or mode not in MODES_POSE:
            return None
        height = entry.get("hauteur_pose_pmr_mm")
        if height in ("", None):
            height = None
        else:
            try:
                height = int(float(height))
            except (TypeError, ValueError):
                return None
            height = max(0, min(3000, height))
        modulable = entry.get("est_modulable")
        if isinstance(modulable, str):
            modulable = modulable.strip().lower() in ("true", "1", "oui", "yes")
        else:
            modulable = bool(modulable)
        normalized.append(
            {
                "environnement": env,
                "mode_pose": mode,
                "hauteur_pose_pmr_mm": height,
                "est_modulable": modulable,
            }
        )
    return normalized


class DeepSeekEnricher:
    def __init__(self, api_key: str, model: str) -> None:
        from openai import OpenAI

        self.model = model
        self.client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")

    def enrich(self, items: list[dict[str, Any]]) -> list[dict[str, Any]] | None:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_user_prompt(items)},
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )
        content = response.choices[0].message.content or ""
        return normalize_response(_extract_json(content), len(items))


class ClaudeEnricher:
    def __init__(self, api_key: str, model: str) -> None:
        import anthropic

        self.model = model
        self.client = anthropic.Anthropic(api_key=api_key)

    def enrich(self, items: list[dict[str, Any]]) -> list[dict[str, Any]] | None:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": build_user_prompt(items)}],
        )
        parts = [block.text for block in response.content if getattr(block, "type", "") == "text"]
        return normalize_response(_extract_json("".join(parts)), len(items))


def build_enricher(settings: Settings) -> AIEnricher | None:
    """Construit l'enrichisseur IA selon le fournisseur configuré.

    Accepte `app.config.Settings` comme `app.services.ai_settings.AiConfig`
    (mêmes noms d'attributs). Le mode « manuel » ne dispose d'aucun client
    distant : aucun enrichissement n'est alors effectué.
    """
    provider = (settings.ai_provider or "").strip().lower()
    if provider == "manual":
        logger.info("Manual AI mode: deterministic fallback used")
        return None
    if provider == "deepseek" and settings.deepseek_api_key.strip():
        return DeepSeekEnricher(
            settings.deepseek_api_key.strip(), settings.deepseek_model
        )
    if provider == "claude" and settings.anthropic_api_key.strip():
        return ClaudeEnricher(settings.anthropic_api_key.strip(), settings.anthropic_model)
    if provider not in ("deepseek", "claude"):
        logger.warning("Unknown AI_PROVIDER %r, falling back to deterministic parsing", provider)
    return None
