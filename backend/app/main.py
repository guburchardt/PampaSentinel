"""Composition root da API."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import structlog
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.identidade import Principal, principal_atual
from app.identidade.api import router as identidade
from app.plataforma import saude
from app.plataforma.config import Config
from app.plataforma.erros import registrar_erros
from app.plataforma.log import configurar_log, excecao_no_loop
from app.plataforma.telemetria import instrumentar, marcar_usuario

SERVICO = "pampasentinel-api"

config = Config()
configurar_log(SERVICO, config.log_nivel)
log = structlog.get_logger(__name__)


@asynccontextmanager
async def _ciclo_de_vida(_: FastAPI) -> AsyncIterator[None]:
    asyncio.get_running_loop().set_exception_handler(excecao_no_loop)
    log.info("pronto")
    yield
    log.info("encerrado")
    # depois da última linha, para ela também ser enviada
    desligar_telemetria()


async def _marcar_quem_chamou(
    request: Request, principal: Annotated[Principal, Depends(principal_atual)]
) -> None:
    # o FastAPI resolve principal_atual uma vez por requisição: não valida o token de novo
    marcar_usuario(request, principal.sub)


app = FastAPI(title="PampaSentinel", lifespan=_ciclo_de_vida)
registrar_erros(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.lista_de_origens_cors,
    allow_methods=["GET"],
    allow_headers=["Authorization", "Content-Type"],
    allow_credentials=False,
)
# router com rota protegida entra com esta dependência, para o log dizer quem chamou
app.include_router(identidade, dependencies=[Depends(_marcar_quem_chamou)])
desligar_telemetria = instrumentar(app, SERVICO, config.otel_exporter_otlp_endpoint)


@app.get("/health/live")
async def vivo() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(saude.criar_router(config))
