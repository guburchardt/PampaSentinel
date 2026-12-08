"""Dependência das rotas protegidas e GET /api/me."""

from functools import lru_cache
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.identidade.principal import Principal, principal_das_claims
from app.identidade.token import TokenRecusado, ValidadorDeToken
from app.plataforma.config import Config
from app.plataforma.erros import ErroApi

log = structlog.get_logger(__name__)
router = APIRouter()
_bearer = HTTPBearer(auto_error=False)


@lru_cache
def validador() -> ValidadorDeToken:
    """Um por processo: é nele que as chaves do JWKS ficam em memória."""
    config = Config()
    return ValidadorDeToken(config.oidc_jwks_url, config.oidc_issuer, config.oidc_audience)


# def, e não async: a busca do JWKS é bloqueante, e o FastAPI a roda no pool de threads
def principal_atual(
    credencial: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Principal:
    if credencial is None:
        raise ErroApi(401, "nao_autenticado", "Faça login para continuar.", {"WWW-Authenticate": "Bearer"})
    try:
        claims = validador().validar(credencial.credentials)
    except TokenRecusado as recusa:
        log.warning("token_recusado", motivo=recusa.motivo)
        desafio = {"WWW-Authenticate": 'Bearer error="invalid_token"'}
        raise ErroApi(401, "token_invalido", "Sessão inválida ou expirada.", desafio) from None
    return principal_das_claims(claims)


@router.get("/api/me")
async def eu(principal: Annotated[Principal, Depends(principal_atual)]) -> Principal:
    return principal
