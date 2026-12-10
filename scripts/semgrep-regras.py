"""Junta os pacotes de regra do semgrep num YAML só, na saída padrão (D26).

Roda dentro da imagem do semgrep, que traz o ruamel.yaml: bash scripts/scanner.sh semgrep-atualizar
"""

import datetime
import sys
import urllib.request
from typing import Any

from ruamel.yaml import YAML

PACOTES = ("python", "typescript", "react", "dockerfile", "owasp-top-ten")
CABECALHO = """\
# Regras do gate semgrep (D26), dos pacotes {pacotes}.
# Baixado em {data}. Não edite à mão. Atualizar de propósito: bash scripts/scanner.sh semgrep-atualizar
# Cópia modificada pelo PampaSentinel: pacotes juntados, id repetido removido, ordenada por id e reformatada.
# Licença: Semgrep Rules License v1.0 (https://semgrep.dev/legal/rules-license). Só uso interno: a licença não
# permite distribuir as regras. O aviso de cada regra segue no campo "license".
"""


def baixar(pacote: str) -> list[dict[str, Any]]:
    pedido = urllib.request.Request(
        f"https://semgrep.dev/c/p/{pacote}", headers={"User-Agent": "semgrep-regras"}
    )
    with urllib.request.urlopen(pedido, timeout=90) as resposta:
        regras = YAML(typ="safe", pure=True).load(resposta.read())["rules"]
    if not regras:
        raise SystemExit(f"pacote {pacote} veio sem regras")
    print(f"p/{pacote}: {len(regras)} regras", file=sys.stderr)
    return list(regras)


def main() -> None:
    por_id = {regra["id"]: regra for pacote in PACOTES for regra in baixar(pacote)}
    print(f"sem repetição: {len(por_id)} regras", file=sys.stderr)
    yaml = YAML(typ="safe", pure=True)
    yaml.default_flow_style = False
    yaml.allow_unicode = True
    yaml.width = 4096
    pacotes = ", ".join(f"p/{pacote}" for pacote in PACOTES)
    sys.stdout.write(CABECALHO.format(pacotes=pacotes, data=datetime.date.today().isoformat()))
    yaml.dump({"rules": [por_id[chave] for chave in sorted(por_id)]}, sys.stdout)


if __name__ == "__main__":
    main()
