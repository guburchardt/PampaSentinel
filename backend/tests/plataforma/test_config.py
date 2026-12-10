import pytest
from pydantic import ValidationError

from app.plataforma.config import ARQUIVO_ENV, Config

EXEMPLO = ARQUIVO_ENV.with_name(".env.example")


def test_todo_campo_da_config_esta_no_env_example() -> None:
    linhas = EXEMPLO.read_text().splitlines()
    chaves = {linha.split("=", 1)[0].strip() for linha in linhas if "=" in linha and linha[0] != "#"}

    faltando = {campo.upper() for campo in Config.model_fields} - chaves

    assert not faltando, f"sem linha no .env.example: {sorted(faltando)}"


def test_env_fica_na_raiz_do_repo() -> None:
    assert (ARQUIVO_ENV.parent / "AGENTS.md").is_file()


def test_nivel_de_log_invalido_falha_sem_repetir_o_valor(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOG_NIVEL", "valor-que-nao-pode-aparecer")

    with pytest.raises(ValidationError) as erro:
        Config()

    assert "valor-que-nao-pode-aparecer" not in str(erro.value)
