"""Keycloak de mentira só no que é dele: um JWKS com chave RSA gerada em memória e os tokens do teste."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

ISSUER = "http://localhost:8190/realms/pampasentinel"
AUDIENCE = "pampasentinel-api"
KID = "chave-do-teste"
SUB = "6f1c2f0e-0000-4000-8000-00000000000a"
ORG = "00000000-0000-4000-8000-000000000001"


def nova_chave() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


class Emissor:
    """Assina tokens e serve o JWKS; `corpo` e `no_ar` deixam o teste estragar o serviço."""

    def __init__(self) -> None:
        self.chave = nova_chave()
        publica = json.loads(RSAAlgorithm.to_jwk(self.chave.public_key()))
        jwks = {"keys": [{**publica, "kid": KID, "use": "sig", "alg": "RS256"}]}
        self.corpo = json.dumps(jwks).encode()
        self.no_ar = True
        self.buscas = 0
        self.url = ""
        self.pedido_chegou = threading.Event()
        self.responder = threading.Event()  # limpo, a resposta fica presa até o set()
        self.responder.set()

    def claims(self, **mudancas: Any) -> dict[str, Any]:
        base = {
            "sub": SUB,
            "iss": ISSUER,
            "aud": AUDIENCE,
            "exp": int(time.time()) + 300,
            "preferred_username": "operador.dev",
            "name": "Operador de Dev",
            "realm_access": {"roles": ["offline_access", "operador"]},
            "organizacao_id": ORG,
        }
        base.update(mudancas)
        return {nome: valor for nome, valor in base.items() if valor is not None}

    def token(self, chave: rsa.RSAPrivateKey | None = None, kid: str = KID, **mudancas: Any) -> str:
        return jwt.encode(
            self.claims(**mudancas), chave or self.chave, algorithm="RS256", headers={"kid": kid}
        )


def handler(emissor: Emissor) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            emissor.buscas += 1
            emissor.pedido_chegou.set()
            emissor.responder.wait(10)
            self.send_response(200 if emissor.no_ar else 503)
            self.end_headers()
            self.wfile.write(emissor.corpo if emissor.no_ar else b"")

        def log_message(self, format: str, *args: Any) -> None:
            pass

    return Handler
