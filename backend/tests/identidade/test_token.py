import base64
import hashlib
import hmac
import json
import time
from collections.abc import Callable
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from identidade.emissor import AUDIENCE, ISSUER, KID, Emissor, nova_chave

from app.identidade.token import TokenRecusado, ValidadorDeToken


def _b64(dado: bytes) -> str:
    return base64.urlsafe_b64encode(dado).rstrip(b"=").decode()


def _montar(cabecalho: dict[str, Any], claims: dict[str, Any], assinatura: str = "") -> str:
    return f"{_b64(json.dumps(cabecalho).encode())}.{_b64(json.dumps(claims).encode())}.{assinatura}"


def _hs256_com_a_chave_publica(emissor: Emissor) -> str:
    publica = emissor.chave.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    base = _montar({"alg": "HS256", "kid": KID}, emissor.claims()).rstrip(".")
    return f"{base}.{_b64(hmac.new(publica, base.encode(), hashlib.sha256).digest())}"


def _assinatura_adulterada(emissor: Emissor) -> str:
    inicio, assinatura = emissor.token().rsplit(".", 1)
    troca = "A" if assinatura[10] != "A" else "B"
    return f"{inicio}.{assinatura[:10]}{troca}{assinatura[11:]}"


CASOS: dict[str, tuple[Callable[[Emissor], str], str]] = {
    "expirado_ha_60s": (lambda e: e.token(exp=int(time.time()) - 60), "expirado"),
    "iss_de_outro_realm": (lambda e: e.token(iss=ISSUER.replace("pampasentinel", "master")), "iss"),
    "aud_account": (lambda e: e.token(aud="account"), "aud"),
    "chave_fora_do_jwks": (lambda e: e.token(chave=nova_chave()), "assinatura"),
    "assinatura_adulterada": (_assinatura_adulterada, "assinatura"),
    "alg_none": (lambda e: _montar({"alg": "none", "kid": KID}, e.claims()), "alg"),
    "hs256_com_a_publica": (_hs256_com_a_chave_publica, "alg"),
    "kid_desconhecido": (lambda e: e.token(kid="outro"), "kid_desconhecido"),
    "sem_kid": (lambda e: _montar({"alg": "RS256"}, e.claims(), "eA"), "kid_desconhecido"),
    "kid_que_nao_e_texto": (lambda e: _montar({"alg": "RS256", "kid": [1]}, e.claims()), "malformado"),
    "nao_e_jwt": (lambda e: "abc", "malformado"),
    "cabecalho_aninhado_demais": (lambda e: _b64(b"[" * 100_000) + ".e30.x", "malformado"),
    "exp_que_nao_e_numero": (lambda e: e.token(exp="amanha"), "malformado"),
    "exp_infinito": (lambda e: e.token(exp=float("inf")), "malformado"),
    "sem_sub": (lambda e: e.token(sub=None), "claim_ausente"),
    "sem_exp": (lambda e: e.token(exp=None), "claim_ausente"),
    "sem_iss": (lambda e: e.token(iss=None), "claim_ausente"),
    "sem_aud": (lambda e: e.token(aud=None), "claim_ausente"),
    "sem_preferred_username": (lambda e: e.token(preferred_username=None), "claim_ausente"),
    "usuario_vazio": (lambda e: e.token(preferred_username=""), "claim_ausente"),
    "usuario_que_nao_e_texto": (lambda e: e.token(preferred_username=7), "claim_ausente"),
}


def _validador(emissor: Emissor) -> ValidadorDeToken:
    return ValidadorDeToken(emissor.url, ISSUER, AUDIENCE)


def _motivo(validador: ValidadorDeToken, token: str) -> str:
    with pytest.raises(TokenRecusado) as recusa:
        validador.validar(token)
    return recusa.value.motivo


@pytest.mark.parametrize(("gerar", "motivo"), CASOS.values(), ids=CASOS.keys())
def test_token_recusado_com_o_motivo(emissor: Emissor, gerar: Callable[[Emissor], str], motivo: str) -> None:
    assert _motivo(_validador(emissor), gerar(emissor)) == motivo


def test_folga_de_30s_no_exp(emissor: Emissor) -> None:
    assert _validador(emissor).validar(emissor.token(exp=int(time.time()) - 10))


def test_aud_pode_ser_lista_que_contem_a_esperada(emissor: Emissor) -> None:
    assert _validador(emissor).validar(emissor.token(aud=["account", AUDIENCE]))


def test_alg_errado_nao_busca_o_jwks(emissor: Emissor) -> None:
    _motivo(_validador(emissor), _hs256_com_a_chave_publica(emissor))

    assert emissor.buscas == 0


def test_chave_ja_vista_vale_com_o_jwks_fora(emissor: Emissor) -> None:
    validador = _validador(emissor)
    token = emissor.token()
    validador.validar(token)
    emissor.no_ar = False

    assert validador.validar(token)
    assert _motivo(validador, emissor.token(kid="outro")) == "kid_desconhecido"
    assert emissor.buscas == 1


def test_partida_com_jwks_fora_recusa_e_se_recupera(emissor: Emissor) -> None:
    validador = _validador(emissor)
    emissor.no_ar = False
    assert _motivo(validador, emissor.token()) == "jwks_indisponivel"

    emissor.no_ar = True

    assert validador.validar(emissor.token())


@pytest.mark.parametrize(
    "corpo",
    [b"<html>erro</html>", b"[]", b'{"keys": []}', b'{"keys": "x"}', b'{"keys": [1]}'],
)
def test_jwks_invalido_recusa_o_token(emissor: Emissor, corpo: bytes) -> None:
    emissor.corpo = corpo

    assert _motivo(_validador(emissor), emissor.token()) in {"jwks_indisponivel", "kid_desconhecido"}
