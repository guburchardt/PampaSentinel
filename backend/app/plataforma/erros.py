"""Formato de erro da API: codigo (estável, é o que o front lê), mensagem (para gente) e trace_id."""

from collections.abc import Mapping

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.plataforma.log import ids_do_trace

_ERROS = {
    404: ("nao_encontrado", "Recurso não encontrado."),
    405: ("metodo_nao_permitido", "Método não permitido."),
    500: ("erro_interno", "Erro interno."),
}
_OUTRO = ("erro_http", "Não foi possível atender a requisição.")


def _resposta(status: int, headers: Mapping[str, str] | None = None) -> JSONResponse:
    codigo, mensagem = _ERROS.get(status, _OUTRO)
    corpo = {"codigo": codigo, "mensagem": mensagem, "trace_id": ids_do_trace()[0]}
    return JSONResponse(corpo, status_code=status, headers=headers)


async def _erro_http(_: Request, erro: Exception) -> JSONResponse:
    assert isinstance(erro, HTTPException)
    return _resposta(erro.status_code, erro.headers)


async def _erro_interno(_: Request, __: Exception) -> JSONResponse:
    # o log da exceção é do servidor (uvicorn.error), que a recebe de volta depois desta resposta
    return _resposta(500)


def registrar_erros(app: FastAPI) -> None:
    app.add_exception_handler(HTTPException, _erro_http)
    app.add_exception_handler(Exception, _erro_interno)
