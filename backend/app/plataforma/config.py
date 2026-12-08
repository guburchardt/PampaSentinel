"""Configuração por ambiente. O .env fica na raiz do repo; cada campo tem a sua linha no .env.example."""

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ARQUIVO_ENV = Path(__file__).resolve().parents[3] / ".env"


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=ARQUIVO_ENV, extra="ignore", hide_input_in_errors=True)

    log_nivel: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
