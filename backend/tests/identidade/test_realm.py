"""O realm do compose recusa o que o client pampasentinel-web não pode fazer (D18): sem PKCE, grant de senha e
redirect fora da lista. Pede o Keycloak do compose no ar."""

from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from app.plataforma.config import Config

CLIENT = "pampasentinel-web"
CALLBACK = "http://localhost:5173/callback"


@pytest.fixture(scope="module")
def oidc() -> str:
    return f"{Config().oidc_issuer}/protocol/openid-connect"


def _auth(oidc: str, **extra: str) -> httpx.Response:
    pedido = {"response_type": "code", "client_id": CLIENT, "redirect_uri": CALLBACK, "scope": "openid"}
    return httpx.get(f"{oidc}/auth", params=pedido | extra, timeout=10)


def test_auth_sem_code_challenge_e_recusado(oidc: str) -> None:
    resposta = _auth(oidc, state="x")

    assert resposta.status_code == 302
    erro = parse_qs(urlsplit(resposta.headers["location"]).query)
    assert erro["error"] == ["invalid_request"]


def test_grant_de_senha_e_recusado(oidc: str) -> None:
    dados = {"grant_type": "password", "client_id": CLIENT, "username": "x", "password": "x"}
    resposta = httpx.post(f"{oidc}/token", data=dados, timeout=10)

    assert resposta.status_code == 400
    assert resposta.json()["error"] == "unauthorized_client"


def test_redirect_fora_da_lista_e_recusado(oidc: str) -> None:
    desafio = {"code_challenge": "a" * 43, "code_challenge_method": "S256"}
    resposta = _auth(oidc, redirect_uri="http://evil.example/cb", **desafio)

    assert resposta.status_code == 400
