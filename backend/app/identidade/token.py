"""Validação do JWT do Keycloak: RS256 fixo, assinatura pela chave do JWKS, iss, aud, exp e claims.

Tudo que der errado vira TokenRecusado, com o motivo para o log. A recusa é o caminho de qualquer
falha, inclusive resposta inválida do JWKS: token nunca vira erro 500.
"""

import threading
import time
from typing import Any

import jwt
import structlog

ALGORITMO = "RS256"
FOLGA_DO_RELOGIO_S = 30
TEMPO_LIMITE_JWKS_S = 3
# idade a partir da qual o conjunto é buscado de novo: é o prazo para uma chave retirada deixar de valer
VALIDADE_DO_JWKS_S = 300
# entre duas tentativas, com ou sem sucesso
ESPERA_ENTRE_BUSCAS_S = 30
# o mesmo freio com o cache vazio (D28): ninguém autentica sem chave, então a volta tem de ser rápida
ESPERA_COM_CACHE_VAZIO_S = 5
# folga da espera sobre o tempo limite da busca, para a busca estourar antes de quem espera desistir
FOLGA_DA_ESPERA_S = 1
CLAIMS_EXIGIDAS = ["sub", "exp", "iss", "aud", "preferred_username"]

_MOTIVOS: tuple[tuple[type[Exception], str], ...] = (
    (jwt.ExpiredSignatureError, "expirado"),
    (jwt.InvalidAudienceError, "aud"),
    (jwt.InvalidIssuerError, "iss"),
    (jwt.InvalidSignatureError, "assinatura"),
    (jwt.InvalidAlgorithmError, "alg"),
    (jwt.MissingRequiredClaimError, "claim_ausente"),
)

log = structlog.get_logger(__name__)


class TokenRecusado(Exception):
    def __init__(self, motivo: str) -> None:
        super().__init__(motivo)
        self.motivo = motivo


class _ChavesDoJwks:
    """Último conjunto bom do JWKS, por kid (D24, D28).

    Busca boa troca o conjunto inteiro; busca que falha mantém o anterior. Com o cache cheio, ninguém
    espera a busca de outro: quem chega durante uma usa o conjunto que houver. Com o cache vazio não há
    o que usar, então quem chega espera a busca em andamento, até o tempo limite dela.
    """

    def __init__(self, jwks_url: str) -> None:
        self._cliente = jwt.PyJWKClient(jwks_url, cache_jwk_set=False, timeout=TEMPO_LIMITE_JWKS_S)
        self._chaves: dict[str | None, jwt.PyJWK] = {}
        self._buscado_em = self._tentado_em = float("-inf")
        self._falhou = True  # nada buscado ainda
        self._trava = threading.Lock()

    def obter(self, kid: str) -> jwt.PyJWK:
        if kid not in self._chaves or time.monotonic() - self._buscado_em >= VALIDADE_DO_JWKS_S:
            self._renovar()
        chave = self._chaves.get(kid)
        if chave is None:
            raise TokenRecusado("jwks_indisponivel" if self._falhou else "kid_desconhecido")
        return chave

    def _renovar(self) -> None:
        vazio = not self._chaves
        espera = TEMPO_LIMITE_JWKS_S + FOLGA_DA_ESPERA_S if vazio else 0
        if not self._trava.acquire(timeout=espera):
            return
        try:
            # relido com a trava: quem esperou vê o resultado da busca que esperou
            freio = ESPERA_COM_CACHE_VAZIO_S if not self._chaves else ESPERA_ENTRE_BUSCAS_S
            if time.monotonic() - self._tentado_em < freio:
                return
            self._tentado_em = time.monotonic()
            self._chaves = {chave.key_id: chave for chave in self._cliente.get_signing_keys()}
            self._buscado_em = self._tentado_em
            self._falhou = False
        except Exception as erro:
            self._falhou = True
            log.warning("jwks_busca_falhou", erro=type(erro).__name__)
        finally:
            self._trava.release()


class ValidadorDeToken:
    def __init__(self, jwks_url: str, issuer: str, audience: str) -> None:
        self._chaves = _ChavesDoJwks(jwks_url)
        self._issuer = issuer
        self._audience = audience

    def validar(self, token: str) -> dict[str, Any]:
        claims = self._decodificar(token, self._chave(token))
        for nome in ("sub", "preferred_username"):
            if not isinstance(claims[nome], str) or not claims[nome]:
                raise TokenRecusado("claim_ausente")
        return claims

    def _chave(self, token: str) -> jwt.PyJWK:
        try:
            cabecalho = jwt.get_unverified_header(token)
        except Exception:
            raise TokenRecusado("malformado") from None
        # antes de buscar chave: alg errado não gera chamada ao JWKS
        if cabecalho.get("alg") != ALGORITMO:
            raise TokenRecusado("alg")
        kid = cabecalho.get("kid")
        if not kid:
            raise TokenRecusado("kid_desconhecido")
        return self._chaves.obter(kid)

    def _decodificar(self, token: str, chave: jwt.PyJWK) -> dict[str, Any]:
        try:
            return jwt.decode(
                token,
                chave,
                algorithms=[ALGORITMO],
                audience=self._audience,
                issuer=self._issuer,
                leeway=FOLGA_DO_RELOGIO_S,
                options={"require": CLAIMS_EXIGIDAS},
            )
        except Exception as erro:
            motivo = next((m for tipo, m in _MOTIVOS if isinstance(erro, tipo)), "malformado")
            raise TokenRecusado(motivo) from None
