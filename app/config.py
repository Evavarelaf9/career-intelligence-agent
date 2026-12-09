"""Configuração: variáveis de ambiente (segredos) + arquivos YAML (regras)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
STATE_DIR = ROOT / "state"


class Settings(BaseSettings):
    """Segredos e chaves vêm só do ambiente (GitHub Secrets ou .env local)."""

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-5-5"

    # IA gratuita: o GitHub Actions fornece o GITHUB_TOKEN; o workflow pede "models: read".
    github_token: str | None = None
    github_model: str = "openai/gpt-4.1-mini"

    notion_token: str | None = None
    notion_data_source_id: str = "4303475f-5618-81dd-8d00-000bd19a7124"
    notion_version: str = "2025-09-03"

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    email_from: str | None = None
    email_to: str | None = None

    timezone: str = "America/Sao_Paulo"
    http_timeout: float = 20.0
    max_ai_evaluations: int = 40

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


def load_yaml(name: str) -> dict[str, Any]:
    with open(CONFIG_DIR / name, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


@lru_cache
def settings() -> Settings:
    return Settings()
