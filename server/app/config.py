from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVER_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(SERVER_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = (
        "postgresql+psycopg://hhoareau@192.168.10.26:5432/signaldb"
    )
    test_database_url: str | None = None
    storage_dir: str = "../storage"
    api_base_url: str = "http://localhost:8000"

    ai_provider: str = "deepseek"
    deepseek_api_key: str = ""
    deepseek_model: str = "deepseek-chat"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-sonnet-latest"
    gemini_model: str = "gemini-2.5-flash"

    # Moteur IA lancé en mode copier / coller (prompt copié depuis le dialogue).
    manual_ai_provider: str = "deepseek"

    pdf_render_dpi: int = 300
    cors_origins_raw: str = Field(
        default="http://localhost:4200", validation_alias="CORS_ORIGINS"
    )
    max_pdf_mb: int = 100
    max_pdf_pages: int = 200
    max_yaml_mb: int = 5

    # Analyse d'image (extraction des paramètres d'un élément photographié).
    # vision_provider : "claude" | "openai" | "gemini" | "" (désactivé).
    # "openai" couvre toute API compatible OpenAI (xAI, DashScope/Qwen-VL,
    # vLLM, Ollama…) via vision_base_url.
    vision_provider: str = ""
    vision_api_key: str = ""
    vision_model: str = ""
    vision_base_url: str = ""
    max_image_mb: int = 8

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins_raw.split(",")
            if origin.strip()
        ]

    @property
    def database_uri(self) -> str:
        return self.test_database_url or self.database_url

    @property
    def storage_path(self) -> Path:
        path = Path(self.storage_dir)
        if not path.is_absolute():
            path = (SERVER_DIR / path).resolve()
        return path

    def ensure_storage(self) -> None:
        for sub in ("pdfs", "plans", "thumbs"):
            (self.storage_path / sub).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
