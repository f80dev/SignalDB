from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

AiProvider = Literal["deepseek", "claude", "manual"]
ManualAiProvider = Literal["deepseek", "claude", "gemini"]


class AiSettingsOut(BaseModel):
    ai_provider: AiProvider
    provider_label: str
    deepseek_api_key: str
    deepseek_model: str
    anthropic_api_key: str
    anthropic_model: str
    gemini_model: str
    manual_ai_provider: ManualAiProvider
    manual_provider_label: str
    manual_model: str


class AiSettingsUpdate(BaseModel):
    ai_provider: AiProvider | None = None
    deepseek_api_key: str | None = Field(default=None, max_length=500)
    deepseek_model: str | None = Field(default=None, max_length=120)
    anthropic_api_key: str | None = Field(default=None, max_length=500)
    anthropic_model: str | None = Field(default=None, max_length=120)
    gemini_model: str | None = Field(default=None, max_length=120)
    manual_ai_provider: ManualAiProvider | None = None
