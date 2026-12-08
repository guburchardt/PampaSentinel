"""Validação do JWT do Keycloak: RS256 fixo, assinatura pela chave do JWKS, iss, aud, exp e claims.

Tudo que der errado vira TokenRecusado, com o motivo para o log. A recusa é o caminho de qualquer
falha, inclusive resposta inválida do JWKS: token nunca vira erro 500.
"""

from typing import Any

import jwt

ALGORITMO = "RS256"
FOLGA_DO_RELOGIO_S = 30
TEMPO_LIMITE_JWKS_S = 3
CLAIMS_EXIGIDAS = ["sub", "exp", "iss", "aud", "preferred_username"]

_MOTIVOS: tuple[tuple[type[Exception], str], ...] = (
    (jwt.ExpiredSignatureError, "expirado"),
    (jwt.InvalidAudienceError, "aud"),
    (jwt.InvalidIssuerError, "iss"),
    (jwt.InvalidSignatureError, "assinatura"),
    (jwt.InvalidAlgorithmError, "alg"),
    (jwt.MissingRequiredClaimError, "claim_ausente"),
)


class TokenRecusado(Exception):
    def __init__(self, motivo: str) -> None:
        super().__init__(motivo)
        self.motivo = motivo


class ValidadorDeToken:
    def __init__(self, jwks_url: str, issuer: str, audience: str) -> None:
        # cache_keys: chave já vista continua valendo com o Keycloak fora do ar
        self._jwks = jwt.PyJWKClient(jwks_url, cache_keys=True, timeout=TEMPO_LIMITE_JWKS_S)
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
        try:
            return self._jwks.get_signing_key(kid)
        except jwt.PyJWKClientConnectionError:
            raise TokenRecusado("jwks_indisponivel") from None
        except jwt.PyJWKClientError:
            raise TokenRecusado("kid_desconhecido") from None
        except Exception:
            raise TokenRecusado("jwks_indisponivel") from None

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
