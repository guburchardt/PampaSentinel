"""Ciclo de vida do worker e do scheduler: conectar no RabbitMQ, ficar de pé e encerrar limpo.

SIGTERM ou SIGINT encerram com código 0, também no meio da conexão.
"""

import asyncio
import signal

import structlog
from aio_pika.connection import make_url
from aio_pika.robust_connection import RobustConnection

from app.plataforma.config import Config
from app.plataforma.log import configurar_log, excecao_no_loop

ESPERA_INICIAL_S = 1
ESPERA_MAXIMA_S = 10
LIMITE_DA_TENTATIVA_S = 10

log = structlog.get_logger(__name__)


async def _conectar(config: Config) -> RobustConnection:
    """Tenta até conseguir. Depois de conectada, é a própria conexão que se refaz se cair.

    Monta a conexão aqui, e não com connect_robust, para ter o que fechar quando a tentativa é
    interrompida: sem o close, a tarefa interna de reconexão sobrevive e o processo não termina.
    """
    url = make_url(
        host=config.rabbitmq_host,
        port=config.rabbitmq_porta,
        virtualhost=config.rabbitmq_vhost,
        login=config.rabbitmq_usuario,
        password=config.rabbitmq_senha.get_secret_value(),
    )
    espera = ESPERA_INICIAL_S
    while True:
        conexao = RobustConnection(url)
        try:
            async with asyncio.timeout(LIMITE_DA_TENTATIVA_S):
                await conexao.connect()
            return conexao
        except BaseException as erro:
            await conexao.close()
            if not isinstance(erro, Exception):
                raise
            log.warning("rabbitmq_indisponivel", nova_tentativa_em_s=espera, exc_info=erro)
        await asyncio.sleep(espera)
        espera = min(espera * 2, ESPERA_MAXIMA_S)


async def _rodar(config: Config) -> None:
    loop = asyncio.get_running_loop()
    loop.set_exception_handler(excecao_no_loop)
    parar = asyncio.Event()
    for sinal in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sinal, parar.set)

    conectando = asyncio.create_task(_conectar(config))
    parando = asyncio.create_task(parar.wait())
    await asyncio.wait({conectando, parando}, return_when=asyncio.FIRST_COMPLETED)
    if conectando.done():
        log.info("pronto", rabbitmq="conectado")
        await parando
        await conectando.result().close()
    else:
        conectando.cancel()
        await asyncio.wait({conectando})
    log.info("encerrado")


def executar(servico: str) -> None:
    """Roda até o sinal de parada; quando volta, o processo sai com 0."""
    config = Config()
    configurar_log(servico, config.log_nivel)
    asyncio.run(_rodar(config))
