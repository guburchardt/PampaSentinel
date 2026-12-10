"""Formato de erro da API: codigo (estável, é o que o front lê), mensagem (para gente) e trace_id."""

from collections.abc import Mapping

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from opentelemetry import trace
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.plataforma.log import ids_do_trace

_ERROS = {
    404: ("nao_encontrado", "Recurso não encontrado."),
    405: ("metodo_nao_permitido", "Método não permitido."),
    500: ("erro_interno", "Erro interno."),
}
_OUTRO = ("erro_http", "Não foi possível atender a requisição.")


class ErroApi(HTTPException):
    """Erro de uma rota, com código e mensagem próprios."""

    def __init__(
        self, status: int, codigo: str, mensagem: str, headers: Mapping[str, str] | None = None
    ) -> None:
        super().__init__(status_code=status, headers=headers)
        self.codigo = codigo
        self.mensagem = mensagem


def _resposta(
    status: int, headers: Mapping[str, str] | None = None, erro: ErroApi | None = None
) -> JSONResponse:
    codigo, mensagem = (erro.codigo, erro.mensagem) if erro else _ERROS.get(status, _OUTRO)
    corpo = {"codigo": codigo, "mensagem": mensagem, "trace_id": ids_do_trace()[0]}
    return JSONResponse(corpo, status_code=status, headers=headers)


async def _erro_http(_: Request, erro: Exception) -> JSONResponse:
    assert isinstance(erro, HTTPException)
    proprio = erro if isinstance(erro, ErroApi) else None
    return _resposta(erro.status_code, erro.headers, proprio)


async def _erro_interno(_: Request, __: Exception) -> JSONResponse:
    # só responde pelo que quebrar num middleware de fora; o resto já saiu por _ErroInternoPorDentro
    return _resposta(500)


class _ErroInternoPorDentro:
    """Responde o 500 por dentro dos outros middlewares, para a resposta passar pelo CORS.

    A exceção segue adiante: o log dela é de quem está por fora.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        comecou = False

        async def anotar(mensagem: Message) -> None:
            nonlocal comecou
            comecou = True
            await send(mensagem)

        try:
            await self.app(scope, receive, anotar)
        except Exception as erro:
            if not comecou:
                # o span fecha quando a resposta sai: a falha entra nele antes
                trace.get_current_span().record_exception(erro)
                await _resposta(500)(scope, receive, send)
            raise


def registrar_erros(app: FastAPI) -> None:
    """Chame antes dos outros middlewares: o que entra depois fica por fora e vale para o 500."""
    app.add_middleware(_ErroInternoPorDentro)
    app.add_exception_handler(HTTPException, _erro_http)
    app.add_exception_handler(Exception, _erro_interno)
