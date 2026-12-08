"""Confere o piso de cobertura de ramos de cada pacote de app/.

Uso, da pasta backend/: pytest --cov --cov-report=json && python scripts/piso_cobertura.py
Pacote com código e sem nenhum ramo é medido pelas linhas, para não passar sem teste.
"""

import json
import sys
import tomllib
from pathlib import Path
from typing import Any

BACKEND = Path(__file__).resolve().parents[1]


def _somar(arquivos: dict[str, Any], pacote: str) -> dict[str, int]:
    chaves = ("num_statements", "covered_lines", "num_branches", "covered_branches")
    resumos = [d["summary"] for c, d in arquivos.items() if Path(c).parts[:2] == ("app", pacote)]
    return {chave: sum(r[chave] for r in resumos) for chave in chaves}


def _avaliar(pacote: str, total: dict[str, int], piso: float | None) -> tuple[bool, str]:
    if piso is None or piso <= 0:
        return False, f"{pacote}: sem piso maior que 0 em [tool.pampasentinel.cobertura]"
    if total["num_statements"] == 0:
        return True, f"{pacote}: sem linhas executáveis"
    tipo, feitos, de = "ramos", total["covered_branches"], total["num_branches"]
    if de == 0:
        tipo, feitos, de = "linhas", total["covered_lines"], total["num_statements"]
    percentual = 100 * feitos / de
    ok = percentual >= piso
    situacao = "OK" if ok else "ABAIXO DO PISO"
    return ok, f"{pacote}: {percentual:.1f}% de {tipo} ({feitos}/{de}), piso {piso}%: {situacao}"


def conferir(relatorio: Path, pyproject: Path, app: Path) -> list[tuple[bool, str]]:
    arquivos = json.loads(relatorio.read_text())["files"]
    pisos = tomllib.loads(pyproject.read_text())["tool"]["pampasentinel"]["cobertura"]
    pacotes = sorted(p.parent.name for p in app.glob("*/__init__.py"))
    return [_avaliar(p, _somar(arquivos, p), pisos.get(p)) for p in pacotes]


def main(backend: Path = BACKEND) -> int:
    relatorio = backend / "coverage.json"
    if not relatorio.is_file():
        print("sem coverage.json: rode antes `pytest --cov --cov-report=json`", file=sys.stderr)
        return 1
    resultados = conferir(relatorio, backend / "pyproject.toml", backend / "app")
    for _, linha in resultados:
        print(linha)
    return 0 if resultados and all(ok for ok, _ in resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
