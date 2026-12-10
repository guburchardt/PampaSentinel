"""SEG-R1-A3: chave revogada no JWKS e busca do JWKS sem freio quando o Keycloak falha."""

import json
import threading
import time
import uuid
from collections.abc import Iterator
from http.server import ThreadingHTTPServer

import pytest
from identidade.emissor import KID, Emissor, handler, nova_chave
from jwt.algorithms import RSAAlgorithm

from app.identidade.token import TokenRecusado, ValidadorDeToken

ISSUER = "http://localhost:8190/realms/pampasentinel"
AUDIENCE = "pampasentinel-api"


@pytest.fixture
def jwks() -> Iterator[Emissor]:
    falso = Emissor()
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), handler(falso))
    threading.Thread(target=servidor.serve_forever, args=(0.01,), daemon=True).start()
    falso.url = f"http://127.0.0.1:{servidor.server_port}/certs"
    yield falso
    servidor.shutdown()
    servidor.server_close()


def _adiantar_relogio(monkeypatch: pytest.MonkeyPatch, segundos: float) -> None:
    monotonic, agora = time.monotonic, time.time
    monkeypatch.setattr(time, "monotonic", lambda: monotonic() + segundos)
    monkeypatch.setattr(time, "time", lambda: agora() + segundos)


def _jwks_so_com_chave_nova(jwks: Emissor) -> None:
    publica = json.loads(RSAAlgorithm.to_jwk(nova_chave().public_key()))
    jwks.corpo = json.dumps(
        {"keys": [{**publica, "kid": "chave-nova", "use": "sig", "alg": "RS256"}]}
    ).encode()


def test_seg_r1_a3_1_chave_retirada_do_jwks_e_recusada_depois_do_refresh(
    jwks: Emissor, monkeypatch: pytest.MonkeyPatch
) -> None:
    validador = ValidadorDeToken(jwks.url, ISSUER, AUDIENCE)
    token = jwks.token(exp=int(time.time()) + 3600)
    validador.validar(token)

    _jwks_so_com_chave_nova(jwks)  # rotação no Keycloak: a chave antiga sai do JWKS
    _adiantar_relogio(monkeypatch, 601)  # bem além do lifespan de 300 s do JWKS

    with pytest.raises(TokenRecusado):
        validador.validar(token)


def test_seg_r1_a3_1_guarda_keycloak_fora_com_chave_conhecida_segue_valendo(
    jwks: Emissor, monkeypatch: pytest.MonkeyPatch
) -> None:
    validador = ValidadorDeToken(jwks.url, ISSUER, AUDIENCE)
    token = jwks.token(exp=int(time.time()) + 3600)
    validador.validar(token)

    jwks.no_ar = False
    _adiantar_relogio(monkeypatch, 601)

    assert validador.validar(token)["sub"]  # Q-CA5-1: JWKS fora do ar, chave já vista → 200


def test_seg_r1_a3_2_jwks_fora_do_ar_kid_aleatorio_nao_gera_uma_busca_por_requisicao(jwks: Emissor) -> None:
    jwks.no_ar = False
    validador = ValidadorDeToken(jwks.url, ISSUER, AUDIENCE)

    for _ in range(10):
        with pytest.raises(TokenRecusado):
            validador.validar(jwks.token(kid=str(uuid.uuid4())))

    assert jwks.buscas <= 1, f"{jwks.buscas} buscas ao JWKS para 10 tokens anônimos"


def test_seg_r1_a3_2_kid_conhecido_segue_sem_busca(jwks: Emissor) -> None:
    validador = ValidadorDeToken(jwks.url, ISSUER, AUDIENCE)
    validador.validar(jwks.token(kid=KID))
    assert jwks.buscas == 1
