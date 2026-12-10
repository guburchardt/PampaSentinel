"""O que é estar pronto: Postgres, RabbitMQ e Redis respondendo agora (GET /health/ready).

Cada verificação abre a própria conexão, sem pool, cache nem estado: a dependência que volta aparece na
hora. O corpo só diz ok ou falha; o erro vai para o log.
"""

import asyncio
from collections.abc import Coroutine
from typing import Any

import aio_pika
import structlog
from fastapi import APIRouter, Response
from psycopg import AsyncConnection
from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff

from app.plataforma.config import Config
from app.plataforma.db import USUARIO_DA_APLICACAO

# para a verificação inteira (conectar e operar); as três rodam em paralelo e a resposta sai em menos de 5 s
LIMITE_S = 2

log = structlog.get_logger(__name__)
_largadas: set[asyncio.Task[None]] = set()


async def _postgres(config: Config) -> None:
    async with await AsyncConnection.connect(
        host=config.db_host,
        port=config.db_porta,
        dbname=config.db_nome,
        user=USUARIO_DA_APLICACAO,
        password=config.db_app_senha.get_secret_value(),
        connect_timeout=LIMITE_S,
        autocommit=True,
    ) as conexao:
        await conexao.execute("SELECT 1")


async def _rabbitmq(config: Config) -> None:
    async with await aio_pika.connect(
        host=config.rabbitmq_host,
        port=config.rabbitmq_porta,
        virtualhost=config.rabbitmq_vhost,
        login=config.rabbitmq_usuario,
        password=config.rabbitmq_senha.get_secret_value(),
    ):
        pass


async def _redis(config: Config) -> None:
    async with Redis(
        host=config.redis_host,
        port=config.redis_porta,
        password=config.redis_senha.get_secret_value(),
        retry=Retry(NoBackoff(), 0),
    ) as redis:
        await redis.ping()


def _largar(tarefa: asyncio.Task[None]) -> None:
    """Cancela sem esperar: cancelado no meio da consulta, o psycopg ainda tenta avisar o servidor
    travado por até 10 s, e a resposta não pode esperar por isso."""
    _largadas.add(tarefa)
    tarefa.add_done_callback(_recolher)
    tarefa.cancel()


def _recolher(tarefa: asyncio.Task[None]) -> None:
    _largadas.discard(tarefa)
    if not tarefa.cancelled():
        tarefa.exception()  # lida aqui, para o loop não registrar como exceção perdida


async def _estado(dependencia: str, verificacao: Coroutine[Any, Any, None]) -> str:
    tarefa = asyncio.create_task(verificacao)
    prontas, _ = await asyncio.wait({tarefa}, timeout=LIMITE_S)
    if not prontas:
        _largar(tarefa)
    erro = tarefa.exception() if prontas else TimeoutError()
    if erro is None:
        return "ok"
    log.warning("dependencia_indisponivel", dependencia=dependencia, exc_info=erro)
    return "falha"


def criar_router(config: Config) -> APIRouter:
    router = APIRouter()

    @router.get("/health/ready")
    async def pronto(resposta: Response) -> dict[str, object]:
        verificacoes = {"postgres": _postgres, "rabbitmq": _rabbitmq, "redis": _redis}
        estados = await asyncio.gather(*(_estado(nome, v(config)) for nome, v in verificacoes.items()))
        dependencias = dict(zip(verificacoes, estados, strict=True))
        tudo_ok = set(estados) == {"ok"}
        resposta.status_code = 200 if tudo_ok else 503
        return {"status": "ok" if tudo_ok else "indisponivel", "dependencias": dependencias}

    return router
