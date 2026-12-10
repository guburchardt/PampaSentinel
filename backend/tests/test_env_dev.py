"""scripts/env-dev.sh: senha vazia ganha valor, nada é impresso e o .env fica só do dono (D19)."""

import shutil
import stat
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def _rodar(pasta: Path, env_inicial: str) -> tuple[str, str]:
    (pasta / "scripts").mkdir()
    shutil.copy(RAIZ / "scripts" / "env-dev.sh", pasta / "scripts")
    shutil.copy(RAIZ / ".env.example", pasta)
    destino = pasta / ".env"
    destino.write_text(env_inicial)
    destino.chmod(0o664)
    feito = subprocess.run(
        ["bash", str(pasta / "scripts" / "env-dev.sh")], capture_output=True, text=True, check=True
    )
    return feito.stdout + feito.stderr, destino.read_text()


def _ultimo(env: str, nome: str) -> str:
    return [linha.split("=", 1)[1] for linha in env.splitlines() if linha.startswith(f"{nome}=")][-1]


def test_senha_vazia_ganha_valor_sem_imprimir_e_linha_existente_fica(tmp_path: Path) -> None:
    saida, env = _rodar(tmp_path, "DB_ADMIN_SENHA=\nREDIS_SENHA=minha-senha-de-dev\nDB_NOME=outro\n")

    senha = _ultimo(env, "DB_ADMIN_SENHA")
    assert len(senha) == 48
    assert senha not in saida
    assert "acrescentada: DB_ADMIN_SENHA" in saida
    assert _ultimo(env, "REDIS_SENHA") == "minha-senha-de-dev"
    assert _ultimo(env, "DB_NOME") == "outro"


def test_env_fica_so_para_o_dono(tmp_path: Path) -> None:
    _rodar(tmp_path, "")

    assert stat.S_IMODE((tmp_path / ".env").stat().st_mode) == 0o600
