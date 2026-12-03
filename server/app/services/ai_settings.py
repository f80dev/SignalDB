"""Configuration IA persistée côté serveur (choix du fournisseur d'IA).

Les valeurs sont stockées dans un fichier JSON sous le dossier de stockage afin
d'éviter une migration de base de données. Les variables d'environnement
(`.env`) servent de valeurs par défaut : le fichier n'écrase que ce qui a été
explicitement enregistré depuis l'interface « Paramètres ».

Fournisseurs supportés :
- ``deepseek`` : appel direct à l'API DeepSeek ;
- ``claude``   : appel direct à l'API Anthropic ;
- ``manual``   : aucun appel serveur, l'utilisateur copie le prompt dans le
  presse-papier et colle la réponse dans l'application.
"""

from __future__ import annotations

import json
import logging
import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

from app.config import settings

logger = logging.getLogger(__name__)

AiProvider = Literal["deepseek", "claude", "manual"]
AI_PROVIDERS: tuple[AiProvider, ...] = ("deepseek", "claude", "manual")

PROVIDER_LABELS: dict[str, str] = {
    "deepseek": "DeepSeek",
    "claude": "Claude",
    "manual": "Copier / coller manuellement",
}


@dataclass
class AiConfig:
    """Configuration IA effective.

    Les noms d'attributs reprennent ceux de ``app.config.Settings`` pour que
    ``ai_service.build_enricher`` accepte indifféremment les deux.
    """

    ai_provider: AiProvider = "deepseek"
    deepseek_api_key: str = ""
    deepseek_model: str = "deepseek-chat"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-sonnet-latest"

    @property
    def provider_label(self) -> str:
        return PROVIDER_LABELS.get(self.ai_provider, self.ai_provider)


def storage_dir() -> Path:
    """Dossier de stockage de la configuration IA (surchargeable en test)."""
    return settings.storage_path


def _config_path() -> Path:
    return storage_dir() / "ai_settings.json"


def _env_defaults() -> AiConfig:
    provider = (settings.ai_provider or "deepseek").strip().lower()
    if provider not in AI_PROVIDERS:
        provider = "deepseek"
    return AiConfig(
        ai_provider=provider,  # type: ignore[arg-type]
        deepseek_api_key=(settings.deepseek_api_key or "").strip(),
        deepseek_model=(settings.deepseek_model or "deepseek-chat").strip(),
        anthropic_api_key=(settings.anthropic_api_key or "").strip(),
        anthropic_model=(settings.anthropic_model or "claude-3-5-sonnet-latest").strip(),
    )


_lock = threading.RLock()
_cache: AiConfig | None = None


def _read_file() -> dict[str, Any]:
    path = _config_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Configuration IA illisible (%s), retour aux valeurs .env", exc)
        return {}
    return data if isinstance(data, dict) else {}


def get_ai_config() -> AiConfig:
    """Retourne la configuration IA effective (fichier puis valeurs d'env)."""
    global _cache
    with _lock:
        if _cache is not None:
            return _cache
        defaults = _env_defaults()
        stored = _read_file()
        provider = str(stored.get("ai_provider", defaults.ai_provider)).strip().lower()
        if provider not in AI_PROVIDERS:
            provider = defaults.ai_provider
        config = AiConfig(
            ai_provider=provider,  # type: ignore[arg-type]
            deepseek_api_key=str(
                stored.get("deepseek_api_key", defaults.deepseek_api_key) or ""
            ).strip(),
            deepseek_model=str(
                stored.get("deepseek_model", defaults.deepseek_model) or ""
            ).strip()
            or defaults.deepseek_model,
            anthropic_api_key=str(
                stored.get("anthropic_api_key", defaults.anthropic_api_key) or ""
            ).strip(),
            anthropic_model=str(
                stored.get("anthropic_model", defaults.anthropic_model) or ""
            ).strip()
            or defaults.anthropic_model,
        )
        _cache = config
        return config


def save_ai_config(values: dict[str, Any]) -> AiConfig:
    """Enregistre la configuration IA fournie et la recharge."""
    global _cache
    with _lock:
        current = get_ai_config()
        provider = str(values.get("ai_provider", current.ai_provider)).strip().lower()
        if provider not in AI_PROVIDERS:
            raise ValueError(f"fournisseur IA inconnu : {provider!r}")
        config = AiConfig(
            ai_provider=provider,  # type: ignore[arg-type]
            deepseek_api_key=str(
                values.get("deepseek_api_key", current.deepseek_api_key) or ""
            ).strip(),
            deepseek_model=str(
                values.get("deepseek_model", current.deepseek_model) or ""
            ).strip()
            or "deepseek-chat",
            anthropic_api_key=str(
                values.get("anthropic_api_key", current.anthropic_api_key) or ""
            ).strip(),
            anthropic_model=str(
                values.get("anthropic_model", current.anthropic_model) or ""
            ).strip()
            or "claude-3-5-sonnet-latest",
        )
        path = _config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(asdict(config), indent=2, ensure_ascii=False), encoding="utf-8"
        )
        _cache = config
        return config


def reset_cache() -> None:
    """Invalide le cache (tests)."""
    global _cache
    with _lock:
        _cache = None
