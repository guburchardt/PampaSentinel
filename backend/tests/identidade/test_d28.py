"""D28: com o cache do JWKS vazio, a requisição espera a busca em andamento; freio de 5 s depois de falha."""

import threading
import time
from types import SimpleNamespace
from typing import Any

import pytest
from identidade.emissor import Emissor

from app.identidade import token as modulo
from app.identidade.token import TokenRecusado, ValidadorDeToken

ISSUER = "http://localhost:8190/realms/pampasentinel"
AUDIENCE = "pampasentinel-api"


def _adiantar(monkeypatch: pytest.MonkeyPatch, segundos: float) -> None:
    monotonic = time.monotonic
    monkeypatch.setattr(time, "monotonic", lambda: monotonic() + segundos)


def _validar_em_thread(validador: ValidadorDeToken, token: str, resultados: list[Any]) -> threading.Thread:
    def corpo() -> None:
        try:
            resultados.append(validador.validar(token))
        except TokenRecusado as erro:
            resultados.append(erro.motivo)

    thread = threading.Thread(target=corpo)
    thread.start()
    return thread


def test_d28_oito_requisicoes_validas_juntas_com_cache_vazio_dao_oito_200(emissor: Emissor) -> None:
    validador = ValidadorDeToken(emissor.url, ISSUER, AUDIENCE)
    token = emissor.token()
    emissor.responder.clear()
    resultados: list[Any] = []

    threads = [_validar_em_thread(validador, token, resultados) for _ in range(8)]
    assert emissor.pedido_chegou.wait(5)
    time.sleep(0.3)  # as outras sete chegam enquanto a primeira busca está presa
    emissor.responder.set()
    for thread in threads:
        thread.join(5)

    assert [r if isinstance(r, str) else 200 for r in resultados] == [200] * 8
    assert emissor.buscas == 1


def test_d28_depois_de_falha_com_cache_vazio_volta_em_5_s_nao_em_30(
    emissor: Emissor, monkeypatch: pytest.MonkeyPatch
) -> None:
    emissor.no_ar = False
    validador = ValidadorDeToken(emissor.url, ISSUER, AUDIENCE)
    with pytest.raises(TokenRecusado, match="jwks_indisponivel"):
        validador.validar(emissor.token())

    emissor.no_ar = True
    _adiantar(monkeypatch, 2)  # dentro do freio de 5 s: nenhuma busca nova
    with pytest.raises(TokenRecusado, match="jwks_indisponivel"):
        validador.validar(emissor.token())
    assert emissor.buscas == 1

    _adiantar(monkeypatch, 6)

    assert validador.validar(emissor.token())["sub"]
    assert emissor.buscas == 2


def test_d28_so_repete_a_busca_depois_de_cinco_segundos(
    emissor: Emissor, monkeypatch: pytest.MonkeyPatch
) -> None:
    agora = [1000.0]  # relógio controlado só no módulo sob teste
    monkeypatch.setattr(modulo, "time", SimpleNamespace(monotonic=lambda: agora[0]))
    emissor.no_ar = False
    validador = ValidadorDeToken(emissor.url, ISSUER, AUDIENCE)
    token = emissor.token()
    with pytest.raises(TokenRecusado, match="jwks_indisponivel"):
        validador.validar(token)
    assert emissor.buscas == 1
    emissor.no_ar = True

    agora[0] += 4.9  # depois de 3 s e antes de 5 s: nenhuma busca nova
    with pytest.raises(TokenRecusado, match="jwks_indisponivel"):
        validador.validar(token)
    assert emissor.buscas == 1

    agora[0] += 0.1  # 5 s exatos desde a tentativa: a busca volta
    assert validador.validar(token)["sub"]
    assert emissor.buscas == 2


def test_d28_a_espera_tem_teto_no_tempo_limite_da_busca(
    emissor: Emissor, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(modulo, "TEMPO_LIMITE_JWKS_S", 0.5)
    validador = ValidadorDeToken(emissor.url, ISSUER, AUDIENCE)
    token = emissor.token()
    emissor.responder.clear()  # JWKS travado: a busca estoura o tempo limite
    resultados: list[Any] = []

    inicio = time.perf_counter()
    threads = [_validar_em_thread(validador, token, resultados) for _ in range(4)]
    for thread in threads:
        thread.join(8)
    duracao = time.perf_counter() - inicio
    emissor.responder.set()

    assert resultados == ["jwks_indisponivel"] * 4
    assert duracao < 3, f"{duracao:.1f} s: a espera passou do tempo limite da busca"
    assert emissor.buscas == 1
