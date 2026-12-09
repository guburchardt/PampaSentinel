"""OpenTelemetry da API: trace, métrica por rota, log por OTLP e a linha http_requisicao.

Para o Collector sai só o que as listas daqui permitem: sozinha, a instrumentação mandaria a URL com a
query string, a mensagem da exceção e o header Host.
"""

import hashlib
import time
from collections.abc import Callable, Sequence
from http import HTTPMethod

import structlog
from fastapi import FastAPI, Request
from opentelemetry.context import Context, get_current
from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.metrics import MeterProvider, NoOpMeterProvider
from opentelemetry.propagate import set_global_textmap
from opentelemetry.propagators.textmap import (
    CarrierT,
    Getter,
    Setter,
    TextMapPropagator,
    default_getter,
    default_setter,
)
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import AlwaysOffExemplarFilter
from opentelemetry.sdk.metrics import MeterProvider as MeterProviderDoSdk
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.metrics.view import View
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import Event, ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import SpanContext, TraceState
from opentelemetry.trace.status import Status
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.plataforma.log import enviar_log_por_otlp

ATRIBUTOS_DO_SPAN = {"http.method", "http.route", "http.status_code", "http.scheme", "http.flavor"}
# http.target, na métrica, é o modelo da rota; requisição sem rota não o tem
ATRIBUTOS_DA_METRICA = {"http.method", "http.target", "http.status_code"}
# com o Collector travado, os três envios do desligamento ainda cabem nos 10 s do SIGTERM
ESPERA_DO_ENVIO_S = 2
# o padrão do SDK estouraria o prazo de 60 s para a métrica aparecer
INTERVALO_DA_METRICA_MS = 10_000

log = structlog.get_logger(__name__)


class SemPropagacaoDeEntrada(TextMapPropagator):
    """Ignora traceparent, tracestate e baggage do cliente: todo span de servidor é raiz (SEG-R1-A6-1)."""

    def extract(
        self, carrier: CarrierT, context: Context | None = None, getter: Getter[CarrierT] = default_getter
    ) -> Context:
        return context if context is not None else get_current()

    def inject(
        self, carrier: CarrierT, context: Context | None = None, setter: Setter[CarrierT] = default_setter
    ) -> None:
        return None

    @property
    def fields(self) -> set[str]:
        return set()


def marcar_usuario(request: Request, sub: str) -> None:
    """Quem fez a requisição entra no log só em hash."""
    request.scope.setdefault("state", {})["usuario_hash"] = hashlib.sha256(sub.encode()).hexdigest()[:16]


