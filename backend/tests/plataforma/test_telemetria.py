"""Telemetria contra um coletor OTLP local, que guarda os bytes que saíram do processo."""

import json
import logging
import socket
import threading
import time
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import ExportLogsServiceRequest
from opentelemetry.proto.collector.metrics.v1.metrics_service_pb2 import ExportMetricsServiceRequest
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest

from app.plataforma.erros import registrar_erros
from app.plataforma.telemetria import ATRIBUTOS_DA_METRICA, ATRIBUTOS_DO_SPAN, instrumentar

Ler = Callable[[], list[dict[str, object]]]
SEGREDOS = ["id-cru-123", "consulta-secreta", "host-secreto", "mensagem-secreta", "METODOSECRETO", "id-404"]
TRACE_DO_CLIENTE = "4bf92f3577b34da6a3ce929d0e0e4736"


class Coletor:
    def __init__(self) -> None:
        self.envios: list[tuple[str, bytes]] = []
        self.url = ""

    def _de(self, caminho: str, tipo: Any) -> list[Any]:
        return [tipo.FromString(corpo) for rota, corpo in self.envios if rota == caminho]

    def spans(self) -> list[Any]:
        pedidos = self._de("/v1/traces", ExportTraceServiceRequest)
        return [s for p in pedidos for r in p.resource_spans for e in r.scope_spans for s in e.spans]

    def linhas(self) -> list[str]:
        pedidos = self._de("/v1/logs", ExportLogsServiceRequest)
        registros = [r for p in pedidos for x in p.resource_logs for e in x.scope_logs for r in e.log_records]
        assert all(not r.attributes for r in registros)
        return [r.body.string_value for r in registros]

    def pontos(self) -> list[dict[str, Any]]:
        """Atributos de cada ponto de métrica."""
        pedidos = self._de("/v1/metrics", ExportMetricsServiceRequest)
        metricas = [
            m for p in pedidos for r in p.resource_metrics for e in r.scope_metrics for m in e.metrics
        ]
        return [
            {a.key: a.value.string_value or a.value.int_value for a in ponto.attributes}
            for metrica in metricas
            for ponto in getattr(metrica, metrica.WhichOneof("data")).data_points
        ]


@pytest.fixture
def coletor() -> Iterator[Coletor]:
    recebido = Coletor()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            corpo = self.rfile.read(int(self.headers["Content-Length"]))
            recebido.envios.append((self.path, corpo))
            self.send_response(200)
            self.end_headers()

        def log_message(self, format: str, *args: Any) -> None:
            pass

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=servidor.serve_forever, args=(0.01,), daemon=True).start()
    recebido.url = f"http://127.0.0.1:{servidor.server_port}"
    yield recebido
    servidor.shutdown()
    servidor.server_close()


def _app(endpoint: str) -> tuple[TestClient, Callable[[], None]]:
    app = FastAPI()
    registrar_erros(app)

    @app.get("/api/itens/{item}")
    async def item(item: str) -> dict[str, str]:
        return {}

    @app.get("/falha")
    async def falha() -> None:
        raise RuntimeError("mensagem-secreta")

    desligar = instrumentar(app, "pampasentinel-api", endpoint)
    return TestClient(app, raise_server_exceptions=False), desligar


@pytest.fixture(autouse=True)
def _sem_o_log_do_cliente_de_teste(caplog: pytest.LogCaptureFixture) -> None:
    # o httpx do TestClient loga a URL inteira; é o cliente falando, não a API
    caplog.set_level("WARNING", logger="httpx")


def _requisicoes(linhas: list[dict[str, object]]) -> list[dict[str, object]]:
    return [linha for linha in linhas if linha["event"] == "http_requisicao"]


def test_trace_metrica_e_log_saem_com_o_modelo_da_rota_e_o_mesmo_trace_id(
    coletor: Coletor, linhas_de_log: Ler
) -> None:
    cliente, desligar = _app(coletor.url)

    cliente.get("/api/itens/id-cru-123")
    desligar()

    (span,) = coletor.spans()
    (linha,) = _requisicoes(linhas_de_log())
    assert span.name == "GET /api/itens/{item}"
    assert (linha["rota"], linha["metodo"], linha["status"]) == ("/api/itens/{item}", "GET", 200)
    assert linha["trace_id"] == span.trace_id.hex()
    enviadas = [json.loads(texto) for texto in coletor.linhas()]
    (enviada,) = _requisicoes(enviadas)
    assert {**enviada, "timestamp": None} == {**linha, "timestamp": None}
    assert {"http.target": "/api/itens/{item}", "http.method": "GET", "http.status_code": 200} in (
        coletor.pontos()
    )


