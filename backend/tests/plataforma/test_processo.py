"""Worker e scheduler como o CA-7 os roda: processo de verdade, sinal, código de saída e tempo.

O RabbitMQ é o do compose; queda e trava são provocadas num TCP no meio do caminho.
"""

import asyncio
import json
import os
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from plataforma.passagem import Passagem

from app.plataforma import processo
from app.plataforma.config import Config

BACKEND = Path(__file__).resolve().parents[2]


class Processo:
    def __init__(self, nome: str, porta: int, saida: Path) -> None:
        self.saida = saida
        ambiente = {**os.environ, "RABBITMQ_HOST": "127.0.0.1", "RABBITMQ_PORTA": str(porta)}
        with saida.open("w") as destino:
            self.popen = subprocess.Popen(
                [sys.executable, "-m", f"app.{nome}"],
                cwd=BACKEND,
                env=ambiente,
                stdout=destino,
                stderr=subprocess.STDOUT,
            )

    def linhas(self) -> list[dict[str, Any]]:
        """Toda linha completa tem de ser JSON: um traceback em texto quebra aqui."""
        return [json.loads(linha) for linha in self.saida.read_text().split("\n")[:-1]]

    def eventos(self, nome: str) -> list[dict[str, Any]]:
        return [linha for linha in self.linhas() if linha["event"] == nome]

    def esperar(self, condicao: Callable[[], object]) -> None:
        limite = time.monotonic() + 15
        while not condicao():
            assert self.popen.poll() is None, f"o processo saiu:\n{self.saida.read_text()}"
            assert time.monotonic() < limite, f"sem resposta:\n{self.saida.read_text()}"
            time.sleep(0.05)

    def encerrar_limpo(self, sinal: signal.Signals = signal.SIGTERM) -> None:
        inicio = time.monotonic()
        self.popen.send_signal(sinal)
        codigo = self.popen.wait(timeout=10)
        assert (codigo, time.monotonic() - inicio < 10) == (0, True)
        assert self.linhas()[-1]["event"] == "encerrado"


@pytest.fixture
def broker() -> Iterator[Passagem]:
    config = Config()
    passagem = Passagem((config.rabbitmq_host, config.rabbitmq_porta))
    yield passagem
    passagem.fechar()


@pytest.fixture
def subir(tmp_path: Path) -> Iterator[Callable[[str, int], Processo]]:
    criados: list[Processo] = []

    def criar(nome: str, porta: int) -> Processo:
        criados.append(Processo(nome, porta, tmp_path / f"{nome}-{len(criados)}.log"))
        return criados[-1]

    yield criar
    for criado in criados:
        criado.popen.kill()
        criado.popen.wait()


Subir = Callable[[str, int], Processo]


@pytest.mark.parametrize(
    ("nome", "sinal"),
    [("worker", signal.SIGTERM), ("scheduler", signal.SIGTERM), ("worker", signal.SIGINT)],
)
def test_loga_pronto_conectado_e_o_sinal_encerra_com_0(
    nome: str, sinal: signal.Signals, subir: Subir, broker: Passagem
) -> None:
    alvo = subir(nome, broker.porta)
    alvo.esperar(lambda: alvo.eventos("pronto"))

    alvo.encerrar_limpo(sinal)

    pronto = alvo.eventos("pronto")[0]
    assert (pronto["rabbitmq"], pronto["servico"]) == ("conectado", f"pampasentinel-{nome}")
    assert all("trace_id" in linha for linha in alvo.linhas())
    vazou = Config().rabbitmq_senha.get_secret_value() in alvo.saida.read_text()
    assert not vazou, "a senha do RabbitMQ está no log"


@pytest.mark.parametrize("nome", ["worker", "scheduler"])
def test_sem_rabbitmq_tenta_de_novo_e_sai_com_0_na_espera(nome: str, subir: Subir) -> None:
    with socket.create_server(("127.0.0.1", 0)) as soquete:
        livre = soquete.getsockname()[1]
    alvo = subir(nome, livre)
    alvo.esperar(lambda: len(alvo.eventos("rabbitmq_indisponivel")) >= 2)

    alvo.encerrar_limpo()

    esperas = [linha["nova_tentativa_em_s"] for linha in alvo.eventos("rabbitmq_indisponivel")]
    assert esperas[:2] == [1, 2] and not alvo.eventos("pronto")


def test_conecta_quando_o_rabbitmq_volta(subir: Subir, broker: Passagem) -> None:
    broker.modo = "parada"
    alvo = subir("worker", broker.porta)
    alvo.esperar(lambda: alvo.eventos("rabbitmq_indisponivel"))

    broker.modo = "no_ar"

    alvo.esperar(lambda: alvo.eventos("pronto"))
    alvo.encerrar_limpo()


def test_sinal_no_meio_da_conexao_encerra_com_0(subir: Subir, broker: Passagem) -> None:
    broker.modo = "travada"
    alvo = subir("worker", broker.porta)
    alvo.esperar(lambda: len(broker.soquetes) > 1)  # a conexão chegou e ficou sem resposta
    time.sleep(0.2)

    alvo.encerrar_limpo()

    assert not alvo.eventos("pronto")


def test_sinal_com_o_rabbitmq_travado_depois_de_conectado(subir: Subir, broker: Passagem) -> None:
    alvo = subir("worker", broker.porta)
    alvo.esperar(lambda: alvo.eventos("pronto"))

    broker.modo = "travada"

    alvo.encerrar_limpo()


def test_sinal_durante_a_reconexao_encerra_com_0(subir: Subir, broker: Passagem) -> None:
    alvo = subir("worker", broker.porta)
    alvo.esperar(lambda: alvo.eventos("pronto"))
    conhecidos = len(broker.soquetes)

    broker.modo = "travada"
    for soquete in broker.soquetes[1:]:
        soquete.shutdown(socket.SHUT_RDWR)  # derruba a conexão atual
    alvo.esperar(lambda: len(broker.soquetes) > conhecidos)  # a nova tentativa ficou sem resposta

    alvo.encerrar_limpo()


def test_espera_entre_tentativas_cresce_ate_10s(monkeypatch: pytest.MonkeyPatch) -> None:
    esperas: list[float] = []

    async def anotar(segundos: float) -> None:
        esperas.append(segundos)
        if len(esperas) == 6:
            raise asyncio.CancelledError

    with socket.create_server(("127.0.0.1", 0)) as soquete:
        livre = soquete.getsockname()[1]
    config = Config(rabbitmq_host="127.0.0.1", rabbitmq_porta=livre)
    monkeypatch.setattr(processo.asyncio, "sleep", anotar)

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(processo._conectar(config))

    assert esperas == [1, 2, 4, 8, 10, 10]
