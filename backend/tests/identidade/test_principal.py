from typing import Any

import pytest

from app.identidade.principal import Principal, principal_das_claims

ORG = "00000000-0000-4000-8000-000000000001"
BASE = {"sub": "s-1", "preferred_username": "maria.souza"}


def test_claims_completas() -> None:
    claims = {**BASE, "name": "Maria Souza", "organizacao_id": ORG.upper()}
    claims["realm_access"] = {"roles": ["uma_authorization", "operador", "default-roles-x"]}

    assert principal_das_claims(claims) == Principal("s-1", "maria.souza", "Maria Souza", ("operador",), ORG)


@pytest.mark.parametrize("nome", [None, "", "   ", 7])
def test_sem_nome_repete_o_usuario(nome: Any) -> None:
    assert principal_das_claims({**BASE, "name": nome}).nome == "maria.souza"


@pytest.mark.parametrize(
    "acesso",
    [None, "operador", {}, {"roles": "operador"}, {"roles": [1, {"a": 1}]}, {"roles": ["admin"]}],
)
def test_sem_papel_reconhecido_a_lista_e_vazia(acesso: Any) -> None:
    assert principal_das_claims({**BASE, "realm_access": acesso}).papeis == ()


@pytest.mark.parametrize("organizacao", [None, "", "nao-e-uuid", 1, [ORG]])
def test_organizacao_ausente_ou_malformada_vira_nula(organizacao: Any) -> None:
    assert principal_das_claims({**BASE, "organizacao_id": organizacao}).organizacao_id is None