def test_nada_do_cliente_nem_da_excecao_sai_do_processo(coletor: Coletor, linhas_de_log: Ler) -> None:
    cliente, desligar = _app(coletor.url)

    cliente.get("/api/itens/id-cru-123?q=consulta-secreta", headers={"Host": "host-secreto"})
    cliente.get("/nao-existe/id-404?q=consulta-secreta")
    cliente.request("METODOSECRETO", "/api/itens/id-cru-123")
    assert cliente.get("/falha").status_code == 500
    desligar()

    enviado = b"".join(corpo for _, corpo in coletor.envios)
    assert [s for s in SEGREDOS if s.encode() in enviado] == []
    assert [s for s in SEGREDOS if s in str(linhas_de_log())] == []
    assert {chave for span in coletor.spans() for chave in (a.key for a in span.attributes)} <= (
        ATRIBUTOS_DO_SPAN
    )
    assert {chave for ponto in coletor.pontos() for chave in ponto} <= ATRIBUTOS_DA_METRICA
    sem_rota = [ponto for ponto in coletor.pontos() if ponto.get("http.status_code") == 404]
    assert sem_rota and all("http.target" not in ponto for ponto in sem_rota)


def test_falha_da_rota_fica_no_trace_e_no_log_so_com_o_tipo(coletor: Coletor, linhas_de_log: Ler) -> None:
    cliente, desligar = _app(coletor.url)

    corpo = cliente.get("/falha").json()
    desligar()

    (span,) = coletor.spans()
    (linha,) = _requisicoes(linhas_de_log())
    assert (linha["status"], linha["level"], linha["excecao"]) == (500, "error", "RuntimeError")
    assert linha["trace_id"] == span.trace_id.hex() == corpo["trace_id"]
    assert span.status.code == 2 and span.status.message == ""
    tipos = [{a.key: a.value.string_value for a in evento.attributes} for evento in span.events]
    assert tipos and all(t == {"exception.type": "RuntimeError"} for t in tipos)


def test_cliente_nao_desliga_o_trace(coletor: Coletor) -> None:
    cliente, desligar = _app(coletor.url)

    cliente.get("/api/itens/1", headers={"traceparent": f"00-{'a' * 32}-{'b' * 16}-00"})
    desligar()

    (span,) = coletor.spans()
    assert span.trace_id.hex() != "a" * 32


def test_traceparent_do_cliente_nao_escolhe_o_trace_id(coletor: Coletor, linhas_de_log: Ler) -> None:
    cliente, desligar = _app(coletor.url)

    resposta = cliente.get("/falha", headers={"traceparent": f"00-{TRACE_DO_CLIENTE}-00f067aa0ba902b7-01"})
    desligar()

    (span,) = coletor.spans()
    (linha,) = _requisicoes(linhas_de_log())
    assert span.trace_id.hex() != TRACE_DO_CLIENTE
    assert linha["trace_id"] != TRACE_DO_CLIENTE
    assert resposta.json()["trace_id"] != TRACE_DO_CLIENTE
    assert span.parent_span_id == b""


def test_tracestate_e_baggage_do_cliente_nao_saem_do_processo(coletor: Coletor, linhas_de_log: Ler) -> None:
    cliente, desligar = _app(coletor.url)

    cliente.get(
        "/api/itens/1",
        headers={
            "traceparent": f"00-{TRACE_DO_CLIENTE}-00f067aa0ba902b7-01",
            "tracestate": "cpf=12345678900,email=fulano-arroba-exemplo",
            "baggage": "usuario=baggage-secreto",
        },
    )
    desligar()

    enviado = b"".join(corpo for _, corpo in coletor.envios)
    assert [s for s in (b"12345678900", b"fulano-arroba-exemplo", b"baggage-secreto") if s in enviado] == []
    assert "12345678900" not in json.dumps(linhas_de_log())


def test_sem_endpoint_ha_trace_id_no_log_e_nada_e_exportado(coletor: Coletor, linhas_de_log: Ler) -> None:
    cliente, desligar = _app("")

    respostas = [cliente.get("/nao-existe") for _ in range(2)]
    desligar()

    linhas = _requisicoes(linhas_de_log())
    assert [linha["trace_id"] for linha in linhas] == [r.json()["trace_id"] for r in respostas]
    assert linhas[0]["trace_id"] != linhas[1]["trace_id"]
    assert [linha["rota"] for linha in linhas] == [None, None]
    assert coletor.envios == []


@pytest.mark.parametrize("estado", ["porta_fechada", "travado"])
def test_coletor_fora_nao_derruba_a_api_nem_prende_o_desligamento(estado: str, linhas_de_log: Ler) -> None:
    with socket.socket() as soquete:
        soquete.bind(("127.0.0.1", 0))
        if estado == "travado":
            soquete.listen(64)  # aceita a conexão e nunca responde
        cliente, desligar = _app(f"http://127.0.0.1:{soquete.getsockname()[1]}")

        assert cliente.get("/api/itens/1").status_code == 200
        inicio = time.monotonic()
        desligar()

        assert time.monotonic() - inicio < 8
    assert all("trace_id" in linha for linha in linhas_de_log())


def test_log_de_debug_do_proprio_envio_nao_realimenta_o_envio(coletor: Coletor, linhas_de_log: Ler) -> None:
    logging.getLogger().setLevel("DEBUG")
    cliente, desligar = _app(coletor.url)

    cliente.get("/api/itens/1")
    time.sleep(4)  # API parada: depois do primeiro envio, não há linha nova da aplicação para mandar
    desligar()

    envios_de_log = [rota for rota, _ in coletor.envios if rota == "/v1/logs"]
    assert len(envios_de_log) <= 2, f"{len(envios_de_log)} envios de log com a API parada"
