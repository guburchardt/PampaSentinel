import pytest
from conftest import TRACE_ID
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.plataforma.erros import ErroApi, registrar_erros


@pytest.fixture
def cliente() -> TestClient:
    app = FastAPI()
    registrar_erros(app)

    @app.get("/quebra")
    def quebra() -> None:
        raise RuntimeError("detalhe interno")

    @app.get("/recusa")
    def recusa() -> None:
        raise HTTPException(418, detail="detalhe interno", headers={"X-Motivo": "teste"})

    @app.get("/proprio")
    def proprio() -> None:
        raise ErroApi(401, "codigo_proprio", "Mensagem própria.", {"WWW-Authenticate": "Bearer"})

    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize(
    ("metodo", "caminho", "status", "codigo"),
    [
        ("GET", "/nao-existe", 404, "nao_encontrado"),
        ("POST", "/quebra", 405, "metodo_nao_permitido"),
        ("GET", "/quebra", 500, "erro_interno"),
        ("GET", "/recusa", 418, "erro_http"),
    ],
)
def test_erro_sai_no_envelope_sem_detalhe_interno(
    cliente: TestClient, metodo: str, caminho: str, status: int, codigo: str
) -> None:
    resposta = cliente.request(metodo, caminho)

    assert resposta.status_code == status
    assert resposta.json().keys() == {"codigo", "mensagem", "trace_id"}
    assert resposta.json()["codigo"] == codigo
    assert "detalhe interno" not in resposta.text


def test_headers_do_erro_sao_preservados(cliente: TestClient) -> None:
    assert cliente.get("/recusa").headers["x-motivo"] == "teste"
    assert cliente.post("/quebra").headers["allow"] == "GET"


def test_trace_id_do_span_vai_no_corpo(cliente: TestClient, span: None) -> None:
    assert cliente.get("/nao-existe").json()["trace_id"] == TRACE_ID


def test_erro_com_codigo_proprio(cliente: TestClient) -> None:
    resposta = cliente.get("/proprio")

    assert resposta.status_code == 401
    assert resposta.json() == {"codigo": "codigo_proprio", "mensagem": "Mensagem própria.", "trace_id": None}
    assert resposta.headers["www-authenticate"] == "Bearer"
