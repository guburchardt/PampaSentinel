import json
from pathlib import Path

import pytest

from scripts.piso_cobertura import main


def _projeto(raiz: Path, pisos: str, resumos: dict[str, tuple[int, int, int, int]]) -> Path:
    (raiz / "pyproject.toml").write_text(f"[tool.pampasentinel.cobertura]\n{pisos}\n")
    chaves = ("num_statements", "covered_lines", "num_branches", "covered_branches")
    arquivos = {}
    for pacote, numeros in resumos.items():
        (raiz / "app" / pacote).mkdir(parents=True)
        (raiz / "app" / pacote / "__init__.py").touch()
        arquivos[f"app/{pacote}/modulo.py"] = {"summary": dict(zip(chaves, numeros, strict=True))}
    (raiz / "coverage.json").write_text(json.dumps({"files": arquivos}))
    return raiz


@pytest.mark.parametrize(
    ("numeros", "codigo", "trecho"),
    [
        ((10, 10, 10, 8), 0, "80.0% de ramos (8/10)"),
        ((10, 10, 10, 7), 1, "ABAIXO DO PISO"),
        ((10, 0, 0, 0), 1, "0.0% de linhas (0/10)"),
        ((88, 62, 10, 10), 1, "73.5% de linhas e ramos (72/98)"),
        ((0, 0, 0, 0), 0, "sem linhas executáveis"),
    ],
)
def test_piso_por_pacote(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    numeros: tuple[int, int, int, int],
    codigo: int,
    trecho: str,
) -> None:
    projeto = _projeto(tmp_path, "alertas = 80", {"alertas": numeros})

    assert main(projeto) == codigo
    saida = capsys.readouterr().out
    assert "alertas" in saida and trecho in saida


@pytest.mark.parametrize("pisos", ["", "alertas = 0"])
def test_pacote_sem_piso_declarado_falha(tmp_path: Path, pisos: str) -> None:
    assert main(_projeto(tmp_path, pisos, {"alertas": (0, 0, 0, 0)})) == 1


def test_sem_relatorio_falha(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(tmp_path) == 1
    assert "coverage.json" in capsys.readouterr().err


def test_linhas_nao_cobertas_derrubam_piso_mesmo_com_ramos_cobertos(tmp_path: Path) -> None:
    projeto = _projeto(tmp_path, "plataforma = 90", {"plataforma": (88, 62, 10, 10)})

    assert main(projeto) == 1
