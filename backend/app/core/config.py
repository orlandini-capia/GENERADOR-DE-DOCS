"""Configuración centralizada del backend mediante pydantic-settings y .env."""

from __future__ import annotations

from pathlib import Path
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


def _resolve_backend_path(raw_path: str | Path) -> Path:
    path = Path(raw_path)
    if not path.is_absolute():
        path = (BACKEND_DIR / path).resolve()
    return path


class Settings(BaseSettings):
    """Parámetros de configuración de base de datos, rutas y modelo Qwen3-1.7B."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/documentos_juridicos"
    )
    USE_AI: bool = Field(default=False)
    MODEL_NAME: str = Field(default="Qwen/Qwen3-1.7B")
    MAX_NEW_TOKENS: int = Field(default=280, ge=32, le=1024)
    MAX_RETRIES: int = Field(default=2, ge=1, le=5)
    LLM_TEMPERATURE: float = Field(default=0.35, ge=0.0, le=1.5)
    LLM_TOP_P: float = Field(default=0.9, ge=0.1, le=1.0)
    LLM_MIN_CHARS: int = Field(default=90, ge=20)
    LLM_MAX_CHARS: int = Field(default=1800, ge=200)
    LLM_MAX_WORDS: int = Field(default=260, ge=40)

    PLANTILLAS_DIR: Path = Field(default=Path("../plantillas/plantillas_word"))
    TEXTOS_DIR: Path = Field(default=Path("../data/textos"))
    OUTPUT_DIR: Path = Field(default=Path("../outputs"))

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        url = str(v).strip()
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+psycopg://", 1)
        return url

    @field_validator("PLANTILLAS_DIR", "TEXTOS_DIR", "OUTPUT_DIR", mode="before")
    @classmethod
    def resolve_dirs(cls, v: str | Path) -> Path:
        return _resolve_backend_path(v)


settings = Settings()
