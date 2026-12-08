"""Quem é o usuário, a partir das claims de um token já validado. Dono dos papéis e da organização."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID

PAPEIS_RECONHECIDOS = frozenset({"operador"})


@dataclass(frozen=True)
class Principal:
    sub: str
    usuario: str
    nome: str
    papeis: tuple[str, ...]
    organizacao_id: str | None


def _papeis(acesso: object) -> tuple[str, ...]:
    papeis = acesso.get("roles") if isinstance(acesso, dict) else None
    if not isinstance(papeis, list):
        return ()
    return tuple(sorted(PAPEIS_RECONHECIDOS.intersection(p for p in papeis if isinstance(p, str))))


def _uuid(valor: object) -> str | None:
    if not isinstance(valor, str):
        return None
    try:
        return str(UUID(valor))
    except ValueError:
        return None


def principal_das_claims(claims: Mapping[str, Any]) -> Principal:
    usuario = claims["preferred_username"]
    nome = claims.get("name")
    return Principal(
        sub=claims["sub"],
        usuario=usuario,
        nome=nome if isinstance(nome, str) and nome.strip() else usuario,
        papeis=_papeis(claims.get("realm_access")),
        organizacao_id=_uuid(claims.get("organizacao_id")),
    )
