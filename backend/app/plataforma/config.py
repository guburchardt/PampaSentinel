"""Configuração por ambiente. O .env fica na raiz do repo; cada campo tem a sua linha no .env.example."""

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ARQUIVO_ENV = Path(__file__).resolve().parents[3] / ".env"


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=ARQUIVO_ENV, extra="ignore", hide_input_in_errors=True)

    log_nivel: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    # sem padrão de propósito: sem eles a API não sobe
    oidc_issuer: str = Field(min_length=1)
    oidc_audience: str = Field(min_length=1)
    oidc_jwks_url: str = Field(min_length=1)
    cors_origens: str = Field(min_length=1)

    rabbitmq_host: str = Field(min_length=1)
    rabbitmq_porta: int
    rabbitmq_vhost: str = Field(min_length=1)
    rabbitmq_usuario: str = Field(min_length=1)
    rabbitmq_senha: SecretStr = Field(min_length=1)
    redis_host: str = Field(min_length=1)
    redis_porta: int
    redis_senha: SecretStr = Field(min_length=1)

    db_host: str = Field(min_length=1)
    db_porta: int
    db_nome: str = Field(min_length=1)
    db_app_senha: SecretStr = Field(min_length=1)
    # só a migração usa; os processos da aplicação sobem sem ela
    db_admin_senha: SecretStr = SecretStr("")

    # vazio: nada é exportado, e o trace_id continua no log
    otel_exporter_otlp_endpoint: str = ""

    @property
    def lista_de_origens_cors(self) -> list[str]:
        return [origem.strip() for origem in self.cors_origens.split(",") if origem.strip()]
