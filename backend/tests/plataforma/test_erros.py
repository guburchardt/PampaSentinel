from collections.abc import Iterator

import pytest
from conftest import TRACE_ID
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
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


def test_500_tem_mensagem_legivel_no_envelope(cliente: TestClient) -> None:
    mensagem = cliente.get("/quebra").json()["mensagem"]

    assert isinstance(mensagem, str) and mensagem.strip()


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


def test_falha_depois_de_comecar_a_resposta_nao_manda_outra_por_cima() -> None:
    app = FastAPI()
    registrar_erros(app)

    def partes() -> Iterator[str]:
        yield "inicio"
        raise RuntimeError("quebrou no meio")

    @app.get("/fluxo")
    def fluxo() -> StreamingResponse:
        return StreamingResponse(partes())

    # a exceção que chega ao servidor é a original, não a de um segundo http.response.start
    with pytest.raises(RuntimeError, match="quebrou no meio"):
        TestClient(app).get("/fluxo")
