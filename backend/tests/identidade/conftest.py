"""O JWKS sobe por HTTP local. Nada é substituído dentro da API: a config vem do ambiente."""

import threading
from collections.abc import Iterator
from http.server import ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient
from identidade.emissor import AUDIENCE, ISSUER, Emissor, handler

from app.identidade.api import validador
from app.main import app


@pytest.fixture
def emissor(monkeypatch: pytest.MonkeyPatch) -> Iterator[Emissor]:
    falso = Emissor()
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), handler(falso))
    threading.Thread(target=servidor.serve_forever, args=(0.01,), daemon=True).start()
    falso.url = f"http://127.0.0.1:{servidor.server_port}/certs"
    monkeypatch.setenv("OIDC_ISSUER", ISSUER)
    monkeypatch.setenv("OIDC_AUDIENCE", AUDIENCE)
    monkeypatch.setenv("OIDC_JWKS_URL", falso.url)
    validador.cache_clear()
    yield falso
    validador.cache_clear()
    servidor.shutdown()
    servidor.server_close()


@pytest.fixture
def cliente() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)
