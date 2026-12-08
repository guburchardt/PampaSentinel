"""Composition root da API."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.identidade.api import router as identidade
from app.plataforma import saude
from app.plataforma.config import Config
from app.plataforma.erros import registrar_erros
from app.plataforma.log import configurar_log, excecao_no_loop

config = Config()
configurar_log("pampasentinel-api", config.log_nivel)
log = structlog.get_logger(__name__)


@asynccontextmanager
async def _ciclo_de_vida(_: FastAPI) -> AsyncIterator[None]:
    asyncio.get_running_loop().set_exception_handler(excecao_no_loop)
    log.info("pronto")
    yield
    log.info("encerrado")


app = FastAPI(title="PampaSentinel", lifespan=_ciclo_de_vida)
registrar_erros(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.lista_de_origens_cors,
    allow_methods=["GET"],
    allow_headers=["Authorization", "Content-Type"],
    allow_credentials=False,
)
app.include_router(identidade)


@app.get("/health/live")
async def vivo() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(saude.criar_router(config))