class RegistroDeRequisicao:
    """Uma linha http_requisicao por requisição, dentro do span, com o modelo da rota."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        inicio, status, falha = time.perf_counter(), 500, None

        async def anotar(mensagem: Message) -> None:
            nonlocal status
            if mensagem["type"] == "http.response.start":
                status = mensagem["status"]
            await send(mensagem)

        try:
            await self.app(scope, receive, anotar)
        except Exception as erro:
            falha = erro
            raise
        finally:
            _registrar(scope, status, time.perf_counter() - inicio, falha)


def _registrar(scope: Scope, status: int, segundos: float, falha: Exception | None) -> None:
    metodo = scope["method"]
    campos = {
        "metodo": metodo if metodo in HTTPMethod.__members__ else "_OTHER",
        "rota": getattr(scope.get("route"), "path_format", None),
        "status": status,
        "duracao_ms": round(segundos * 1000, 1),
    }
    if usuario := scope.get("state", {}).get("usuario_hash"):
        campos["usuario_hash"] = usuario
    if falha:
        log.error("http_requisicao", **campos, exc_info=falha)
    else:
        log.info("http_requisicao", **campos)


def _sem_tracestate(contexto: SpanContext) -> SpanContext:
    """O tracestate vem do header do cliente e é texto livre; não vai ao Tempo."""
    return SpanContext(
        contexto.trace_id, contexto.span_id, contexto.is_remote, contexto.trace_flags, TraceState()
    )


def _sem_dado_sensivel(span: ReadableSpan) -> ReadableSpan:
    eventos = [
        Event(
            evento.name,
            {k: v for k, v in (evento.attributes or {}).items() if k == "exception.type"},
            evento.timestamp,
        )
        for evento in span.events
    ]
    return ReadableSpan(
        name=span.name,
        context=_sem_tracestate(span.context),
        parent=span.parent,
        resource=span.resource,
        attributes={k: v for k, v in (span.attributes or {}).items() if k in ATRIBUTOS_DO_SPAN},
        events=eventos,
        kind=span.kind,
        status=Status(span.status.status_code),
        start_time=span.start_time,
        end_time=span.end_time,
        instrumentation_scope=span.instrumentation_scope,
    )


class _SpansLimpos(SpanExporter):
    def __init__(self, destino: SpanExporter) -> None:
        self._destino = destino

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        return self._destino.export([_sem_dado_sensivel(span) for span in spans])

    def shutdown(self) -> None:
        self._destino.shutdown()


def _exportar(
    rastros: TracerProvider, recurso: Resource, servico: str, base: str
) -> tuple[MeterProvider, list[Callable[[], object]]]:
    """Liga os três envios por OTLP/HTTP; devolve o medidor e os passos de desligamento deles."""
    spans = OTLPSpanExporter(endpoint=f"{base}/v1/traces", timeout=ESPERA_DO_ENVIO_S)
    rastros.add_span_processor(BatchSpanProcessor(_SpansLimpos(spans)))
    leitor = PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=f"{base}/v1/metrics", timeout=ESPERA_DO_ENVIO_S),
        export_interval_millis=INTERVALO_DA_METRICA_MS,
    )
    metricas = MeterProviderDoSdk(
        resource=recurso,
        metric_readers=[leitor],
        views=[View(instrument_name="*", attribute_keys=ATRIBUTOS_DA_METRICA)],
        # o exemplar levaria junto os atributos que a view acabou de tirar
        exemplar_filter=AlwaysOffExemplarFilter(),
        shutdown_on_exit=False,
    )
    logs = LoggerProvider(resource=recurso, shutdown_on_exit=False)
    envio = OTLPLogExporter(endpoint=f"{base}/v1/logs", timeout=ESPERA_DO_ENVIO_S)
    logs.add_log_record_processor(BatchLogRecordProcessor(envio))
    retirar = enviar_log_por_otlp(logs, servico)
    return metricas, [retirar, logs.shutdown, metricas.shutdown]


def instrumentar(app: FastAPI, servico: str, endpoint: str) -> Callable[[], None]:
    """Liga o trace e a linha http_requisicao; com endpoint, exporta. Devolve o desligamento.

    Chame depois dos outros middlewares, para a linha cobrir também o que eles respondem.
    """
    recurso = Resource.create({"service.name": servico})
    # nada da API nem do front usa traceparent; o trace_id é sempre gerado aqui
    set_global_textmap(SemPropagacaoDeEntrada())
    # ALWAYS_ON: o cliente não desliga o trace mandando um traceparent sem amostragem
    rastros = TracerProvider(resource=recurso, sampler=ALWAYS_ON, shutdown_on_exit=False)
    metricas: MeterProvider = NoOpMeterProvider()
    passos: list[Callable[[], object]] = []
    if endpoint:
        metricas, passos = _exportar(rastros, recurso, servico, endpoint.rstrip("/"))
    app.add_middleware(RegistroDeRequisicao)
    FastAPIInstrumentor.instrument_app(
        app, tracer_provider=rastros, meter_provider=metricas, exclude_spans=["receive", "send"]
    )

    def desligar() -> None:
        for passo in [*passos, rastros.shutdown]:
            passo()

    return desligar
