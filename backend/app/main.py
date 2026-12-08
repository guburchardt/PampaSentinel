"""Composition root da API."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from app.plataforma.config import Config
from app.plataforma.erros import registrar_erros
from app.plataforma.log import configurar_log, excecao_no_loop

configurar_log("pampasentinel-api", Config().log_nivel)
log = structlog.get_logger(__name__)


@asynccontextmanager
async def _ciclo_de_vida(_: FastAPI) -> AsyncIterator[None]:
    asyncio.get_running_loop().set_exception_handler(excecao_no_loop)
    log.info("pronto")
    yield
    log.info("encerrado")


app = FastAPI(title="PampaSentinel", lifespan=_ciclo_de_vida)
registrar_erros(app)


@app.get("/health/live")
async def vivo() -> dict[str, str]:
    return {"status": "ok"}
