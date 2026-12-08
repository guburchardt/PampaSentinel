"""GET /api/me no app real, sem substituir nada na fronteira do gate de autenticação."""

import time
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from identidade.emissor import ORG, SUB, Emissor, nova_chave

Ler = Callable[[], list[dict[str, object]]]
ORIGEM = "http://localhost:5173"


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_token_valido_devolve_o_usuario(cliente: TestClient, emissor: Emissor) -> None:
    resposta = cliente.get("/api/me", headers=_bearer(emissor.token()))

    assert resposta.status_code == 200
    assert resposta.json() == {
        "sub": SUB,
        "usuario": "operador.dev",
        "nome": "Operador de Dev",
        "papeis": ["operador"],
        "organizacao_id": ORG,
    }


@pytest.mark.parametrize("header", [None, "Basic dXNlcjpzZW5oYQ==", "Bearer", "Bearer ", "abc"])
def test_sem_credencial_bearer(cliente: TestClient, emissor: Emissor, header: str | None) -> None:
    resposta = cliente.get("/api/me", headers={"Authorization": header} if header else {})

    assert resposta.status_code == 401
    assert resposta.json()["codigo"] == "nao_autenticado"
    assert resposta.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "gerar",
    [
        lambda e: "abc",
        lambda e: e.token(chave=nova_chave()),
        lambda e: e.token(exp=int(time.time()) - 60),
        lambda e: e.token(aud="account"),
        lambda e: e.token(kid="outro"),
    ],
    ids=["abc", "chave_estranha", "expirado", "aud", "kid"],
)
def test_token_invalido(cliente: TestClient, emissor: Emissor, gerar: Callable[[Emissor], str]) -> None:
    resposta = cliente.get("/api/me", headers=_bearer(gerar(emissor)))

    assert resposta.status_code == 401
    assert resposta.json().keys() == {"codigo", "mensagem", "trace_id"}
    assert resposta.json()["codigo"] == "token_invalido"
    assert resposta.headers["www-authenticate"] == 'Bearer error="invalid_token"'


def test_log_diz_o_motivo_sem_token_nem_usuario(
    cliente: TestClient, emissor: Emissor, linhas_de_log: Ler
) -> None:
    token = emissor.token(aud="account")
    cliente.get("/api/me", headers=_bearer(token))
    cliente.get("/api/me", headers=_bearer(emissor.token()))

    linhas = linhas_de_log()
    (recusa,) = [linha for linha in linhas if linha["event"] == "token_recusado"]

    assert recusa["motivo"] == "aud"
    for proibido in (token, token.split(".")[1], "operador.dev", "Operador de Dev", SUB):
        assert proibido not in str(linhas)


def test_preflight_da_origem_do_front_e_aceito(cliente: TestClient) -> None:
    resposta = cliente.options(
        "/api/me",
        headers={
            "Origin": ORIGEM,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization",
        },
    )

    assert resposta.status_code == 200
    assert resposta.headers["access-control-allow-origin"] == ORIGEM
    assert resposta.headers["access-control-allow-methods"] == "GET"
    assert "access-control-allow-credentials" not in resposta.headers


def test_origem_fora_da_lista_nao_recebe_permissao(cliente: TestClient) -> None:
    origem = {"Origin": "http://evil.example"}
    preflight = cliente.options("/api/me", headers={**origem, "Access-Control-Request-Method": "GET"})

    assert "access-control-allow-origin" not in preflight.headers
    assert "access-control-allow-origin" not in cliente.get("/api/me", headers=origem).headers


def test_front_consegue_ler_o_401(cliente: TestClient) -> None:
    resposta = cliente.get("/api/me", headers={"Origin": ORIGEM})

    assert resposta.headers["access-control-allow-origin"] == ORIGEM
