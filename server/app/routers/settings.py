from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas.settings import AiSettingsOut, AiSettingsUpdate
from app.services.ai_settings import get_ai_config, save_ai_config

router = APIRouter(tags=["settings"])


def _to_out(config) -> AiSettingsOut:
    return AiSettingsOut(
        ai_provider=config.ai_provider,
        provider_label=config.provider_label,
        deepseek_api_key=config.deepseek_api_key,
        deepseek_model=config.deepseek_model,
        anthropic_api_key=config.anthropic_api_key,
        anthropic_model=config.anthropic_model,
        gemini_model=config.gemini_model,
        manual_ai_provider=config.manual_ai_provider,
        manual_provider_label=config.manual_provider_label,
        manual_model=config.manual_model,
    )


@router.get("/settings/ai", response_model=AiSettingsOut)
def read_ai_settings() -> AiSettingsOut:
    """Retourne la configuration IA courante (fournisseur, clés, modèles)."""
    return _to_out(get_ai_config())


@router.put("/settings/ai", response_model=AiSettingsOut)
def update_ai_settings(payload: AiSettingsUpdate) -> AiSettingsOut:
    """Enregistre la configuration IA choisie dans les paramètres."""
    values = payload.model_dump(exclude_unset=True)
    try:
        config = save_ai_config(values)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _to_out(config)
