import io
import json
import logging
import os
import sys
import threading
from collections.abc import Callable, Iterator

import pytest
from opentelemetry import trace
from opentelemetry.trace import NonRecordingSpan, SpanContext, TraceFlags

from app.plataforma.log import configurar_log

# a suíte nunca exporta para o Collector configurado no .env de quem a roda
os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"] = ""
# tudo que a suíte chama é local: um proxy herdado de quem a roda fica de fora (também nos subprocessos)
os.environ["NO_PROXY"] = os.environ["no_proxy"] = "localhost,127.0.0.1"

TRACE_ID = "0af7651916cd43dd8448eb211c80319c"
SPAN_ID = "b7ad6b7169203331"


@pytest.fixture
def linhas_de_log(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Iterator[Callable[[], list[dict[str, object]]]]:
    """Configura o log real sobre um buffer no lugar do stdout e devolve as linhas já decodificadas."""
    raiz = logging.getLogger()
    handlers, nivel = raiz.handlers[:], raiz.level
    ganchos = sys.excepthook, threading.excepthook
    saida = io.StringIO()
    with monkeypatch.context() as troca:
        troca.setattr(sys, "stdout", saida)
        configurar_log("pampasentinel-api", "INFO")

    def ler() -> list[dict[str, object]]:
        assert capsys.readouterr().err == ""
        return [json.loads(linha) for linha in saida.getvalue().splitlines()]

    yield ler
    raiz.handlers, sys.excepthook, threading.excepthook = handlers, *ganchos
    raiz.setLevel(nivel)
    logging.captureWarnings(False)


@pytest.fixture
def span() -> Iterator[None]:
    contexto = SpanContext(int(TRACE_ID, 16), int(SPAN_ID, 16), False, TraceFlags(TraceFlags.SAMPLED))
    with trace.use_span(NonRecordingSpan(contexto)):
        yield
