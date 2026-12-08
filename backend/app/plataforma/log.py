"""Log em JSON, uma linha por evento, no stdout. Dono dos campos e do que nunca entra no log.

De uma exceção saem o tipo e a pilha (arquivo, linha e função), sem a mensagem nem o código-fonte:
os dois podem carregar token, senha ou dado pessoal.
"""

import asyncio
import json
import logging
import re
import sys
import threading
import traceback
from types import TracebackType
from typing import Any

import structlog
from opentelemetry import trace
from structlog.typing import EventDict, Processor, WrappedLogger

# Última barreira, sobre a linha pronta: nome do header, credencial Bearer e JWT.
_PROIBIDO = re.compile(r"authorization|bearer\s+[\w.~+/=-]+|eyJ[\w-]+\.[\w-]*\.[\w-]*", re.IGNORECASE)


def ids_do_trace() -> tuple[str | None, str | None]:
    """trace_id (32 hex) e span_id (16 hex) do span corrente; None fora de um span."""
    contexto = trace.get_current_span().get_span_context()
    if not contexto.is_valid:
        return None, None
    return format(contexto.trace_id, "032x"), format(contexto.span_id, "016x")


def _contexto(servico: str) -> Processor:
    def adicionar(_: WrappedLogger, __: str, evento: EventDict) -> EventDict:
        evento["servico"] = servico
        evento["trace_id"], evento["span_id"] = ids_do_trace()
        return evento

    return adicionar


def _resumir_excecao(_: WrappedLogger, __: str, evento: EventDict) -> EventDict:
    info = evento.pop("exc_info", None)
    if isinstance(info, BaseException):
        info = (type(info), info, info.__traceback__)
    elif info and not isinstance(info, tuple):
        info = sys.exc_info()
    if info and info[0] is not None:
        evento["excecao"] = info[0].__name__
        evento["pilha"] = [f"{q.filename}:{q.lineno} {q.name}" for q in traceback.extract_tb(info[2])]
    return evento


def _renderizar(_: WrappedLogger, __: str, evento: EventDict) -> str:
    return _PROIBIDO.sub("[removido]", json.dumps(evento, ensure_ascii=False, default=repr))


def _excecao_nao_tratada(_: type[BaseException], valor: BaseException, __: TracebackType | None) -> None:
    logging.getLogger(__name__).critical("excecao_nao_tratada", exc_info=valor)


def _excecao_em_thread(args: threading.ExceptHookArgs) -> None:
    logging.getLogger(__name__).critical("excecao_nao_tratada", exc_info=args.exc_value)


def excecao_no_loop(_: asyncio.AbstractEventLoop, contexto: dict[str, Any]) -> None:
    """Handler do loop asyncio: o padrão escreve o repr da exceção, que pode ter dado sensível."""
    logging.getLogger(__name__).error("excecao_no_loop", exc_info=contexto.get("exception"))


def configurar_log(servico: str, nivel: str) -> None:
    """Manda para o stdout, em JSON, o structlog, o logging padrão, os avisos e o que não foi tratado."""
    comuns: list[Processor] = [
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True, key="timestamp"),
        _contexto(servico),
    ]
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            *comuns,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
    )
    saida = logging.StreamHandler(sys.stdout)
    saida.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=comuns,
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                _resumir_excecao,
                _renderizar,
            ],
        )
    )
    raiz = logging.getLogger()
    raiz.handlers = [saida]
    raiz.setLevel(nivel)
    _assumir_uvicorn()
    logging.captureWarnings(True)
    sys.excepthook = _excecao_nao_tratada
    threading.excepthook = _excecao_em_thread


def _assumir_uvicorn() -> None:
    for nome in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(nome)
        logger.handlers = []
        logger.propagate = True
    # sem handler e sem propagação, o uvicorn não escreve o log de acesso (ele traria a query string)
    acesso = logging.getLogger("uvicorn.access")
    acesso.handlers = []
    acesso.propagate = False
