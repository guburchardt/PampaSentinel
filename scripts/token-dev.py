#!/usr/bin/env python3
"""Imprime um access token real do Keycloak de dev, pelo fluxo authorization code + PKCE S256.

Usa o usuário de dev do .env da raiz (variável de ambiente prevalece) e só a biblioteca padrão.
"""

import argparse
import base64
import hashlib
import json
import os
import secrets
import sys
from html.parser import HTMLParser
from http.cookiejar import CookieJar, DefaultCookiePolicy
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, OpenerDirector, build_opener

ARQUIVO_ENV = Path(__file__).resolve().parent.parent / ".env"
TEMPO_LIMITE_S = 15


class Falha(Exception):
    pass


class _SemRedirecionar(HTTPRedirectHandler):
    """O redirect_uri não tem servidor: o code é lido do cabeçalho Location."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


class _AcaoDoLogin(HTMLParser):
    acao: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        atributos = dict(attrs)
        if tag == "form" and atributos.get("id") == "kc-form-login":
            self.acao = atributos.get("action")


def ler_config() -> dict[str, str]:
    config: dict[str, str] = {}
    if ARQUIVO_ENV.is_file():
        for linha in ARQUIVO_ENV.read_text().splitlines():
            nome, separador, valor = linha.partition("=")
            if separador and not nome.startswith("#"):
                config[nome.strip()] = valor.strip()
    config.update(os.environ)
    for nome in ("OIDC_ISSUER", "KEYCLOAK_DEV_USUARIO", "KEYCLOAK_DEV_SENHA"):
        if not config.get(nome):
            raise Falha(f"variável {nome} ausente ou vazia no .env da raiz")
    return config


def novo_navegador() -> OpenerDirector:
    # O Keycloak marca os cookies como Secure mesmo em http://localhost; o navegador os devolve,
    # o cookiejar só devolveria com "http" na lista.
    cookies = CookieJar(DefaultCookiePolicy(secure_protocols=("https", "http")))
    return build_opener(HTTPCookieProcessor(cookies), _SemRedirecionar())


def abrir(navegador: OpenerDirector, url: str, dados: dict[str, str] | None = None) -> Any:
    corpo = urlencode(dados).encode() if dados else None
    try:
        return navegador.open(url, data=corpo, timeout=TEMPO_LIMITE_S)
    except HTTPError as erro:
        return erro
    except URLError as erro:
        raise Falha(f"Keycloak inacessível em {urlsplit(url).netloc}: {erro.reason}") from erro


def obter_code(navegador: OpenerDirector, config: dict[str, str], pedido: dict[str, str]) -> str:
    base = f"{config['OIDC_ISSUER']}/protocol/openid-connect/auth"
    pagina = abrir(navegador, f"{base}?{urlencode(pedido)}")
    formulario = _AcaoDoLogin()
    formulario.feed(pagina.read().decode())
    if not formulario.acao:
        raise Falha(
            f"sem formulário de login (HTTP {pagina.status}); confira client e redirect_uri"
        )
    credenciais = {
        "username": config["KEYCLOAK_DEV_USUARIO"],
        "password": config["KEYCLOAK_DEV_SENHA"],
    }
    resposta = abrir(navegador, formulario.acao, credenciais)
    destino = str(resposta.headers.get("Location", ""))
    if not destino.startswith(pedido["redirect_uri"]):
        raise Falha(f"login recusado (HTTP {resposta.status}); confira o usuário e a senha de dev")
    retorno = parse_qs(urlsplit(destino).query)
    if retorno.get("state") != [pedido["state"]] or "code" not in retorno:
        raise Falha(f"retorno sem code: {retorno.get('error', ['state divergente'])[0]}")
    return retorno["code"][0]


def obter_token(config: dict[str, str], client: str, redirect_uri: str) -> str:
    verificador = secrets.token_urlsafe(48)
    resumo = hashlib.sha256(verificador.encode()).digest()
    pedido = {
        "response_type": "code",
        "client_id": client,
        "redirect_uri": redirect_uri,
        "scope": "openid",
        "state": secrets.token_urlsafe(16),
        "code_challenge": base64.urlsafe_b64encode(resumo).rstrip(b"=").decode(),
        "code_challenge_method": "S256",
    }
    navegador = novo_navegador()
    troca = {
        "grant_type": "authorization_code",
        "client_id": client,
        "redirect_uri": redirect_uri,
        "code": obter_code(navegador, config, pedido),
        "code_verifier": verificador,
    }
    resposta = abrir(navegador, f"{config['OIDC_ISSUER']}/protocol/openid-connect/token", troca)
    corpo = json.load(resposta)
    if resposta.status != 200:
        raise Falha(f"troca do code falhou (HTTP {resposta.status}): {corpo.get('error')}")
    return str(corpo["access_token"])


def main() -> int:
    argumentos = argparse.ArgumentParser(description=__doc__)
    argumentos.add_argument("--client", default="pampasentinel-web")
    argumentos.add_argument("--redirect-uri", default="http://localhost:5173/callback")
    opcoes = argumentos.parse_args()
    try:
        print(obter_token(ler_config(), opcoes.client, opcoes.redirect_uri))
    except Falha as falha:
        print(f"token-dev: {falha}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
