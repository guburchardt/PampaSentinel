import asyncio
import base64
import logging
import sys
import threading
import warnings
from collections.abc import Callable

import pytest
import structlog
from conftest import SPAN_ID, TRACE_ID

from app.plataforma.log import excecao_no_loop

Ler = Callable[[], list[dict[str, object]]]
SEGREDO = "senha-super-secreta"


def _falhar() -> None:
    raise ValueError(SEGREDO)


def test_linha_tem_os_campos_fixos_e_trace_nulo_fora_de_span(linhas_de_log: Ler) -> None:
    structlog.get_logger("app.teste").info("pronto", rabbitmq="conectado")

    (linha,) = linhas_de_log()

    assert linha.pop("timestamp").endswith("Z")  # type: ignore[union-attr]
    assert linha == {
        "event": "pronto",
        "level": "info",
        "logger": "app.teste",
        "servico": "pampasentinel-api",
        "trace_id": None,
        "span_id": None,
        "rabbitmq": "conectado",
    }


def test_dentro_de_span_leva_trace_id_e_span_id(linhas_de_log: Ler, span: None) -> None:
    structlog.get_logger("app.teste").info("evento")
    logging.getLogger("biblioteca").warning("aviso %s", "formatado")

    linhas = linhas_de_log()

    assert [(item["trace_id"], item["span_id"]) for item in linhas] == [(TRACE_ID, SPAN_ID)] * 2
    assert linhas[1]["event"] == "aviso formatado"


def test_nivel_abaixo_do_configurado_nao_sai(linhas_de_log: Ler) -> None:
    structlog.get_logger("app.teste").debug("detalhe")

    assert linhas_de_log() == []


def test_excecao_sai_sem_mensagem_e_sem_codigo_fonte(linhas_de_log: Ler) -> None:
    try:
        _falhar()
    except ValueError as erro:
        structlog.get_logger("app.teste").error("falhou", exc_info=erro)
        structlog.get_logger("app.teste").exception("falhou")
        logging.getLogger("biblioteca").exception("falhou")
        structlog.get_logger("app.teste").error("falhou", exc_info=True)

    linhas = linhas_de_log()

    assert len(linhas) == 4

    for linha in linhas:
        assert linha["excecao"] == "ValueError"
        assert str(linha["pilha"]).count("_falhar") == 1
        assert SEGREDO not in str(linha)
        assert "raise" not in str(linha)


def test_header_e_token_sao_removidos_de_qualquer_campo(linhas_de_log: Ler) -> None:
    # montado aqui: um JWT escrito no arquivo faz o gitleaks acusar (SEG-R1-C4-1)
    partes = (b'{"alg":"RS256"}', b'{"sub":"1"}')
    token = ".".join([*(base64.urlsafe_b64encode(p).decode().rstrip("=") for p in partes), "assinatura"])
    assert token.startswith("eyJ")

    structlog.get_logger("app.teste").info(
        "AUTHORIZATION recusada", detalhe={"Authorization": f"Bearer {token}"}, solto=token
    )

    (linha,) = linhas_de_log()
    texto = str(linha).lower()

    assert "authorization" not in texto
    assert "eyj" not in texto
    assert "bearer " not in texto


def test_aviso_do_python_vira_linha_json(linhas_de_log: Ler) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("always")
        logging.captureWarnings(True)
        warnings.warn("obsoleto", DeprecationWarning, stacklevel=1)

    (linha,) = linhas_de_log()

    assert linha["logger"] == "py.warnings"


def test_excecao_nao_tratada_no_processo_na_thread_e_no_loop(linhas_de_log: Ler) -> None:
    try:
        _falhar()
    except ValueError as erro:
        sys.excepthook(ValueError, erro, erro.__traceback__)
        loop = asyncio.new_event_loop()
        excecao_no_loop(loop, {"message": SEGREDO, "exception": erro})
        loop.close()
    thread = threading.Thread(target=_falhar)
    thread.start()
    thread.join()

    linhas = linhas_de_log()

    assert [item["event"] for item in linhas] == [
        "excecao_nao_tratada",
        "excecao_no_loop",
        "excecao_nao_tratada",
    ]
    assert all(item["excecao"] == "ValueError" for item in linhas)
    assert SEGREDO not in str(linhas)


def test_log_de_acesso_do_uvicorn_fica_desligado(linhas_de_log: Ler) -> None:
    logging.getLogger("uvicorn.access").info('"GET /api/me?token=abc HTTP/1.1" 200')
    logging.getLogger("uvicorn.error").info("Started")

    assert [item["logger"] for item in linhas_de_log()] == ["uvicorn.error"]


def test_uvicorn_error_respeita_log_nivel_warning(monkeypatch: pytest.MonkeyPatch) -> None:
    import io
    import json

    from app.plataforma.log import configurar_log

    uvicorn_err = logging.getLogger("uvicorn.error")
    nivel_anterior = uvicorn_err.level
    raiz = logging.getLogger()
    handlers_ant, nivel_ant = raiz.handlers[:], raiz.level
    saida = io.StringIO()
    try:
        uvicorn_err.setLevel(logging.INFO)
        with monkeypatch.context() as troca:
            troca.setattr(sys, "stdout", saida)
            configurar_log("pampasentinel-api", "WARNING")
        uvicorn_err.info("Started server process")
        linhas = [json.loads(linha) for linha in saida.getvalue().splitlines()]
        assert linhas == []
    finally:
        uvicorn_err.setLevel(nivel_anterior)
        raiz.handlers = handlers_ant
        raiz.setLevel(nivel_ant)
