"""Emissor local do QA para o ajuste (3a) do CA-5: JWKS próprio e os tokens que mudam um campo por vez.

Uso (com o venv do backend): python qa/ca-5-emissor-local.py <arquivo-de-saida.json> <issuer> <aud>
Serve o JWKS em 127.0.0.1 (porta livre) até receber SIGTERM e grava no arquivo: a URL do JWKS e um token por caso.
Só o `.json` de saída carrega tokens; ele vive no tmp do script e some no fim.
"""

import base64
import hashlib
import hmac
import json
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

KID = "qa-emissor-local"


def b64(obj: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(obj, separators=(",", ":")).encode()).rstrip(b"=").decode()


def main(saida: str, issuer: str, aud: str) -> None:
    chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwks = json.dumps(
        {"keys": [{**json.loads(RSAAlgorithm.to_jwk(chave.public_key())), "kid": KID, "use": "sig", "alg": "RS256"}]}
    ).encode()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(jwks)

        def log_message(self, *_: object) -> None:
            pass

    servidor = HTTPServer(("127.0.0.1", 0), Handler)
    agora = int(time.time())
    base = {
        "sub": "00000000-0000-4000-8000-0000000000aa",
        "preferred_username": "qa.emissor.local",
        "iss": issuer,
        "aud": aud,
        "iat": agora,
        "exp": agora + 300,
    }

    def rs256(**mudancas: object) -> str:
        claims = {**base, **mudancas}
        return jwt.encode(claims, chave, algorithm="RS256", headers={"kid": KID})

    pem = chave.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    hs_msg = b64({"alg": "HS256", "typ": "JWT", "kid": KID}) + "." + b64(base)
    hs_sig = base64.urlsafe_b64encode(hmac.new(pem, hs_msg.encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
    tokens = {
        "controle": rs256(),
        "exp_menos_60s": rs256(exp=agora - 60),
        "iss_outro_realm": rs256(iss=issuer.rsplit("/", 1)[0] + "/master"),
        "aud_errada": rs256(aud="account"),
        "alg_none": b64({"alg": "none", "typ": "JWT"}) + "." + b64(base) + ".",
        "hs256_chave_publica": hs_msg + "." + hs_sig,
    }
    url = f"http://127.0.0.1:{servidor.server_address[1]}/jwks"
    with open(saida, "w") as arquivo:
        json.dump({"jwks_url": url, "tokens": tokens}, arquivo)
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=servidor.shutdown).start())
    servidor.serve_forever()


main(*sys.argv[1:4])
