from collections.abc import Iterator

import pytest
from plataforma.banco import banco_descartavel, migrar


@pytest.fixture(scope="session")
def banco_migrado() -> Iterator[str]:
    with banco_descartavel() as nome:
        migrar(nome)
        yield nome
