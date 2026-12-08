"""GET /health/ready contra o Postgres, o RabbitMQ e o Redis do compose.

A queda e a trava são provocadas num TCP entre a API e a dependência: nenhum container é tocado.
"""

import logging
import socket
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.main import app as app_da_api
from app.plataforma.config import Config
from app.plataforma.saude import criar_router

Ler = Callable[[], list[dict[str, object]]]
ENDERECOS = {
    "postgres": ("db_host", "db_porta"),
    "rabbitmq": ("rabbitmq_host", "rabbitmq_porta"),
    "redis": ("redis_host", "redis_porta"),
}
TUDO_OK = {"status": "ok", "dependencias": dict.fromkeys(ENDERECOS, "ok")}


class Passagem:
    """modo: no_ar repassa; parada fecha a conexão; travada aceita e nunca responde.

    Com gatilho, passa a travada quando o cliente manda esses bytes.
    """

    def __init__(self, destino: tuple[str, int]) -> None:
        self.destino = destino
        self.modo = "no_ar"
        self.gatilho = b""
        self.soquetes = [socket.create_server(("127.0.0.1", 0))]
        self.porta = self.soquetes[0].getsockname()[1]
        threading.Thread(target=self._aceitar, daemon=True).start()

    def _aceitar(self) -> None:
        with suppress(OSError):
            while True:
                cliente, _ = self.soquetes[0].accept()
                self.soquetes.append(cliente)
                if self.modo == "parada":
                    cliente.close()
                elif self.modo == "no_ar":
                    servidor = socket.create_connection(self.destino)
                    self.soquetes.append(servidor)
                    for par in ((cliente, servidor), (servidor, cliente)):
                        threading.Thread(target=self._repassar, args=par, daemon=True).start()

    def _repassar(self, origem: socket.socket, alvo: socket.socket) -> None:
        with suppress(OSError):
            while dados := origem.recv(65536):
                if self.gatilho and self.gatilho in dados:
                    self.modo = "travada"
                if self.modo != "travada":
                    alvo.sendall(dados)
            alvo.shutdown(socket.SHUT_RDWR)

    def fechar(self) -> None:
        for soquete in self.soquetes:
            with suppress(OSError):
                soquete.shutdown(socket.SHUT_RDWR)
            soquete.close()


@contextmanager
def api(config: Config) -> Iterator[TestClient]:
    app = FastAPI()
    app.include_router(criar_router(config))
    # com o `with`, o mesmo loop atende todas as requisições, como no uvicorn
    with TestClient(app) as cliente:
        yield cliente


@pytest.fixture
def config(banco_migrado: str) -> Config:
    return Config(db_nome=banco_migrado)


@pytest.fixture
def passagens(config: Config) -> Iterator[dict[str, Passagem]]:
    abertas = {
        nome: Passagem((getattr(config, host), getattr(config, porta)))
        for nome, (host, porta) in ENDERECOS.items()
    }
    yield abertas
    for passagem in abertas.values():
        passagem.fechar()


@pytest.fixture
def pela_passagem(config: Config, passagens: dict[str, Passagem]) -> Config:
    troca: dict[str, object] = {}
    for nome, (host, porta) in ENDERECOS.items():
        troca |= {host: "127.0.0.1", porta: passagens[nome].porta}
    return config.model_copy(update=troca)


def _falhando(*fora: str) -> dict[str, object]:
    estados = {nome: "falha" if nome in fora else "ok" for nome in ENDERECOS}
    return {"status": "indisponivel", "dependencias": estados}


def test_a_api_registra_a_rota_de_prontidao() -> None:
    assert "/health/ready" in app_da_api.openapi()["paths"]


def test_tudo_no_ar_responde_200(config: Config) -> None:
    with api(config) as cliente:
        resposta = cliente.get("/health/ready")

    assert (resposta.status_code, resposta.json()) == (200, TUDO_OK)


@pytest.mark.parametrize("dependencia", list(ENDERECOS))
def test_dependencia_parada_vira_503_e_volta_sem_reiniciar(
    dependencia: str, pela_passagem: Config, passagens: dict[str, Passagem]
) -> None:
    with api(pela_passagem) as cliente:
        passagens[dependencia].modo = "parada"
        caida = cliente.get("/health/ready")
        passagens[dependencia].modo = "no_ar"
        de_volta = cliente.get("/health/ready")

    assert (caida.status_code, caida.json()) == (503, _falhando(dependencia))
    assert (de_volta.status_code, de_volta.json()) == (200, TUDO_OK)


def test_porta_sem_servico_nomeia_as_duas_dependencias_fora(config: Config) -> None:
    with socket.create_server(("127.0.0.1", 0)) as soquete:
        livre = soquete.getsockname()[1]

    with api(config.model_copy(update={"rabbitmq_porta": livre, "redis_porta": livre})) as cliente:
        resposta = cliente.get("/health/ready")

    assert (resposta.status_code, resposta.json()) == (503, _falhando("rabbitmq", "redis"))


def test_tres_travadas_respondem_em_menos_de_5s(
    pela_passagem: Config, passagens: dict[str, Passagem]
) -> None:
    for passagem in passagens.values():
        passagem.modo = "travada"

    with api(pela_passagem) as cliente:
        inicio = time.monotonic()
        resposta = cliente.get("/health/ready")
        duracao = time.monotonic() - inicio

    assert (resposta.status_code, resposta.json()) == (503, _falhando(*ENDERECOS))
    assert duracao < 5, f"{duracao:.1f} s: as verificações não rodaram em paralelo ou sem limite"


def test_postgres_que_trava_no_meio_da_consulta_nao_prende_a_resposta(
    pela_passagem: Config, passagens: dict[str, Passagem]
) -> None:
    passagens["postgres"].gatilho = b"SELECT 1"

    with api(pela_passagem) as cliente:
        inicio = time.monotonic()
        resposta = cliente.get("/health/ready")
        duracao = time.monotonic() - inicio
        passagens["postgres"].fechar()

    assert (resposta.status_code, resposta.json()) == (503, _falhando("postgres"))
    assert duracao < 5, f"{duracao:.1f} s esperando o cancelamento do driver"


def test_senha_recusada_vai_para_o_log_sem_segredo_nem_endereco(config: Config, linhas_de_log: Ler) -> None:
    logging.getLogger().setLevel(logging.DEBUG)
    senha = SecretStr("senha-que-nao-pode-aparecer")
    errada = config.model_copy(update={"db_app_senha": senha, "rabbitmq_senha": senha, "redis_senha": senha})

    with api(errada) as cliente:
        resposta = cliente.get("/health/ready")

    linhas = linhas_de_log()
    falhas = {li["dependencia"]: li for li in linhas if li["event"] == "dependencia_indisponivel"}
    assert (resposta.status_code, resposta.json()) == (503, _falhando(*ENDERECOS))
    assert set(falhas) == set(ENDERECOS) and all(li["excecao"] for li in falhas.values())
    assert senha.get_secret_value() not in resposta.text + str(linhas)
    assert str(config.db_porta) not in resposta.text
