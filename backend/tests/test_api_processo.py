"""A API como o CA-7 e o CA-9 a rodam: uvicorn de verdade, stdout e stderr juntos, SIGTERM."""

import json
import re
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

BACKEND = Path(__file__).resolve().parents[1]


def _porta_livre() -> int:
    with socket.socket() as soquete:
        soquete.bind(("127.0.0.1", 0))
        return int(soquete.getsockname()[1])


def _esperar_resposta(cliente: httpx.Client, url: str, processo: subprocess.Popen[str]) -> httpx.Response:
    limite = time.monotonic() + 10
    while True:
        try:
            return cliente.get(url)
        except httpx.TransportError:
            assert processo.poll() is None and time.monotonic() < limite, "a API não subiu"
            time.sleep(0.05)


def test_toda_linha_e_json_e_sigterm_encerra_a_api(monkeypatch: pytest.MonkeyPatch) -> None:
    # proxy herdado de quem roda a suíte: a conversa com a API local não pode passar por ele
    for nome in ("HTTP_PROXY", "http_proxy"):
        monkeypatch.setenv(nome, "http://127.0.0.1:1")
    for nome in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(nome, raising=False)
    porta = _porta_livre()
    comando = [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(porta)]
    processo = subprocess.Popen(
        comando, cwd=BACKEND, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    try:
        base = f"http://127.0.0.1:{porta}"
        with httpx.Client(trust_env=False, timeout=1) as cliente:
            assert _esperar_resposta(cliente, f"{base}/health/live", processo).status_code == 200
            for _ in range(2):
                cliente.get(f"{base}/nao-existe?segredo=abc", headers={"Authorization": "Bearer abc.def"})
        processo.send_signal(signal.SIGTERM)
        saida, _ = processo.communicate(timeout=10)
    finally:
        processo.kill()
        processo.wait()

    linhas = [json.loads(linha) for linha in saida.splitlines()]

    # o uvicorn reenvia o SIGTERM a si mesmo depois do shutdown limpo
    assert processo.returncode in (0, -signal.SIGTERM)
    assert all("trace_id" in linha for linha in linhas)
    assert {"pronto", "encerrado"} <= {linha["event"] for linha in linhas}
    assert "segredo=abc" not in saida and "authorization" not in saida.lower()
    assert "nao-existe" not in saida
    requisicoes = [linha for linha in linhas if linha["event"] == "http_requisicao"]
    assert [(r["rota"], r["status"]) for r in requisicoes] == [("/health/live", 200), *[(None, 404)] * 2]
    ids = [r["trace_id"] for r in requisicoes]
    assert all(re.fullmatch(r"[0-9a-f]{32}", i) for i in ids) and len(set(ids)) == 3
