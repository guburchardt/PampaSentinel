from collections.abc import Callable

from fastapi.testclient import TestClient

from app.main import app

Ler = Callable[[], list[dict[str, object]]]


def test_health_live_responde_ok() -> None:
    resposta = TestClient(app).get("/health/live")

    assert (resposta.status_code, resposta.json()) == (200, {"status": "ok"})


def test_app_real_usa_o_envelope_de_erro() -> None:
    assert TestClient(app).get("/api/nao-existe").json()["codigo"] == "nao_encontrado"


def test_ciclo_de_vida_loga_pronto_e_encerrado(linhas_de_log: Ler) -> None:
    with TestClient(app):
        pass

    eventos = [linha["event"] for linha in linhas_de_log() if linha["logger"] == "app.main"]

    assert eventos == ["pronto", "encerrado"]
