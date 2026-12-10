# RELATÓRIOS
Escrita: QA, Revisor, Segurança e Maestro, só acrescentando acima da âncora final, com `maestri note edit` (nunca
`note write`). Só achados com ID; o resto fica nos arquivos de ENTREGA.

## [REV-T01-1] <título> — 🔴 — lente: <…> — etapa: <tarefa|gate> — <data>
Cenário: … · Esperado: … · Obtido: … · Prova: <comando e saída, ou mutante>
Reverificado: <quem, quando, prova> | pendente

## [REV-R1-SPEC-1..14] Verificabilidade dos CAs — 7 🔴, 7 🟡 — lente: verificabilidade — etapa: Gate 1 — 2026-12-08
Detalhe: .maestri/entregas/R1-SPEC-VER-Revisor.md · Fechados: reescritas aceitas na SPEC, seção "Ajustes do Gate 1".
Reverificado: não aplicável (o Maestro aplicou as reescritas do próprio Revisor, literais)

## Escapes (teste manual do Gustavo)
### [ESC-1] <o que> — categoria: <semântica|UI|contrato|…> — devia ter sido pego em: <gate> — por que não: <…> — mudança no kit: <…>

## [REV-R1-A1-1] Piso de cobertura ignora linhas não cobertas quando há ramos no pacote — 🟡 — lente: corretude e semântica — etapa: R1-A1 — 2026-12-08
Arquivo: `backend/scripts/piso_cobertura.py:27-30`
Cenário: pacote `plataforma` com `log.py` 100% coberto (62/62 linhas, 10/10 ramos) e `config.py` (0/7) + `erros.py` (0/19) totalmente sem testes (cobertura combinada `coverage.py`: 72/98 = 73,5%, abaixo do piso de 90%).
Esperado: `piso_cobertura.py` sai com código 1 nomeando `plataforma` abaixo do piso de 90%.
Obtido: sai com código 0 e imprime `plataforma: 100.0% de ramos (10/10), piso 90%: OK`, porque `_avaliar` descarta `covered_lines`/`num_statements` assim que `num_branches > 0`.
Prova: em cópia descartável no commit `753413a`, `uv run pytest --cov --cov-report=json tests/plataforma/test_log.py -q && uv run python scripts/piso_cobertura.py` saiu 0 com `config.py` e `erros.py` em 0,0%.
Teste que falha (entra em `backend/tests/test_piso_cobertura.py`):
```python
def test_linhas_nao_cobertas_derrubam_piso_mesmo_com_ramos_cobertos(tmp_path: Path) -> None:
    projeto = _projeto(tmp_path, "plataforma = 90", {"plataforma": (88, 62, 10, 10)})

    assert main(projeto) == 1
```
Comando e saída vermelha (cópia descartável): `uv run pytest tests/test_piso_cobertura.py -k linhas_nao_cobertas --no-header -q` → `FAILED ... AssertionError: assert 0 == 1` (`plataforma: 100.0% de ramos (10/10), piso 90%: OK`).
Correção sugerida: usar a fórmula padrão de branch coverage do `coverage.py`, `(covered_lines + covered_branches) / (num_statements + num_branches)` (que reduz naturalmente para linhas quando `num_branches == 0`).
Reverificado: Revisor, 2026-12-09, R1-A-REVERIF2. Em `fdc2190`, `test_linhas_nao_cobertas_derrubam_piso_mesmo_com_ramos_cobertos` passou: `plataforma` teve 100% de ramos e 73,5% de linhas e ramos (72/98), abaixo do piso de 90%, com retorno 1. Na cópia sem `abe986d`, o mesmo teste falhou com `assert 0 == 1`.

## [REV-R1-A1-2] `uvicorn.error` ignora `LOG_NIVEL=WARNING`/`ERROR` — 🟡 — lente: corretude e semântica — etapa: R1-A1 — 2026-12-08
Arquivo: `backend/app/plataforma/log.py:108-112`
Cenário: subir a API com `LOG_NIVEL=WARNING` sob uvicorn real (`uv run uvicorn app.main:app --port 8140`).
Esperado: nenhum evento `level="info"` emitido (nem de `app.main` nem de `uvicorn.error`).
Obtido: `_assumir_uvicorn` limpa `handlers` e ativa `propagate = True`, mas não reseta `logger.setLevel(logging.NOTSET)`; como o `dictConfig` do uvicorn fixa `level=INFO` em `uvicorn`/`uvicorn.error`, saem 8 linhas `info` de `uvicorn.error` mesmo com `LOG_NIVEL=WARNING`.
Prova: em cópia descartável (`LOG_NIVEL=WARNING`, uvicorn na porta 8140), saíram 8 linhas `info uvicorn.error` (`Started server process`, `Uvicorn running...`, etc.).
Teste que falha (entra em `backend/tests/plataforma/test_log.py`):
```python
def test_uvicorn_error_respeita_log_nivel_warning(monkeypatch: pytest.MonkeyPatch) -> None:
    import io, json
    from app.plataforma.log import configurar_log

    uvicorn_err = logging.getLogger("uvicorn.error")
    nivel_anterior = uvicorn_err.level
    raiz = logging.getLogger()
    handlers_ant, nivel_ant = raiz.handlers[:], raiz.level
    saida = io.StringIO()
    try:
        uvicorn_err.setLevel(logging.INFO)
        with monkeypatch.context() as troca:
            troca.setattr(sys, "stdout", saida)
            configurar_log("pampasentinel-api", "WARNING")
        uvicorn_err.info("Started server process")
        linhas = [json.loads(l) for l in saida.getvalue().splitlines()]
        assert linhas == []
    finally:
        uvicorn_err.setLevel(nivel_anterior)
        raiz.handlers = handlers_ant
        raiz.setLevel(nivel_ant)
```
Comando e saída vermelha (cópia descartável): `uv run pytest tests/plataforma/test_log.py -k uvicorn_error_respeita --no-header -q` → `FAILED ... AssertionError: assert [{'event': 'Started server process', 'level': 'info', 'logger': 'uvicorn.error', ...}] == []`.
Correção sugerida: adicionar `logger.setLevel(logging.NOTSET)` no loop de `_assumir_uvicorn`.
Reverificado: Revisor, 2026-12-09, R1-A-POL2-REVERIF. Sem `logger.setLevel(logging.NOTSET)`, `test_uvicorn_error_respeita_log_nivel_warning` ficou vermelho (1 falhou, 8 passaram em `test_log.py`). Teste do achado verde em `c6beef1`; correção `c4b7d24`. No Uvicorn real em `6877173`, com `LOG_NIVEL=WARNING`: `/health/live` 200, SIGTERM encerrou o processo e `uvicorn.error` emitiu 0 eventos INFO.

## [REV-R1-A1-3] `test_api_processo.py` falha em ambientes com `HTTP_PROXY` sem `NO_PROXY=127.0.0.1` — 🟡 — lente: corretude — etapa: R1-A1 — 2026-12-08
Arquivo: `backend/tests/test_api_processo.py:26,41`
Cenário: rodar `cd backend && uv run pytest tests/test_api_processo.py` num ambiente com `HTTP_PROXY` configurado e sem `NO_PROXY=127.0.0.1` (como o ambiente padrão de agente).
Esperado: o teste acessa a API local em `127.0.0.1:<porta>` diretamente e passa.
Obtido: `httpx.get(...)` usa `trust_env=True` por padrão, envia o tráfego de loopback ao proxy HTTP e falha (`400 Bad Request: Direct IP access is not allowed` ou `AssertionError: a API não subiu`).
Prova: `HTTP_PROXY=http://127.0.0.1:1 http_proxy=http://127.0.0.1:1 uv run pytest tests/test_api_processo.py --no-header -q` (cópia descartável) → `FAILED tests/test_api_processo.py::test_toda_linha_e_json_e_sigterm_encerra_a_api - AssertionError: a API não subiu`.
Correção sugerida: abrir `with httpx.Client(trust_env=False, timeout=1) as cliente:` e usar `cliente.get(...)` no teste.
Reverificado: Revisor, 2026-12-09, R1-A-POL2-REVERIF. Com proxy em `127.0.0.1:1`, remover a linha `NO_PROXY/no_proxy` de `tests/conftest.py` faz `test_api_processo.py` falhar. O cenário passou em `c6beef1`; `9e053f5` centraliza a correção de `a9d500f`.

## [REV-R1-A1-4] `erros.py` ainda não suporta códigos distintos por status (401 `nao_autenticado` vs `token_invalido` da D23) — 🔵 — lente: consumidores — etapa: R1-A1 — 2026-12-08
Arquivo: `backend/app/plataforma/erros.py:19-28`
Cenário: `_erro_http` descarta `erro.detail` e mapeia só `status_code` em `{404, 405, 500}`, devolvendo `codigo: "erro_http"` para qualquer `HTTPException(401, ...)`. Em R1-A1 não há rota 401 (e classe sem uso quebraria `vulture`), mas ao implementar R1-A3 (`/api/me`) é preciso estender `app/plataforma/erros.py` (ex.: `ErroApi(status, codigo, mensagem)`) em vez de duplicar o envelope fora do módulo dono.
Reverificado: não aplicável (nota para R1-A3)

## [REV-R1-A1-5] Loggers `httpx`/`httpcore` permanecem em `INFO` — 🔵 — lente: corretude (vault) — etapa: R1-A1 — 2026-12-08
Arquivo: `backend/app/plataforma/log.py:108-116`
Cenário: com `LOG_NIVEL=INFO`, `httpx` loga URLs completas (visto na saída do pytest), o que pode expor query strings quando `httpx` entrar em produção na Rodada 2 (`patterns/redacao-de-id-inclui-logger-de-lib-http.md`).
Correção sugerida: elevar `httpx` e `httpcore` para `WARNING` em `configurar_log` quando `httpx` virar dependência de produção.
Reverificado: não aplicável (sugestão preventiva)

## [REV-R1-C1-1] `scripts/env-dev.sh` mantém permissão `664`/`644` quando `.env` já foi copiado do `.env.example` — 🟡 — lente: semântica do usuário — etapa: R1-C1 — 2026-12-08
Arquivo: `scripts/env-dev.sh:8-9`
Cenário: seguir o fluxo literal do CA-1 (`cp .env.example .env && bash scripts/env-dev.sh`).
Esperado: o `.env` com as senhas aleatórias geradas fica restrito ao dono (`600`).
Obtido: `umask 077` + `touch "$destino"` só aplica `600` ao criar arquivo novo; sobre um `.env` já criado por `cp`, as senhas são gravadas mantendo permissão `664` (world-readable).
Prova (cópia descartável em `2c503b8`):
```bash
rm -f .env && cp .env.example .env && bash scripts/env-dev.sh >/dev/null
test "$(stat -c '%a' .env)" = "600"
```
Saída vermelha: `stat -c '%a' .env` devolveu `664` (exit 1 no `test`).
Correção sugerida: adicionar `chmod 600 "$destino"` logo após `touch "$destino"`.
Reverificado: Revisor, 2026-12-08, commit 3765385 (cópia `git worktree` de 5f6e399, removida). FECHADO. Prova repetida: `cp .env.example .env` → 664; `bash scripts/env-dev.sh` → 600, `test "$(stat -c '%a' .env)" = 600` exit 0, 7 senhas preenchidas; `chmod 644 .env` + segunda execução → 600. O diff põe `chmod 600` logo depois do `touch` (único consumidor: o próprio script; o `gates-mordem.sh` usa link para o `.env`, e o chmod segue o link). Sem teste na suíte: o achado trouxe só a prova em bash, sem caminho.

## [REV-R1-C1-2] `cp .env.example .env && bash scripts/env-dev.sh` deixa chaves `*_SENHA` duplicadas no `.env` — 🔵 — lente: semântica do usuário — etapa: R1-C1 — 2026-12-08
Arquivo: `scripts/env-dev.sh:15-24`
Cenário: ao copiar `.env.example` para `.env` e rodar `env-dev.sh`, cada `*_SENHA` aparece vazia no meio do arquivo e preenchida no fim (conforme D19 "não toca em linha existente"). Compose e `python-dotenv` usam a última ocorrência, mas se o desenvolvedor editar a primeira linha vazia na seção do serviço, a linha no fim sobrescreve silenciosamente sua edição.
Correção sugerida: adicionar uma linha de comentário separadora antes das variáveis acrescentadas (ou documentar no cabeçalho do `.env.example`).
Reverificado: não aplicável (sugestão de usabilidade; segue D19)

## [REV-R1-C1-3] Porta do Redis hardcoded em `6390` no compose apesar de `REDIS_PORTA` no `.env.example` — 🔵 — lente: corretude — etapa: R1-C1 — 2026-12-08
Arquivo: `infra/compose.servicos.yml:49`
Cenário: `postgres` usa `${DB_PORTA:-5442}` e `rabbitmq` usa `${RABBITMQ_PORTA:-5682}`, mas `redis` fixa `127.0.0.1:6390:6379`. Segue literalmente a tabela D19 (que marca `REDIS_PORTA` só para backend), mas trocar `REDIS_PORTA` no `.env` (ex.: floor) deixaria backend e compose em portas diferentes.
Correção sugerida: usar `"127.0.0.1:${REDIS_PORTA:-6390}:6379"`.
Reverificado: não aplicável (sugestão)

## Segurança — R1-A3-SEG (AppSec da autenticação) — 2026-12-08
Escopo: 753413a..fe03d9f (identidade/, main.py CORS, erros.py, pyjwt). Provas com chave RSA em memória, JWKS falso e
API em 127.0.0.1:8140 (`/tmp/claude-1000/s/927664111187/scratchpad/prova/prova_api.py`). Sem 🔴.

Conferido sem achado (executado): alg none, HS256 com a chave pública, assinatura de outra chave, exp −60 s, iss master,
aud account, sub não texto, preferred_username lista, kid dict/lista, `abc`, `a.b.c`, token de 6000 bytes, Basic,
`Bearer ` vazio → 401, nunca 500 (16 casos). CORS: preflight de http://localhost:5173 → 200 com ACAO; de
http://evil.example e `null` → 400 sem ACAO; sem ACAC. Log (69 linhas): todas com trace_id; `eyJ` 0, `bearer` 0,
`authorization` 0; o 401 loga só `motivo`. uv.lock: pyjwt 2.15.1, cryptography 51.0.1, cffi 2.1.1, pycparser 3.12, do
PyPI com hash sha256.

### SEG-R1-A3-1 — Chave retirada do JWKS continua aceita para sempre · 🟡 Médio
- Local: `backend/app/identidade/token.py:36` (`PyJWKClient(..., cache_keys=True)`).
- Causa: `cache_keys=True` põe `get_signing_key` num `lru_cache` sem expiração (docstring do PyJWT 2.15.1: "no
  time-based expiration"). Chave já vista nunca volta ao JWKS: rotação no Keycloak depois de vazamento da chave não
  revoga os tokens forjados com ela até reiniciar a API.
- Prova: teste abaixo; JWKS troca para só a chave nova e o relógio anda 601 s → `DID NOT RAISE TokenRecusado`.
- Correção: cache próprio por kid, trocado inteiro a cada busca bem-sucedida do JWKS (chave que saiu do JWKS sai do
  cache), mantido na falha da busca (stale-if-error, para a Q-CA5-1). A guarda `..._guarda_keycloak_fora...` (verde
  hoje) tem de seguir verde.
- Reverificado: Segurança, 2026-12-09, cópia isolada de f2bbcfb (bc0c7e3 + D28), API real na 8440 com proxy de JWKS próprio (repassa ao Keycloak 8190, que não foi tocado). FECHADO. Prova: token real do usuário de dev → 200; com o conjunto vencido (302 s) e o JWKS travado → 200 em 3,02 s (stale-if-error, Q-CA5-1); JWKS trocado para só uma chave nova (rotação) → o mesmo token 401 `kid_desconhecido`, nas duas tentativas. Teste: `tests/identidade/test_seg_r1_a3.py` igual ao entregue (só reflow do ruff): verde no HEAD; com o token.py de bc0c7e3~1, `DID NOT RAISE TokenRecusado`. 🔵 sem cartão: a requisição que pega a renovação do conjunto vencido com o Keycloak lento paga até 3 s, uma por 30 s.

### SEG-R1-A3-2 — Keycloak lento ou fora: cada token anônimo com kid novo vira uma busca de 3 s em fila · 🟡 Médio
- Local: `backend/app/identidade/token.py:57-64`, com o PyJWT 2.15.1 (`jwks_client.py:263-298`).
- Causa: o cooldown de 30 s do PyJWKClient só conta busca bem-sucedida (`_last_successful_fetch`); na falha, todo kid
  desconhecido força outra busca. As buscas rodam sob `self._client_lock`, uma por vez, e cada uma prende uma thread
  do pool do FastAPI (a dependência é `def`) por até `timeout=3`. Mesma classe de
  `mistakes/throttle-condicionado-ao-cache-quente-nao-protege-no-cold-start`.
- Prova (medido, API real na 8140, JWKS respondendo em 10 s, 31 s depois da última busca boa): 45 requisições
  anônimas com kid aleatório → 40 buscas ao JWKS, 120,2 s até a última resposta (401); usuário legítimo com chave em
  cache: 200 em 17,1 s (antes, 0,002 s). `/health/live` (async) segue em 0,00 s. No pytest, JWKS fora: 10 tokens → 10
  buscas.
- Correção: no mesmo cache da SEG-1, marcar a TENTATIVA de busca (sucesso ou falha) e não buscar de novo antes do
  cooldown; kid desconhecido dentro do cooldown → 401 na hora; a busca não deve segurar as threads que só leem o cache
  (lock sem espera: quem não consegue o lock usa o conjunto atual).
- Reverificado: Segurança, 2026-12-09, mesma cópia e API 8440. FECHADO, e a D28 não reabre. Cache cheio, 31 s depois da última busca, JWKS respondendo em 10 s, 45 anônimos com kid aleatório: 1 busca, todos 401, máx 3,02 s (só quem fez a busca), mediana 0,05 s; legítimo no meio → 200 em 0,002 s (antes: 40 buscas, 120 s, legítimo 17,1 s). D28 (API recém-subida, cache vazio, JWKS lento): 100 e 300 clientes anônimos em laço por 20 s (12.433 e 11.520 requisições) → 4 buscas, uma a cada ~5 s, sem crescer com a carga; espera máx 3,41 s e 3,83 s (teto de 4 s da trava), mediana 0,08 s e 0,28 s; `/health/live` 0,001 s; JWKS de volta em t=10 s → legítimo 200 em 5,1 s, mesmo com 300 clientes. O cache só fica vazio antes da primeira busca boa (busca boa sem chave de assinatura levanta erro e mantém o conjunto), então a espera vale só na partida, quando ninguém autentica de qualquer forma. Teste: `test_seg_r1_a3.py` (`assert 10 <= 1` com o token.py antigo) e `test_d28.py` (2 failed com o token.py de f2bbcfb~1: 8 requisições juntas → `jwks_indisponivel` em vez de 200); verdes no HEAD.

Teste dos dois achados, entra como `backend/tests/identidade/test_seg_r1_a3.py` (usa `identidade.emissor`):
```python
"""SEG-R1-A3: chave revogada no JWKS e busca do JWKS sem freio quando o Keycloak falha."""

import json
import threading
import time
import uuid
from collections.abc import Iterator
from http.server import ThreadingHTTPServer

import pytest
from identidade.emissor import KID, Emissor, handler, nova_chave
from jwt.algorithms import RSAAlgorithm

from app.identidade.token import TokenRecusado, ValidadorDeToken

ISSUER = "http://localhost:8190/realms/pampasentinel"
AUDIENCE = "pampasentinel-api"


@pytest.fixture
def jwks() -> Iterator[Emissor]:
    falso = Emissor()
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), handler(falso))
    threading.Thread(target=servidor.serve_forever, args=(0.01,), daemon=True).start()
    falso.url = f"http://127.0.0.1:{servidor.server_port}/certs"
    yield falso
    servidor.shutdown()
    servidor.server_close()


def _adiantar_relogio(monkeypatch: pytest.MonkeyPatch, segundos: float) -> None:
    monotonic, agora = time.monotonic, time.time
    monkeypatch.setattr(time, "monotonic", lambda: monotonic() + segundos)
    monkeypatch.setattr(time, "time", lambda: agora() + segundos)


def _jwks_so_com_chave_nova(jwks: Emissor) -> None:
    publica = json.loads(RSAAlgorithm.to_jwk(nova_chave().public_key()))
    jwks.corpo = json.dumps({"keys": [{**publica, "kid": "chave-nova", "use": "sig", "alg": "RS256"}]}).encode()


def test_seg_r1_a3_1_chave_retirada_do_jwks_e_recusada_depois_do_refresh(
    jwks: Emissor, monkeypatch: pytest.MonkeyPatch
) -> None:
    validador = ValidadorDeToken(jwks.url, ISSUER, AUDIENCE)
    token = jwks.token(exp=int(time.time()) + 3600)
    validador.validar(token)

    _jwks_so_com_chave_nova(jwks)  # rotação no Keycloak: a chave antiga sai do JWKS
    _adiantar_relogio(monkeypatch, 601)  # bem além do lifespan de 300 s do JWKS

    with pytest.raises(TokenRecusado):
        validador.validar(token)


def test_seg_r1_a3_1_guarda_keycloak_fora_com_chave_conhecida_segue_valendo(
    jwks: Emissor, monkeypatch: pytest.MonkeyPatch
) -> None:
    validador = ValidadorDeToken(jwks.url, ISSUER, AUDIENCE)
    token = jwks.token(exp=int(time.time()) + 3600)
    validador.validar(token)

    jwks.no_ar = False
    _adiantar_relogio(monkeypatch, 601)

    assert validador.validar(token)["sub"]  # Q-CA5-1: JWKS fora do ar, chave já vista → 200


def test_seg_r1_a3_2_jwks_fora_do_ar_kid_aleatorio_nao_gera_uma_busca_por_requisicao(jwks: Emissor) -> None:
    jwks.no_ar = False
    validador = ValidadorDeToken(jwks.url, ISSUER, AUDIENCE)

    for _ in range(10):
        with pytest.raises(TokenRecusado):
            validador.validar(jwks.token(kid=str(uuid.uuid4())))

    assert jwks.buscas <= 1, f"{jwks.buscas} buscas ao JWKS para 10 tokens anônimos"


def test_seg_r1_a3_2_kid_conhecido_segue_sem_busca(jwks: Emissor) -> None:
    validador = ValidadorDeToken(jwks.url, ISSUER, AUDIENCE)
    validador.validar(jwks.token(kid=KID))
    assert jwks.buscas == 1
```
Saída vermelha (cópia em fe03d9f+R1-C2): `uv run pytest tests/identidade/test_seg_r1_a3.py -q` → `2 failed, 2 passed`;
SEG-1 `Failed: DID NOT RAISE TokenRecusado`; SEG-2 `AssertionError: 10 buscas ao JWKS para 10 tokens anônimos`.

Observações (🔵, sem cartão): a API não confere `typ == "Bearer"` nem `azp`; hoje o ID token não leva
`pampasentinel-api` (mapper com `id.token.claim: false`, lido no realm JSON, não executado contra o Keycloak), então não
há confusão de token. Fila anotada, não verificada: exceções `minimumReleaseAgeExclude` do pnpm em `frontend/` (R1-B1).

### R1-C2-SEG — Segurança — 2026-12-08 — Keycloak: realm, clients, usuário de dev, token-dev.py (6f27d43, 0c2d0aa)
Veredito: APROVADO sem 🔴; 1 🟡 (cartão de polimento da faixa C) e 2 🔵. Provas num Keycloak descartável
(26.8.2, mesmo digest, realm do HEAD, porta 8290, removido no fim) e leitura só-GET no da 8190 (mesma config).

**SEG-R1-C2-1 🟡 Realm sem proteção contra força bruta e sem política de senha**
- Local: `infra/keycloak/pampasentinel-realm.json` (raiz do realm). Na 8190: `bruteForceProtected False`, `passwordPolicy None`.
- Prova: 50 senhas erradas pelo formulário de login em 3,8 s, todas recusadas, e a senha certa entra em seguida; pelo
  grant de senha do `admin-cli` (SEG-R1-C2-2), 50 em 2,8 s (todas 400) e a certa → 200. Sem bloqueio nem atraso.
- Correção: no JSON, `"bruteForceProtected": true, "failureFactor": 5, "waitIncrementSeconds": 60,
  "maxFailureWaitSeconds": 900, "permanentLockout": false, "passwordPolicy": "length(12) and notUsername"`.
  Validada no descartável (por API de admin): 6 erros → a senha certa é recusada. Efeito colateral: teste que erre a
  senha 5 vezes trava o usuário de dev por 60 s ou mais (o CA-6 erra 1); a senha do `env-dev.sh` (48 caracteres) passa.
- Reverificado: Segurança, 2026-12-08 07:51–07:58, commit edc1211 (realm igual em e5f3f65 nos 6 campos), Keycloak 26.8.2 descartável na 18190, fluxo code + PKCE pelo formulário. FECHADO. Prova: realm importado com `bruteForceProtected True, failureFactor 5, waitIncrementSeconds 60, maxFailureWaitSeconds 900, permanentLockout False, passwordPolicy length(12) and notUsername`; contador zerado → 4 erros espaçados 1,5 s → senha certa emite code (302); 5 erros espaçados → `disabled True, numTemporaryLockouts 1`, senha certa sem code e grant de senha do `admin-cli` → 400 `invalid_grant`; 65 s depois a senha certa entra (302). 1 erro + certa → 302 (caso do CA-6). Política por API de admin: 11 caracteres → 400 `invalidPasswordMinLengthMessage`; senha = usuário → 400 `invalidPasswordNotUsernameMessage`; 12 caracteres → 204. Efeito colateral (🔵, sem cartão): o `quickLoginCheckMilliSeconds 1000` padrão do Keycloak também vale: 2 erros em menos de 1 s → trava de 60 s (provado); teste que erre a senha duas vezes seguidas trava o usuário de dev por 1 min. NÃO VERIFICADO: o realm novo na 8190 compartilhada (será recriada depois do R1-B7).

**SEG-R1-C2-2 🔵 `admin-cli` do realm aceita grant de senha (padrão do Keycloak)**
- Prova: `grant_type=password, client_id=admin-cli` com o usuário de dev → 200 (aud = URL de admin, sem
  `organizacao_id`). Esse token na API → 401; na API de admin → 403. É o caminho sem tela da força bruta acima.
- Correção: client `admin-cli` no JSON com `directAccessGrantsEnabled: false` (validado por API: `unauthorized_client`).
  NÃO VERIFICADO: o import com um `admin-cli` parcial no JSON; o executor confere pelo export.

**SEG-R1-C2-3 🔵 Client web consegue offline token que sobrevive ao logout**
- Prova: code + PKCE com `scope=openid offline_access` no `pampasentinel-web` → refresh `typ Offline`, validade 30 dias;
  logout RP com `id_token_hint` → 302; o offline token ainda faz refresh (200) e pode ser reusado (200), sem rotação.
  O front pede só `openid profile` (`frontend/src/auth/oidc.ts:13`); explorar exige XSS em 5173.
- Correção: tirar `offline_access` dos escopos opcionais do `pampasentinel-web` (validado: `error=invalid_scope`);
  opcional `revokeRefreshToken: true`.

Conferido e OK (com execução): grant de senha no web → `unauthorized_client`; `token`, `id_token token` e `code token`
→ `unauthorized_client`; PKCE ausente ou `plain` → `invalid_request`; troca sem verifier ou com verifier errado →
`invalid_grant`; code reusado → `invalid_grant`; 11 variações de redirect_uri (query, `/../`, sufixo, barra final,
127.0.0.1, https, outro host, `@`, porta 5174, maiúsculas) → 400; `post_logout_redirect_uri` fora do exato → 400;
refresh com `Origin: http://evil.example` → 403 `Invalid origin`; `Host`/`X-Forwarded-Host` forjado não muda o
issuer; `organizacao_id` pela Account API → 400 `error-user-attribute-read-only`; `firstName` com HTML → 400;
cadastro desligado; 8190 só em 127.0.0.1 e a 9000 sem publicação; senhas de admin e de dev (48 caracteres) com 0
ocorrências no working tree e no histórico (`git grep -F`, `git log --all -S`); `.env` no `.gitignore`; tokens de
`admin-cli` e `account-console` na API da 8040 → 401, do web → 200.
Observação: o usuário troca o próprio e-mail pela Account API (204); `emailVerified` vira false e o claim `email` do
token muda. A API não deve usar `email` como identidade (hoje usa `sub`, não li o código da API além do caixa-preta).

## R1-A2-SEG — Segurança — 2026-12-08 (commits 711a426..c37521b)
Veredito: APROVADO COM RESSALVA. Nenhum 🔴. 1 🟡 (vai ao cartão de polimento da faixa A), 2 🔵.
Provado como `pampa_app` em banco descartável `pampasentinel_seg_*` (apagado), 40 casos: sem CREATE em `dados`, `public`
nem no banco; TRUNCATE, ALTER TABLE DISABLE/NO FORCE, DROP/CREATE POLICY, SET ROLE dados_dono, SET SESSION
AUTHORIZATION, COPY FROM PROGRAM, pg_read_file e UPDATE em alembic_version → permission denied; `row_security=off` →
erro, 0 linhas; GRANT de não dono → WARNING, ACL sem mudança. RLS: A=3, B=2, C=0, sem contexto=0, `''`=0, malformado e
`'<A>' OR true --` → erro de uuid; A filtrando B → 0; INSERT B, UPDATE A→B, ON CONFLICT DO NOTHING com B e ON CONFLICT
DO UPDATE em id de B → "new row violates row-level security policy"; DELETE de B → 0; pg_stats da sonda vazio; erro
como oráculo (1/0 só em linha de B) não dispara. Pool com 1 conexão via `transacao`: A=3, seguinte sem org=0, após
exceção contexto `''`. Senha: role criada com hash SCRAM; `alembic upgrade head` sem senha nem "SCRAM" na saída;
cluster com `log_statement=none`, Postgres só em 127.0.0.1:5442.

### SEG-R1-A2-1 🟡 Migração aceita calada `pampa_app` pré-existente que fura o RLS
- Local: `backend/migrations/versions/0001_base.py:21-24` (`_criar_role` sai se a role existe) e `:33-40`.
- Cenário (Postgres descartável da mesma imagem, porta própria): (a) `CREATE ROLE pampa_app LOGIN BYPASSRLS` antes;
  `alembic upgrade head` → exit 0; como `pampa_app`, sem SET LOCAL, `count(*)` da sonda = 5 (esperado 0).
  (b) `GRANT dados_dono TO pampa_app` antes; migração → exit 0; `pampa_app` roda `ALTER TABLE dados.sonda_rls NO FORCE
  ROW LEVEL SECURITY` e `DISABLE ROW LEVEL SECURITY` → OK, `count(*)` = 5. A suíte confere `rolbypassrls` no cluster de
  teste, mas não pertença a role, e a migração em outro ambiente não confere nada.
- Correção recomendada: depois de `_criar_role` de `pampa_app`, sempre `ALTER ROLE pampa_app NOSUPERUSER NOCREATEDB
  NOCREATEROLE NOBYPASSRLS` (e `NOLOGIN NOBYPASSRLS` nos `*_dono`), e falhar com mensagem se `pampa_app` for membro de
  qualquer role (`pg_auth_members`). Conferido na cópia: com essa correção, `tests/plataforma/` → 48 passed.
- Teste que falha (fim de `backend/tests/plataforma/test_migracao.py`, mais `from typing import LiteralString` nos
  imports). Atenção: ele altera `pampa_app` do cluster por ~1 s e desfaz no `finally`.
```python
@pytest.mark.parametrize(
    ("estragar", "consertar"),
    [
        ("ALTER ROLE pampa_app BYPASSRLS", "ALTER ROLE pampa_app NOBYPASSRLS"),
        ("GRANT dados_dono TO pampa_app", "REVOKE dados_dono FROM pampa_app"),
    ],
    ids=["bypassrls", "membro_do_dono"],
)
def test_migracao_nao_aceita_calada_role_da_aplicacao_que_fura_a_politica(
    estragar: LiteralString, consertar: LiteralString
) -> None:
    """SEG-R1-A2-1: role pré-existente com poder a mais não passa calada pela migração."""
    with banco_descartavel() as banco, conectar("postgres") as servidor:
        servidor.execute(estragar)
        try:
            try:
                migrar(banco)
            except (Exception, SystemExit):
                return  # a migração recusou a role: correto
            fura = _um(
                banco,
                """
                SELECT r.rolsuper OR r.rolbypassrls OR EXISTS (
                  SELECT 1 FROM pg_auth_members m JOIN pg_roles d ON d.oid = m.roleid
                   WHERE m.member = r.oid AND d.rolname LIKE '%\_dono')
                  FROM pg_roles r WHERE r.rolname = 'pampa_app'
                """,
            )
            assert fura is False, "migração saiu com sucesso e pampa_app continua furando o RLS"
        finally:
            servidor.execute(consertar)
```
  Comando (cópia em worktree, Postgres descartável): `python -m pytest tests/plataforma/test_migracao.py -k
  fura_a_politica` → `2 failed` (`assert True is False`, nos dois ids). Ruff check e format limpos.
- Reverificado: Segurança, 2026-12-09, cópia de f2bbcfb (05f8ff6), Postgres descartável da mesma imagem na 15442 (removido), `alembic upgrade head` pela CLI. FECHADO. Sem a correção: BYPASSRLS → exit 0, `pampa_app` sem SET LOCAL conta 5; membro de `dados_dono` → exit 0, NO FORCE e DISABLE ROW LEVEL SECURITY → OK, conta 5. No HEAD: os dois → exit 0 com a role rebaixada (`super=f bypass=f membro_de=0`), conta 0, NO FORCE e DISABLE → `must be owner of table sonda_rls`. Teste da suíte igual ao entregue (`'%\\_dono'` no lugar de `'%\_dono'`, mesmo SQL): `test_migracao.py` 13 passed no HEAD, 5 failed com o 0001 de 05f8ff6~1. 🔵 sem cartão (resíduo): a correção não confere `rolreplication`; `ALTER ROLE pampa_app REPLICATION` antes → migração exit 0 com `replication=t`. Não explorável hoje: `pg_basebackup` do host → `no pg_hba.conf entry for replication connection from host 172.17.0.1`; slot lógico → `wal_level >= logical` exigido (mesmo pg_hba e `wal_level=replica` no Postgres do compose, lidos). Sugestão: pôr `rolreplication` em PODER_A_MAIS e NOREPLICATION no ALTER.

### SEG-R1-A2-2 🔵 Estado de sessão sobrevive na conexão do pool
- Local: `backend/app/plataforma/db.py:14-27` (pool sem `reset`).
- Cenário: pool com 1 conexão; um uso de `pool.connection()` fora de `transacao` faz
  `set_config('app.organizacao_id', '<A>', false)` e commit; o uso cru seguinte conta 4 linhas (as de A). `transacao`
  não é afetada (o SET LOCAL sobrepõe). Tabela temporária (`CREATE TEMP TABLE`, permitido a `pampa_app`) também fica.
  Precisa de outro defeito (código que use a conexão crua com set de sessão) para virar vazamento.
- Correção recomendada: `reset=` no `AsyncConnectionPool` com `DISCARD ALL`, ou `transacao` como única porta (sem
  `pool.connection()` direto fora de `db.py`, conferido pelo import-linter ou grep no CI).

### SEG-R1-A2-3 🔵 Total de linhas de todas as organizações por metadado
- Local: `dados.sonda_rls` (identidade `bigint`) e catálogo.
- Cenário: org C (0 linhas visíveis) lê `pg_class.reltuples` = 5, `EXPLAIN` com estimativa, e `nextval` da identidade
  devolve o próximo id (volume global de escrita). Comportamento normal do Postgres.
- Correção recomendada: só registrar; em tabela de negócio cujo volume por organização seja sensível, chave `uuid` e
  sem `USAGE` na sequência.

Cobertura: revisei `0001_base.py`, `0002_dados_sonda_rls.py`, `env.py`, `alembic.ini`, `db.py`, `config.py`
(c37521b). Não revisei: o resto do diff de 711a426..c37521b fora da pasta do cartão (front de R1-B2) nem o uso de
`transacao` pela API (working tree de outra faixa).
## [REV-R1-B-1] `matchPath` com `end: true` deixa o `tablist` fora do `Tab` se entrar sub-rota sob `AppShell` — 🔵 — lente: corretude e consumidores — etapa: R1-B1+B2 — 2026-12-08
Arquivo: `frontend/src/components/AppShell.tsx:13` e `frontend/src/components/SideNav.tsx:55`
Cenário: quando rodadas futuras adicionarem sub-rotas filhas sob `AppShell` (ex.: `/alertas/:id`), `matchPath(rota, pathname)` (com `end: true` por padrão) retorna `null`, fazendo `selecionada = -1`.
Esperado: a aba pai segue selecionada (ou pelo menos a primeira aba mantém `tabIndex={0}`), preservando o acesso por teclado ao `tablist` e `aria-labelledby` no `tabpanel`.
Obtido: em R1-B2 não ocorre (só existem as 6 rotas exatas e `*` redireciona para `/visao-geral`), mas sob qualquer sub-rota todas as 6 abas receberiam `tabIndex={-1}` e o `tablist` sairia da ordem de `Tab`.
Correção sugerida: ao introduzir sub-rotas nas próximas rodadas, trocar para `matchPath({ path: rota, end: false }, pathname)` e garantir fallback `tabIndex={indice === Math.max(selecionada, 0) ? 0 : -1}`.
Reverificado: não aplicável (sugestão 🔵 para rodadas futuras)

### R1-B3-SEG — Segurança — AppSec do front de autenticação (711a426..889a1be) — 2026-12-08
Veredito: APROVADO, sem 🔴 nem 🟡. Prova: sonda Playwright contra 5173 + Keycloak 8190 reais (scratchpad seg/auth-probe.mjs, cors.mjs).
- Fluxo: auth com response_type=code, code_challenge_method=S256, challenge de 43, state; redirect_uri fixo /callback.
- Token: 0 eyJ em localStorage/sessionStorage/document.cookie; cookies só do Keycloak (path /realms/pampasentinel/, KEYCLOAK_IDENTITY httpOnly); Authorization só para localhost:8040/api/me; token em nenhuma URL; Voltar depois do login não reabre /callback?code.
- Callback: forjado /?code=abc&state=xyz → 0 chamadas ao /token, volta ao login; callback real reaberto num contexto novo → 0 chamadas ao /token; code reusado no Keycloak → 400 invalid_grant. Open redirect: //evil.example/, /\evil.example, /callback?x=1 → login com redirect_uri local; destino() só devolve rota de ABAS.
- Logout: /logout com id_token_hint e post_logout_redirect_uri=5173/; depois: form de senha, Voltar sem shell, refresh → 400 invalid_grant, userinfo → 401.
- CORS do Keycloak: refresh com Origin evil.example → 403 sem ACAO; com 5173 → 200 e ACAO=5173.
- Bundle (vite build em scratch): 0 dos 9 segredos do .env; só VITE_API_URL, VITE_OIDC_AUTHORITY, VITE_OIDC_CLIENT_ID; sem source map. Dev server: /@fs/<raiz>/.env e /@fs/etc/passwd → 403.

SEG-R1-B3-1 · 🔵 · Sem CSP nem cabeçalhos de segurança · frontend/index.html, servidor do front
Cenário: curl -sI http://localhost:5173/ → nenhum Content-Security-Policy, X-Frame-Options, X-Content-Type-Options nem Referrer-Policy. O token só em memória protege contra leitura de storage, não contra XSS: um script injetado lê o user do UserManager. Hoje não há XSS (nome do /api/me vai por JSX) e só existe o dev server.
Correção: quando o front tiver servidor de produção, CSP com default-src 'self'; connect-src 'self' <API> <Keycloak>; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; mais nosniff e Referrer-Policy no-referrer.

SEG-R1-B3-2 · 🔵 · Access token segue válido na API até o exp depois do Sair · validação offline do JWT (contexto identidade)
Cenário: no logout, o access token tinha 283 s de vida; o Keycloak o recusa (userinfo 401) e mata o refresh, mas a API valida por JWKS sem consultar sessão. Não executado contra a API (não estava na 8040); dedução da validação offline provada no CA-5 (JWKS em cache → 200).
Correção: aceitar no protótipo (vida de 5 min); se pedir revogação imediata, introspecção ou checagem de sid numa rodada futura.

SEG-R1-B3-3 · 🔵 · minimumReleaseAgeExclude libera typescript-eslint 8.75.0 recém-publicado, sem decisão D · frontend/pnpm-workspace.yaml
Cenário: cache do pnpm: typescript-eslint e @typescript-eslint/parser 8.75.0 publicados em 2026-12-07T17:06Z; o scaffold (440920c) instalou cerca de 14 h depois, com 11 pacotes isentos da quarentena. São devDependencies que rodam no lint com acesso ao .env da raiz. Mitigado: versão exata e integrity sha512 no lockfile. Não há decisão D para a isenção (grep em DECISÕES e decisoes*.md).
Correção: depois de 2026-12-08T17:06Z (8.75.0 com mais de 24 h), apagar a lista minimumReleaseAgeExclude e rodar pnpm install --frozen-lockfile; enquanto isso, registrar a isenção como decisão.

Cobertura: revisei frontend/src/auth/, src/api/cliente.ts, env.ts, main.tsx, App.tsx, vite.config.ts, pnpm-workspace.yaml, diff do pnpm-lock.yaml (oidc-client-ts 3.5.0, react-oidc-context 3.3.1, jwt-decode 4.0.0, todos de registry.npmjs.org com sha512) e o client no realm JSON. Não revisei: CVEs conhecidas das versões (sem rede; pnpm audit é gate do CI), renovação silenciosa por refresh ao vivo (não esperei o exp), backend.
## [REV-R1-A23-1] `sub` ou `preferred_username` composto só de espaços é aceito por `ValidadorDeToken` — 🔵 — lente: corretude e consumidores — etapa: R1-A2+A3 — 2026-12-08
Arquivo: `backend/app/identidade/token.py:42-43`
Cenário: token RS256 assinado pelo emissor com `sub="   "` ou `preferred_username="   "` (apenas espaços em branco).
Esperado: `ValidadorDeToken.validar` recusa com `TokenRecusado("claim_ausente")`, alinhado ao critério de `principal.py:42` que já usa `.strip()` em `name`.
Obtido: `not claims[nome]` avalia como `False` para `"   "` e o token é aceito (`sub='   '` / `usuario='   '`). Não bloqueia porque exige assinatura RS256 do emissor e o Keycloak não emite usuário/sub só com espaços.
Prova: sonda em `backend/` contra `ValidadorDeToken` com `emissor.token(sub="   ")` e `emissor.token(preferred_username="   ")` → ambos `ACEITO`.
Correção sugerida: trocar `not claims[nome]` por `not claims[nome].strip()` em `backend/app/identidade/token.py:42`.
Reverificado: não aplicável (sugestão 🔵)

### R1-C4-SEG — Segurança — exceções dos scanners e cadeia de suprimentos (2026-12-08)
Escopo: f389bfe..b211243, `.trivyignore.yaml`, `.gitleaksignore`, `.gitleaks.toml`, `.semgrepignore`, `infra/postgres/Dockerfile`, `Makefile`, `scripts/gate.sh`, `scripts/scanner.sh`. Provas em cópia (`git worktree` em b211243, removida) e clone descartável.

- **SEG-R1-C4-1 🟡 — gate gitleaks vermelho no HEAD limpo.** Local: `backend/tests/plataforma/test_log.py:75`. Em b211243, `bash scripts/scanner.sh gitleaks` → exit 1: histórico "24 commits scanned, no leaks found", mas o modo `dir` acusa `backend/tests/plataforma/test_log.py:generic-api-key:75`. O `.gitleaksignore` (FIX2) isenta só a impressão do histórico (`commit:arquivo:regra:linha`); a do modo `dir` não tem commit. O valor é falso (JWT montado à mão: cabeçalho só `alg`, carga só `sub`). CA-8 ex. 1 ("branch limpo → 0") falha. Correção: montar o token em tempo de execução no teste (como o `qa/ca-8.sh`), mantendo o prefixo `eyJ` que a asserção usa; não acrescentar linha de `dir` no ignore.
- **SEG-R1-C4-2 🟡 — semgrep com regras baixadas ao vivo: veredito muda sem o repo mudar.** Local: `scripts/scanner.sh` (`--config p/...`). A imagem é fixada por digest, as regras não. Em b211243 o gate falha hoje com `package_managers.uv.uv-missing-dependency-cooldown` em `backend/pyproject.toml:34` (`[tool.uv]` sem `exclude-newer`). O inverso também vale: regra retirada do pacote passa calada. Sem rede o gate falha fechado (exit 2, provado). Correção: (a) decidir o achado: `exclude-newer = "7 days"` em `[tool.uv]` (uv 0.11.14 na máquina; o front já tem o equivalente do pnpm); (b) versionar os pacotes de regra num arquivo datado no repo e rodar com `--config <arquivo>`, atualizando de propósito.
  - Reverificado: Segurança, 2026-12-08 07:53–07:55, commit 6bbbd5e, `make gate-semgrep` em cópia limpa (`git worktree`, removida). PARCIAL: (b) FECHADO, (a) ABERTO. Prova (b): `rodar --network none` (scanner.sh:46) e `--config semgrep-regras.yml` (datado 2026-12-08, 492 regras, 272 aplicáveis): o scan completa sem rede, logo nenhuma regra vem de fora; na cópia com `exclude-newer = "7 days"` posto à mão → 0 achados, exit 0; mais `subprocess.call(cmd, shell=True)` num arquivo novo → `subprocess-shell-true` bloqueante, exit 2 (o gate morde). Sem efeito colateral no gitleaks: 31 commits, histórico sem vazamento com o arquivo de regras; o vermelho do modo `dir` segue sendo só o SEG-R1-C4-1 (`test_log.py`). Resíduo (a): no HEAD limpo `make gate-semgrep` → exit 2, `uv-missing-dependency-cooldown` em `backend/pyproject.toml:30` (`[tool.uv]` sem `exclude-newer`; o working tree do backend também não tem). O R1-C-POL só pedia D26 (b); D26 (a) precisa de cartão do Backend. Risco não técnico: o cabeçalho do arquivo diz que a licença das regras não permite distribuir; versionado no repo, publicar o repo seria distribuir (ação do Gustavo).
- **SEG-R1-C4-3 🔵 — validade das exceções do trivy só no texto.** Local: `.trivyignore.yaml`. O trivy 0.77 aplica `expired_at`: com `expired_at: 2026-12-01` em CVE-2025-61726, o scan da imagem volta a acusar a CVE e sai 1 (provado). Correção: `expired_at: 2027-01-07` em cada entrada. Motivo do gosu pode subir de nível: o binário (gosu 1.20, go1.24.6) não liga `net`, `net/url`, `net/http`, `net/mail`, `mime`, `crypto/tls`, `crypto/x509`, `encoding/asn1`, `encoding/xml`, `html/template` nem `os.(*Root)` (0 símbolos no pclntab; controle `os/exec` = 12). As 26 CVEs estão em pacotes ausentes do binário.
- **SEG-R1-C4-4 🔵 — trivy `fs` lê só dependência de produção.** Inventário: `uv.lock` 30 de 76, `pnpm-lock.yaml` 14 de 316. Com `--include-dev-deps`: 76 e 316, 0 HIGH/CRITICAL hoje (exit 0). Correção: acrescentar `--include-dev-deps` ao `fs`.
- **SEG-R1-C4-5 🔵 — exceção de cadeia de suprimentos sem motivo e data.** Local: `frontend/pnpm-workspace.yaml` (`minimumReleaseAgeExclude`, 11 pacotes `@typescript-eslint/*@8.75.0`, desde 440920c). Versão exata (bom), mas sem motivo, data nem revisão, fora da regra de D20. Correção: comentário com motivo e data, e retirar quando a versão passar da idade mínima.

Sem achado (provado): DS-0002 vale (o Postgres em uso roda como uid 999, porta só em 127.0.0.1:5442), com alcance por caminho. As 26 CVEs do gosu casam por id e caminho: 26 suprimidas, 0 sobra, nas duas imagens (`:gate` 7b66bfae e a do compose 3df41fbb). As 4 linhas do `.gitleaksignore` são valores falsos (variáveis de shell, literal curto que não decodifica, JWT montado à mão). Um commit novo na mesma linha volta a ser acusado (provado em clone). Nenhum dos 9 segredos do `.env` aparece no histórico nem na árvore varrida. Falha fechada sem Docker (exit 1), semgrep sem rede (exit 2) e trivy sem rede e sem cache (exit 1). Imagens de scanner e base do Postgres fixadas por digest; socket do Docker não montado. Histórico: 3 refs, 24 commits com diff (+1 merge vazio).
Cobertura: os arquivos do cartão e o diff do intervalo. Fora: os outros 12 gates, `gates-mordem.sh`, o compose e o realm.
## [REV-R1-C-1] `scripts/token-dev.py` não trata resposta não-JSON do endpoint de token nem comentário indentado no `.env` — 🔵 — lente: corretude e consumidores — etapa: R1-C (C2) — 2026-12-08
Arquivo: `scripts/token-dev.py:51,121`
Cenário: (a) se o endpoint `/protocol/openid-connect/token` devolver erro 502/503 com corpo HTML ou vazio, `json.load(resposta)` levanta `json.JSONDecodeError` fora de `Falha` e imprime traceback em vez do erro formatado `token-dev: ...`; (b) linha comentada com espaço à esquerda (`  # CHAVE=valor`) em `.env` não é filtrada por `not nome.startswith("#")`.
Esperado: erro amigável em stderr com saída 1 via `Falha` em resposta não-JSON e comentários indentados ignorados.
Obtido: `JSONDecodeError` sem captura na L121 e verificação sem `.lstrip()` na L51. Não bloqueia porque o Keycloak de dev responde JSON em 200/4xx e `env-dev.sh` escreve comentários na coluna 0.
Correção sugerida: capturar `json.JSONDecodeError` convertendo em `Falha` na L121 e usar `not nome.lstrip().startswith("#")` na L51.
Reverificado: não aplicável (sugestão 🔵)

## [REV-R1-C-2] `scripts/scanner.sh` constrói a imagem do Postgres para o Trivy a partir de `$raiz/infra/postgres` em vez de `$foto/infra/postgres` — 🔵 — lente: corretude e consumidores — etapa: R1-C (C4) — 2026-12-08
Arquivo: `scripts/scanner.sh:57`
Cenário: o comentário na L3 diz que o scanner só vê a foto dos arquivos não ignorados pelo git (`$foto`), mas `trivy_()` passa `"$raiz/infra/postgres"` ao `docker build`. Se um arquivo ignorado pelo git (ex.: `.env` ou arquivo temporário) existir em `infra/postgres/`, entra no contexto do build.
Esperado: usar `"$foto/infra/postgres"` para manter o mesmo isolamento da foto em todos os scanners.
Obtido: hoje `infra/postgres/` só contém `Dockerfile` e não faz `COPY`, então não há impacto atual.
Correção sugerida: trocar `"$raiz/infra/postgres"` por `"$foto/infra/postgres"` em `scripts/scanner.sh:57`.
Reverificado: não aplicável (sugestão 🔵)


### R1-B5-SEG — Segurança — tema de login do Keycloak (2026-12-08)
Escopo: b211243..9534c34 (`infra/keycloak/themes/pampasentinel/`, `loginTheme`/`displayName` no realm JSON, montagem em `infra/compose.servicos.yml`). Provas com curl contra o Keycloak 26.8.2 já no ar em 8190 (não recriado). Veredito: sem 🔴 nem 🟡; o tema não bloqueia.

Conferido sem achado:
- Superfície de template: o tema só traz `theme.properties`, 2 CSS, 2 fontes e LICENSE; nenhum `.ftl` nem `messages_*.properties`. Os templates são os do `keycloak.v2`. Usuário `<img src=x onerror=alert(1)>${7*7}` volta escapado (`value="&lt;img ... ${7*7}"`, sem avaliação). Página de erro com `client_id=<script>alert(1)</script>` → 400 no tema, payload não refletido.
- Recursos externos: a página referencia só `/resources/g2wgr/...` (mesma origem); CSS sem `@import` nem URL externa; fontes por caminho relativo. `woff2` com sha256 igual ao de `@fontsource/ibm-plex-sans@5.3.1` do lockfile (`3b6469…`, `896085…`); LICENSE é a OFL 1.1.
- Enumeração: senha errada para `operador.dev` e usuário inexistente → mesma mensagem "Nome de usuário ou senha inválida." e mesmo HTML (diff só em nonce, tab_id e o usuário ecoado). HTML sem versão do Keycloak.
- Montagem: as duas montagens com `rw=false` (`docker inspect`). O tema também fica visível em `data/import`, mas o log mostra só o realm importado. Travessia em `/resources/.../pampasentinel/..%2f..` → 404; `--path-as-is ../../..` → 400.

- **SEG-R1-B5-1 🔵 — realm sem proteção contra força bruta.** Fora do tema, mas na mesma tela. Local: `infra/keycloak/pampasentinel-realm.json` (sem `bruteForceProtected`). Prova: 30 POSTs com senha errada para `operador.dev` e depois a senha certa → `302 http://localhost:5173/callback?...&code=***`; nenhuma trava nem atraso. Mitigação atual: porta só em 127.0.0.1, realm de dev. Correção: `"bruteForceProtected": true` com trava temporária (`permanentLockout: false`, `failureFactor` acima do que os E2E de senha errada gastam), antes de qualquer ambiente fora da máquina.
- **SEG-R1-B5-2 🔵 — CSP do login é a padrão do Keycloak.** Local: realm (sem `browserSecurityHeaders`). Cabeçalho: `frame-src 'self'; frame-ancestors 'self'; object-src 'none';`, sem `default-src`/`script-src`/`style-src`/`font-src`. Sem exploração: não achei injeção. O tema só usa a mesma origem, então não impede endurecer. Correção: `browserSecurityHeaders.contentSecurityPolicy` com `default-src 'self'` e o mínimo que o `keycloak.v2` pede. NÃO VERIFICADO: compatibilidade dos scripts inline do `keycloak.v2` com essa CSP; testar em container próprio antes.

Cobertura: revisei o diff inteiro do 9534c34 (tema, realm, compose, teste de paridade). Timing medido: 15 logins por grupo, senha errada de usuário existente e usuário inexistente, média 0,026 s nos dois. Não revisei: telas de logout e de troca de senha ao vivo, Playwright (as provas foram por HTTP).
### SEG-R1-ME-1 · 🔵 Baixo · API da 8040 recusa todo token: JWKS passa pelo proxy do agy (R1-DIAG-ME)
- Local: ambiente do processo 8040 (PID 1147828, pai `uv run` 1147820, avô `agy` 474612); efeito em `backend/app/identidade/token.py:58-60` (`get_signing_key` → `PyJWKClientConnectionError` → `jwks_indisponivel`). Código está certo (fail-closed).
- Causa: a 8040 foi subida pelo agente Antigravity e herdou `HTTP_PROXY/HTTPS_PROXY/http_proxy/https_proxy=http://127.0.0.1:32977` (proxy do próprio `agy`), sem `NO_PROXY`. O `PyJWKClient` usa `urllib.request.urlopen`, que respeita essas variáveis; o proxy devolve 403 para `localhost:8190`.
- Prova (2026-12-08 04:44-04:45, mesmo token, mesmo `.env`): HEAD 6bbbd5e na 8240 → 200; working tree (cópia) na 8240 → 200; HEAD na 8240 com as 4 variáveis de proxy → 401, log `{"motivo": "jwks_indisponivel", "event": "token_recusado"}`; `curl -x http://127.0.0.1:32977 .../openid-connect/certs` → 403, direto → 200.
- Correção recomendada: reiniciar a 8040 sem as variáveis de proxy (`env -u HTTP_PROXY -u HTTPS_PROXY -u http_proxy -u https_proxy uv run uvicorn ...` ou `NO_PROXY=localhost,127.0.0.1`), por quem é dono dela. Opcional: o comando de dev no AGENTS.md/README com `NO_PROXY=localhost,127.0.0.1`. Sem mudança de código.
## [REV-R1-A23-2] Resposta HTTP 500 não inclui `Access-Control-Allow-Origin` para a origem do front — 🟡 — lente: semântica do usuário — etapa: R1-A2+A3 — 2026-12-08
Arquivo: `backend/app/main.py:29-37` (em `fe03d9f`; linhas 43-51 na árvore atual) e `backend/app/plataforma/erros.py:44-51`
Cenário: front em `http://localhost:5173` faz `GET /api/me` com `Origin: http://localhost:5173` e ocorre uma exceção não tratada no backend (500).
Esperado: assim como no 401 (`test_front_consegue_ler_o_401`), 404 e 405, a resposta 500 devolve `Access-Control-Allow-Origin: http://localhost:5173` para que o navegador permita ao front ler o envelope D23 (`codigo: "erro_interno"`, `mensagem`, `trace_id`).
Obtido: `app.add_exception_handler(Exception, _erro_interno)` liga o handler ao `ServerErrorMiddleware` do Starlette, que fica fora do `CORSMiddleware`. A resposta 500 sai sem `Access-Control-Allow-Origin` (`Headers({'content-length': '68', 'content-type': 'application/json'})`); no navegador o `fetch()` é bloqueado por CORS (`TypeError: Failed to fetch`) e o front não consegue ler `codigo`, `mensagem` nem `trace_id`.
Prova (teste que falha — entra em `backend/tests/identidade/test_api_me.py`):
```python
def test_front_consegue_ler_o_500(
    cliente: TestClient, emissor: Emissor, monkeypatch: pytest.MonkeyPatch
) -> None:
    def quebrar(_: object) -> object:
        raise RuntimeError("falha inesperada")

    monkeypatch.setattr("app.identidade.api.principal_das_claims", quebrar)

    resposta = cliente.get("/api/me", headers={**_bearer(emissor.token()), "Origin": ORIGEM})

    assert resposta.status_code == 500
    assert resposta.json()["codigo"] == "erro_interno"
    assert resposta.headers.get("access-control-allow-origin") == ORIGEM
```
Comando (em cópia descartável `git worktree add`): `systemd-run --user --scope -q -p MemoryMax=8G -p MemorySwapMax=0 uv run pytest tests/identidade/test_api_me.py -k test_front_consegue_ler_o_500 -v`
Saída vermelha: `FAILED tests/identidade/test_api_me.py::test_front_consegue_ler_o_500 - AssertionError: assert None == 'http://localhost:5173'` (`Headers({'content-length': '68', 'content-type': 'application/json'})`).
Correção sugerida: tratar exceções não tratadas com o envelope 500 dentro do `CORSMiddleware` (middleware interno ou `CORSMiddleware` por fora do `ServerErrorMiddleware`), mantendo o log da exceção e o `trace_id` do span.
Reverificado: Revisor, 2026-12-09, R1-A-POL2-REVERIF. Remover `app.add_middleware(_ErroInternoPorDentro)` faz `test_front_consegue_ler_o_500` falhar pelo cabeçalho CORS ausente (1 falhou, 25 passaram). O mesmo teste passou em `c6beef1`; correção `9c54fbb`.

## [REV-R1-A23-3] `organizacao_id` com espaços nas pontas no atributo do Keycloak vira `null` silenciosamente — 🔵 — lente: semântica do usuário — etapa: R1-A2+A3 — 2026-12-08
Arquivo: `backend/app/identidade/principal.py:27-33`
Cenário: admin cola um UUID com espaço à esquerda/direita (ex.: `" 00000000-0000-4000-8000-000000000001 "`) no atributo `organizacao_id` de um usuário no console do Keycloak (o UserProfile não valida formato de UUID).
Esperado: UUID válido após `.strip()` (ou registro de aviso no log ao descartar), evitando que o operador entre no app e veja zero linhas em todas as consultas RLS sem indicação de erro.
Obtido: `UUID(valor)` lança `ValueError` e `_uuid` devolve `None` silenciosamente (`organizacao_id: null` em `/api/me`).
Prova: `principal_das_claims` com `organizacao_id=" 00000000-0000-4000-8000-000000000001 "` retornou `Principal(..., organizacao_id=None)`.
Correção sugerida: usar `UUID(valor.strip())` em `backend/app/identidade/principal.py:31` (e, se descartar valor não vazio, logar aviso sem PII).
Reverificado: não aplicável (sugestão 🔵)

## [REV-R1-C-3] Conta travada pela força bruta: a senha CERTA mostra "Nome de usuário ou senha inválida." sem aviso de bloqueio — 🟡 — lente: semântica do usuário — etapa: R1-C (C-POL, edc1211) — 2026-12-08
Arquivo: `infra/keycloak/themes/pampasentinel/login/messages/messages_pt_BR.properties` (sem `invalidUserMessage`); realm `failureFactor 5`, `waitIncrementSeconds 60`, `maxFailureWaitSeconds 900`.
Cenário: operador erra a senha 5 vezes (2 s entre elas) e na 6ª digita a senha certa.
Esperado: o operador entende que precisa esperar (ou que existe bloqueio após N erros).
Obtido: a senha certa devolve a mesma tela de erro, "Nome de usuário ou senha inválida.", por 60 s (até 15 min nas reincidências); nada na tela fala de bloqueio. O operador tende a redigitar, desconfiar da senha certa ou pedir reset. Em 2 erros com menos de 1 s entre eles (quickLoginCheck padrão) a trava vem antes do 5º erro (já anotado pela Segurança no SEG-R1-C2-1).
Contrato: o Keycloak mostra de propósito a mensagem genérica a usuário travado, para não revelar a trava ("When a user is locked and attempts to log in, Keycloak displays the default `Invalid username or password` error message…", https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/threat/brute-force.adoc, lido em 2026-12-08). A correção NÃO deve diferenciar a mensagem (anti-enumeração).
Prova (Keycloak 26.8.2 próprio, projeto `revl3`, porta 18190, cópia `git worktree` de 5f6e399, removidos): fluxo code + PKCE pelo formulário (`scratchpad/kc/login.py`), contador zerado pela API de admin; erros 1–5 às 06:10:20–06:10:29 → "Nome de usuário ou senha inválida."; senha certa às 06:10:31 → 200 com "Nome de usuário ou senha inválida." (`attack-detection` → `numFailures 5, numTemporaryLockouts 1, disabled true`); senha certa às 06:10:43 (dentro da trava) → mesma mensagem; senha certa às 06:11:33 → 302 para `/callback` (a tentativa dentro da trava não a estendeu).
Correção sugerida (PRECISA DE DECISÃO de produto, texto que o operador lê): A) recomendada: sobrescrever `invalidUserMessage` no tema com a mesma mensagem para todos, mais o aviso, ex.: "Nome de usuário ou senha inválida. Depois de 5 tentativas erradas, o acesso fica bloqueado por alguns minutos." (continua sem revelar se a conta está travada); B) manter a mensagem padrão.
Teste que falha (entra em `frontend/src/styles/mensagemBloqueio.test.ts`; vale se a decisão for A):
```ts
import { describe, expect, test } from 'vitest'

import mensagens from '../../../infra/keycloak/themes/pampasentinel/login/messages/messages_pt_BR.properties?raw'
import realm from '../../../infra/keycloak/pampasentinel-realm.json?raw'

/** Valor de uma chave do .properties, com os escapes \uXXXX resolvidos. */
const valor = (chave: string) =>
  new RegExp(`^${chave}=(.*)$`, 'm')
    .exec(mensagens)?.[1]
    ?.replace(/\u([0-9a-f]{4})/gi, (_, h: string) => String.fromCharCode(parseInt(h, 16)))

describe('mensagem de login recusado (REV-R1-C-3)', () => {
  test('avisa do bloqueio temporário com o limite do realm, sem dizer se a conta está bloqueada', () => {
    const { failureFactor } = JSON.parse(realm) as { failureFactor: number }
    const mensagem = valor('invalidUserMessage')

    expect(mensagem, 'o tema não sobrescreve invalidUserMessage').toBeDefined()
    expect(mensagem).toMatch(/bloquead/i)
    expect(mensagem).toContain(String(failureFactor))
  })
})
```
Saída vermelha (cópia, `pnpm exec vitest run src/styles/mensagemBloqueio.test.ts`): `AssertionError: o tema não sobrescreve invalidUserMessage: expected undefined to be defined` · `Tests 1 failed (1)`. Com a linha da opção A no `.properties` da cópia → `Tests 1 passed (1)`.
Reverificado: Revisor, 2026-12-08, commit 0d21d5e. FECHADO. Prova repetida no Keycloak de dev (8190) com usuário temporário `revisor-lente3-tmp` (criado e apagado pela API de admin; o usuário de dev não foi tocado): 5 senhas erradas, 1,2 s entre elas → as 5 mostram "Nome de usuário ou senha inválidos. Depois de 5 tentativas erradas, o acesso fica bloqueado por alguns minutos."; `attack-detection` → `numFailures 5, numTemporaryLockouts 1, disabled true`; senha CERTA com a conta travada → mesma mensagem, sem entrar (0 abas); errada com a conta travada → mesma mensagem. Usuário inexistente → mesma mensagem (sem enumeração). O teste do achado está em `frontend/src/styles/mensagemBloqueio.test.ts` como entregue, mais um `test.each` que exige `accountTemporarilyDisabledMessage` e `accountPermanentlyDisabledMessage` iguais: `vitest run src/styles/mensagemBloqueio.test.ts` → `Tests 3 passed (3)`. Consumidor do texto: `frontend/e2e/login.e2e.ts:115` atualizado no mesmo commit (fecha também o REV-R1-B-2).

## [REV-R1-C-4] `make gates` com gate falho termina em `make: *** [Makefile:16: gates] Error 2`, sem dizer qual gate falhou — 🔵 — lente: semântica do usuário — etapa: R1-C (C4) — 2026-12-08
Arquivo: `Makefile:15-16`
Cenário: cópia, `DOCKER_HOST=unix:///nonexistent make gates GATES="semgrep format import-linter"` → exit 2, 35 linhas; `[gate] semgrep: FALHOU` está na linha 3 e as últimas são `[gate] import-linter: OK` e `make: *** [Makefile:16: gates] Error 2`. No `make gates` completo (pytest, trivy, build) a linha do gate falho fica centenas de linhas acima. O CA-8 ("a saída diz qual gate falhou") é cumprido; o custo é rolar a saída.
Correção sugerida: resumo no fim do alvo `gates` (ex.: cada `gate.sh` grava o veredito num arquivo temporário e o alvo imprime `[gates] falharam: semgrep` antes de sair ≠ 0).
Reverificado: não aplicável (sugestão)

## [REV-R1-C-5] Atualizar as regras do semgrep só está escrito no cabeçalho do YAML e no uso do `scanner.sh` — 🔵 — lente: semântica do usuário — etapa: R1-C (C-POL, 6bbbd5e) — 2026-12-08
Arquivos: `Makefile` (sem alvo), `AGENTS.md` §Comandos (sem linha).
Cenário: dev quer regras novas → não há `make semgrep-atualizar` nem linha no AGENTS.md; o comando (`bash scripts/scanner.sh semgrep-atualizar`) só aparece na linha 2 de `semgrep-regras.yml` (32 mil linhas) e no `scanner.sh`. O comando funciona: na cópia, exit 0 em 9 s, 570 regras, sem diff no mesmo dia.
Correção sugerida: alvo `semgrep-atualizar` no Makefile e uma linha em Comandos do AGENTS.md no fechamento.
Reverificado: não aplicável (sugestão)
## [REV-R1-B-2] E2E do CA-6 fixa o texto antigo da senha errada, que a P-8 (decidida) troca — 🔵 — lente: corretude e consumidores — etapa: R1-B4 (5f6e399) — 2026-12-08
Arquivo: frontend/e2e/login.e2e.ts:114 — `getByText('Nome de usuário ou senha inválida.')`.
Cenário: a P-8 (RESPONDIDA, A) manda trocar a mensagem de toda falha de login por "Nome de usuário ou senha inválidos. Depois de 5 tentativas erradas, o acesso fica bloqueado por alguns minutos." O `getByText` com string casa por substring e "inválida." não está no texto novo.
Esperado × obtido: hoje verde (o tema ainda não sobrescreve `invalidUserMessage`; `messages_pt_BR.properties` só tem `backToApplication` e `cookieNotFoundMessage`); quando a P-8 entrar, o E2E fica vermelho.
Prova: E2E do repo verde em cópia de 5f6e399 (17 passed com os cenários do Revisor); `grep invalidUserMessage infra/keycloak/themes` → nada.
Correção sugerida: o cartão da P-8 troca a asserção de login.e2e.ts:114 no mesmo commit (consumidor do texto).
Reverificado: não aplicável (sugestão)

## [REV-R1-B-3] redirect_uri vem de window.location.origin, não do valor fixo da D21 — 🔵 — lente: corretude e consumidores — etapa: R1-B3 (889a1be) — 2026-12-08
Arquivo: frontend/src/auth/oidc.ts:12-13. A D21 fixa `redirect_uri` `http://localhost:5173/callback` e `post_logout_redirect_uri` `http://localhost:5173/`; o código monta os dois pela origem da página.
Cenário: abrir o app em http://127.0.0.1:5173/ (o Vite escuta em 127.0.0.1:5173) → o app manda `redirect_uri=http://127.0.0.1:5173/callback` → Keycloak "Sentimos muito... Parâmetro inválido: redirect_uri" (o realm só aceita o exato, D18). Mesmo efeito num floor (front em 5273).
Prova: Playwright em cópia (`page.goto('http://127.0.0.1:5173/')`) → URL final `…/auth?…redirect_uri=http%3A%2F%2F127.0.0.1%3A5173%2Fcallback…`, título "Sentimos muito...", corpo "Parâmetro inválido: redirect_uri". O usuário sai pelo link "Voltar ao PampaSentinel" (baseUrl, localhost).
Correção sugerida: registrar na D21 que os dois URIs seguem a origem da página (e que floor pede o redirect do floor no realm), ou fixar os valores; sem mudança de comportamento em localhost.
Reverificado: não aplicável (sugestão)
### R1-B5-QA — QA — CA-10 no produto rodando (2026-12-08)
Veredito: APROVADO COM RESSALVAS (só 🔵). Chromium, 1440 e 360 px: 86 verificações, 0 falhas; paridade de tokens vermelha em 4 mutantes numa cópia. Evidência em `.maestri/capturas/R1-B5/retomada/` (`ca10.log`).
- **QA-R1-B5-1 🔵 — saída sem client_id termina sem link de volta.** Passos: logado, abrir `/realms/pampasentinel/protocol/openid-connect/logout` sem parâmetros e confirmar. Esperado (P-7): "Voltar ao PampaSentinel". Obtido: só "Você saiu da sessão", com `#kc-info-message` vazio (`ca10-run1.log`). O Sair do app não passa por essa tela; com `client_id=pampasentinel-web` o link aparece.
- **QA-R1-B5-2 🔵 — título da aba nas telas de saída é o padrão do Keycloak.** Confirmação: "Saindo", sem o nome do produto. Tela final "Você saiu da sessão": a aba diz "Entrar em PampaSentinel" (`ca10.log`, linhas `logout-* nome`).

### R1-C-QA — QA (2026-12-08, 06:45) — CA-1 APROVADO · CA-8 REPROVADO (2 gates da faixa A)
- QA-R1-C-1 🔵 (CA-1, comportamento do Compose 5.7.1 / Engine 29.9.3): depois de um up que falhou por porta ocupada, o 1º 'up -d --wait' com a porta já livre sai 0 e 'healthy', mas o container fica sem rede e sem publicar a porta. Passos: stop postgres; ocupar a porta; up (sai 1); liberar; up --wait. Esperado: porta publicada. Obtido: 'compose port' vazio, 0 listeners. O 2º up recria e conserta; 'up --force-recreate postgres' também. Reproduzido em projeto e porta isolados. Sugestão: uma linha no compose.yml ou README.
- QA-R1-C-2 🔴 (CA-8, pendência conhecida, faixa A): em 0d21d5e, '[gate] semgrep: FALHOU', uv-missing-dependency-cooldown em backend/pyproject.toml ([tool.uv]). make gates sai 2.
- QA-R1-C-3 🔴 (CA-8, pendência conhecida, faixa A): em 0d21d5e, '[gate] gitleaks: FALHOU', generic-api-key em backend/tests/plataforma/test_log.py:75.
Os outros 13 gates OK; 3 mordidas, sem fail-fast e ferramenta ausente: OK. Detalhe: .maestri/entregas/R1-C-qa-QA.md
## [REV-R1-B-4] Keycloak lento ao abrir o app: 10 s de página em branco antes da tela da P-5 — 🟡 — lente: semântica do usuário — etapa: R1-B6/B8 (772540a, 333d156) — 2026-12-08
Arquivo: `frontend/src/auth/Sessao.tsx:67` (`if (!isAuthenticated || …) return null`) com `requestTimeoutInSeconds: 10` em `frontend/src/auth/oidc.ts:17` (D27).
Cenário: Keycloak aceita a conexão e não responde (no navegador: `context.route('http://localhost:8190/**', () => new Promise(() => {}))`), operador abre `http://localhost:5173/` (ou aperta F5 com a sessão aberta).
Esperado: o operador vê o app (faixa, nome PampaSentinel) e um sinal de espera; nunca página em branco (P-5 trocou justamente a página em branco; CA-6 adversarial do F5: "nunca tela em branco").
Obtido: corpo vazio, fundo branco, em 1 s, 3 s, 6 s e 9 s; a tela "Não foi possível conectar ao serviço de login." só aparece em 10 305 ms (medido, Playwright contra o 5173 do Ground). Com o Keycloak fora (conexão recusada) a tela vem em 152 ms: o buraco é só o caso lento.
Correção sugerida (PRECISA DE DECISÃO de produto, texto que o operador lê): enquanto `isLoading` ou `activeNavigator` estiver ligado, mostrar o mesmo esqueleto do `ErroDeLogin` (faixa e cabeçalho) com "Conectando ao serviço de login…" em `role="status"`. Alternativa: só o esqueleto, sem texto.
Teste que falha (entra em `frontend/e2e/espera-do-login.e2e.ts`; o texto exato depende da decisão, o teste só exige que o app apareça):
```ts
import { expect, test } from '@playwright/test'

import { KEYCLOAK } from './apoio.ts'

// REV-R1-B-4: Keycloak que aceita a conexão e não responde. Até o tempo limite de 10 s (D27), o operador não pode
// ficar diante de uma página branca: precisa ver o app dizendo que está conectando ao serviço de login.
test('Keycloak lento ao abrir: a espera mostra o app, nunca página em branco', async ({ page, context }) => {
  await context.route(`${KEYCLOAK}/**`, () => new Promise(() => {}))

  await page.goto('/alertas')

  await expect(page.locator('body')).not.toHaveText(/^\s*$/, { timeout: 2000 })
  await expect(page.getByText('PampaSentinel')).toBeVisible({ timeout: 2000 })
})
```
Saída vermelha (cópia `git worktree` de 0d21d5e, removida; `playwright test e2e/espera-do-login.e2e.ts` contra o 5173): `expect(locator).not.toHaveText(expected) failed · Expected pattern: not /^\s*$/ · Received string: "
" · Timeout: 2000ms` · `1 failed`.
Reverificado: Revisor, 2026-12-08, commit 68c5a37 (cópia de 8f286fc). FECHADO. O teste do achado está em `frontend/e2e/espera-do-login.e2e.ts` idêntico ao entregue (comparação byte a byte) e verde: E2E da faixa B na cópia (front 5273, Keycloak próprio 8290) → `12 passed` (sem @api). Mutante que devolve `return null` no lugar de `<EsperaDoLogin />` (estado de 0d21d5e) → `expect(locator).not.toHaveText(expected) failed`, `1 failed`. Diff lido: `ErroDeLogin` foi para `TelaDeLogin.tsx` com `EsperaDoLogin`; único consumidor, `Sessao.tsx:9`, atualizado; `erroDeLogin.css` renomeado sem resto (`git grep` = 0). Texto e papel conferem com a P-9 ("Conectando ao serviço de login…", `role="status"`), cobertos também no Vitest (`Sessao.test.tsx:162-180`).

## [REV-R1-B-5] Sair com o Keycloak fora leva à página de erro do navegador — 🔵 — lente: semântica do usuário — etapa: R1-B3 (889a1be) — 2026-12-08
Arquivo: `frontend/src/auth/Sessao.tsx:68` (`signoutRedirect()`).
Cenário: logado; Keycloak cai (no navegador, rota de 8190 abortada com connectionrefused); clicar em Sair.
Obtido: `chrome-error://chromewebdata/` (página "conexão recusada" do Chrome), corpo vazio pelo DOM; o token já saiu da memória, mas o operador não sabe se saiu. Voltar recarrega o app e cai na tela da P-5.
Esperado: o operador entende que a saída local aconteceu e que o serviço de login está fora (ex.: tela da P-5 com "Você saiu deste navegador; o serviço de login não respondeu").
Correção sugerida: decisão de produto antes (texto); sem teste por ser sugestão. Captura: `.maestri/capturas/R1-B-lente3/sair-keycloak-fora.png` (vazia, página do Chrome).
Reverificado: não aplicável (sugestão)

## [REV-R1-B-6] API fora: cabeçalho sem o nome do operador e sem aviso — 🔵 — lente: semântica do usuário — etapa: R1-B3 (889a1be) — 2026-12-08
Arquivo: `frontend/src/auth/Sessao.tsx:28-43` (`useNome`: falha só vai para o `console.error`).
Cenário: logado, rota de 8040 abortada, F5 → cabeçalho "PampaSentinel / Sair", 0 elementos `role=alert`; o console registra "Nome do usuário indisponível: TypeError: Failed to fetch".
Esperado: o operador percebe que a API está fora (nas próximas rodadas, as abas com dado vão depender dela).
Correção sugerida: decidir junto com a primeira tela com dado (rodada 2) um aviso único de "serviço de dados indisponível"; não vale cartão agora (o comentário do código explica que novo login aqui viraria laço, e isso está certo).
Reverificado: não aplicável (sugestão)
## R1-B-QA — QA (2026-12-08) · CA-6 até 68c5a37 · APROVADO COM RESSALVAS
- QA-R1-B-1 🟡 (corrigido, sem commit) · qa/ca-6.sh nunca passava: procurava e2e/*.spec.ts e os testes são *.e2e.ts. Obtido antes: '[FAIL] CA6-E2E: nenhum arquivo *.spec.ts encontrado', exit 1. Depois: exit 0 (13 + 29 passed). Falta commitar qa/ca-6.sh e qa/ca-6-extra.*.
- QA-R1-B-2 🔵 · Passos: abrir /alertas sem sessão, fazer login com o /token respondendo 500, liberar o /token, clicar 'Tentar de novo'. Esperado (a SPEC não diz; analogia com a P-2): volta a /alertas. Obtido: entra em /visao-geral (igual com 503 e conexão recusada). Evidência: qa/ca-6-extra.spec.cjs, testes 'D27: /token …'. Causa provável (inferida de frontend/src/auth/Sessao.tsx): o reload é no /callback e o login novo guarda voltarPara=/callback.
## [REV-R1-C-6] semgrep e trivy sem mordida: tirar `--error` ou `--exit-code 1` deixa o gate OK com achado — 🟡 — lente: testes que mentem — etapa: R1-C (b9a54da, 6bbbd5e) — 2026-12-08
Arquivos: scripts/scanner.sh:46 (`--error`), scripts/scanner.sh:57 (`--exit-code 1`); guardas: scripts/gates-mordem.sh (3 mordidas: import-linter, gitleaks, cobertura) e qa/ca-8.sh (EX1 só em árvore limpa).
Cenário: arquivo novo com `subprocess.call(cmd, shell=True)`; dependência `django==2.2.0` num requirements.txt.
Esperado × obtido: gate FALHOU × com o mutante, `[gate] semgrep: OK` com "2 findings" na saída e `[gate] trivy: OK` com "Total: 22 (HIGH: 16, CRITICAL: 6)". Nenhuma guarda fica vermelha.
Prova (cópia worktree de 4546651, `make gate-<x>` com a sonda): base → semgrep rc=2 FALHOU, trivy rc=2 FALHOU; mutante A8 (sem `--error`) → rc=0 OK; mutante A9 (sem `--exit-code 1`) → rc=0 OK. gates-mordem e ca-8 seguem verdes nos dois.
Teste (entra em scripts/gates-mordem.sh depois de `mordida_cobertura`, chamado na lista do fim; a limpeza do `morder` passa a `git -C "$copia" clean -qfd -- backend/app sonda_mordida.txt frontend/src sonda_trivy`):
```bash
mordida_semgrep() {
  printf '%s
' 'import subprocess' '' '' 'def roda(cmd: str) -> None:' '    subprocess.call(cmd, shell=True)' \
    >"$copia/backend/app/ingestao/infrastructure/sonda_mordida.py"
  morder semgrep 'subprocess-shell-true'
}

mordida_trivy() {
  # Dependência com CVE HIGH/CRITICAL corrigida (passa pelo --ignore-unfixed).
  mkdir -p "$copia/sonda_trivy"
  printf 'django==2.2.0
' >"$copia/sonda_trivy/requirements.txt"
  morder trivy 'sonda_trivy/requirements\.txt'
}
```
Saída na cópia: base → `[mordida] semgrep: OK (saída 2)` e `[mordida] trivy: OK (saída 2)`; A8 → `[mordida] semgrep: NÃO MORDEU (saída 0, esperava /subprocess-shell-true/)`; A9 → `[mordida] trivy: NÃO MORDEU (saída 0, esperava /sonda_trivy/requirements\.txt/)`.
Correção sugerida: as duas mordidas acima no gates-mordem.sh (≈40 s cada) e a mensagem final passa a contar as mordidas.
Reverificado: Revisor, 2026-12-08, clone isolado (git clone --no-hardlinks) em 8f286fc — scripts/gates-mordem.sh (cc2160b): base → 6 de 6 mordidas, rc 0 (80 s); A8 (sem --error) → `[mordida] semgrep: NÃO MORDEU (saída 0…)` rc 1; A9 (sem --exit-code 1) → `[mordida] trivy: NÃO MORDEU (saída 0…)` rc 1. FECHADO.

## [REV-R1-C-7] gate.sh: falha só no comando do front não tem guarda; rodar só o primeiro comando passa em tudo — 🟡 — lente: testes que mentem — etapa: R1-C (b9a54da) — 2026-12-08
Arquivo: scripts/gate.sh:11 (`for comando in "$@"`). Gates com dois comandos: lint, typecheck, testes, cobertura (back e front).
Cenário: erro de ESLint só em `frontend/src/` → `make gate-lint`.
Esperado × obtido: FALHOU × com o mutante `for comando in "$1"`, `[gate] lint: OK` (o `pnpm lint` nem roda). As mordidas do gates-mordem.sh e do ca-8.sh só põem defeito em `backend/` e na raiz; o EX1 do ca-8 só lê as linhas `OK`.
Prova (cópia): base → rc=2, `✖ 4 problems`, `[gate] lint: FALHOU`; mutante A2 → `[gate] lint: OK`; gates-mordem com A2 → "3 de 3 gates morderam".
Teste (scripts/gates-mordem.sh, mesma lista e mesma limpeza do REV-R1-C-6):
```bash
mordida_front() {
  # Defeito só no front: prova que o gate roda o segundo comando e não engole a falha dele.
  printf 'export const sondaMordida = (x: any) => x
' >"$copia/frontend/src/sondaMordida.ts"
  morder lint 'sondaMordida\.ts'
}
```
Saída: base → `[mordida] lint: OK (saída 2)`; A2 → `[mordida] lint: NÃO MORDEU (saída 0, esperava /sondaMordida\.ts/)`.
Correção sugerida: a mordida acima.
Reverificado: Revisor, 2026-12-08, clone isolado (git clone --no-hardlinks) em 8f286fc — scripts/gates-mordem.sh (928ff26): base → `[mordida] lint: OK (saída 2)`; A2 (`for comando in "$1"`) → `[mordida] lint: NÃO MORDEU (saída 0, esperava /sondaMordida\.ts/)` rc 1, as outras 5 OK. FECHADO.

## [REV-R1-C-8] env-dev.sh não tem nenhuma guarda: chmod, preenchimento de senha vazia e "não imprime valor" sobrevivem a mutante — 🟡 — lente: testes que mentem — etapa: R1-C (2c503b8, 3765385) — 2026-12-08
Arquivo: scripts/env-dev.sh:11, :21, :27. `git grep -F env-dev -- qa backend/tests frontend Makefile scripts/gates-mordem.sh` → nada.
Cenário: `.env` copiado com modo 664 e `DB_ADMIN_SENHA=` vazia → `bash scripts/env-dev.sh`.
Esperado × obtido (base × mutante): modo 600 × 664 (D1, sem `chmod 600`); senha de 48 caracteres × vazia (D2, `[[ -z "$atual" ]]`); saída sem valor × 7 linhas com `NOME=<valor>` (D3, `echo "acrescentada: $nome=$valor"`). Os três passam em todas as guardas, porque não há guarda.
Teste (backend/tests/test_env_dev.py):
```python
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
    saida, env = _rodar(tmp_path, "DB_ADMIN_SENHA=
REDIS_SENHA=minha-senha-de-dev
DB_NOME=outro
")

    senha = _ultimo(env, "DB_ADMIN_SENHA")
    assert len(senha) == 48
    assert senha not in saida
    assert "acrescentada: DB_ADMIN_SENHA" in saida
    assert _ultimo(env, "REDIS_SENHA") == "minha-senha-de-dev"
    assert _ultimo(env, "DB_NOME") == "outro"


def test_env_fica_so_para_o_dono(tmp_path: Path) -> None:
    _rodar(tmp_path, "")

    assert stat.S_IMODE((tmp_path / ".env").stat().st_mode) == 0o600
```
Comando: `cd backend && uv run pytest tests/test_env_dev.py`. Base → `2 passed`; D1 → `assert 436 == 384` (1 failed); D2 → `assert 0 == 48` (1 failed); D3 → `assert '<senha>' not in 'acrescentad…'` (1 failed). ruff, format e mypy limpos no arquivo.
Correção sugerida: o teste acima.
Reverificado: Revisor, 2026-12-08, clone isolado (git clone --no-hardlinks) em 8f286fc — backend/tests/test_env_dev.py (e6ad77e, igual ao proposto): base → 2 passed; D1 → `assert 436 == 384`; D2 → `assert 0 == 48`; D3 → `assert '<senha>' not in 'acrescentad…'` (1 failed cada). FECHADO.

## [REV-R1-C-9] Realm: PKCE obrigatório, grant de senha desligado e redirect exato sem guarda; o token-dev e o E2E passam com eles desligados — 🟡 — lente: testes que mentem — etapa: R1-C (6f27d43) — 2026-12-08
Arquivo: infra/keycloak/pampasentinel-realm.json:29 (`directAccessGrantsEnabled`), :31 (`redirectUris`), :38 (`pkce.code.challenge.method`). As guardas de PKCE (oidc.test.ts:39, login.e2e.ts:22, ca-6.sh:40) só olham o pedido que o front manda; nenhuma olha o que o Keycloak recusa.
Cenário: realm mutante C3 (sem o atributo de PKCE e `directAccessGrantsEnabled: true`) e C4 (`redirectUris: ["*"]`), num Keycloak próprio (projeto `revmut`, porta 28190).
Esperado × obtido (base × mutante): `/auth` sem `code_challenge` → 302 `error=invalid_request` × 200 (formulário); password grant com a senha de dev → 400 × 200 com token; token-dev com `--redirect-uri http://evil.example/cb` → rc 1 "sem formulário (HTTP 400)" × rc 0 com token. Em C3 e C4 o `token-dev.py` sai 0 (o caminho feliz não muda).
Teste (backend/tests/identidade/test_realm.py; pede o Keycloak do compose, como os outros de integração):
```python
"""O realm do compose recusa o que o client pampasentinel-web não pode fazer (D18): sem PKCE, grant de senha e
redirect fora da lista. Pede o Keycloak do compose no ar."""

from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from app.plataforma.config import Config

CLIENT = "pampasentinel-web"
CALLBACK = "http://localhost:5173/callback"


@pytest.fixture(scope="module")
def oidc() -> str:
    return f"{Config().oidc_issuer}/protocol/openid-connect"


def _auth(oidc: str, **extra: str) -> httpx.Response:
    pedido = {"response_type": "code", "client_id": CLIENT, "redirect_uri": CALLBACK, "scope": "openid"}
    return httpx.get(f"{oidc}/auth", params=pedido | extra, timeout=10)


def test_auth_sem_code_challenge_e_recusado(oidc: str) -> None:
    resposta = _auth(oidc, state="x")

    assert resposta.status_code == 302
    erro = parse_qs(urlsplit(resposta.headers["location"]).query)
    assert erro["error"] == ["invalid_request"]


def test_grant_de_senha_e_recusado(oidc: str) -> None:
    dados = {"grant_type": "password", "client_id": CLIENT, "username": "x", "password": "x"}
    resposta = httpx.post(f"{oidc}/token", data=dados, timeout=10)

    assert resposta.status_code == 400
    assert resposta.json()["error"] == "unauthorized_client"


def test_redirect_fora_da_lista_e_recusado(oidc: str) -> None:
    desafio = {"code_challenge": "a" * 43, "code_challenge_method": "S256"}
    resposta = _auth(oidc, redirect_uri="http://evil.example/cb", **desafio)

    assert resposta.status_code == 400
```
Comando: `cd backend && uv run pytest tests/identidade/test_realm.py` (no Keycloak mutante, com `OIDC_ISSUER=http://localhost:28190/realms/pampasentinel`). Base (compartilhado e revmut) → `3 passed`; C3 → `FAILED test_auth_sem_code_challenge_e_recusado`, `FAILED test_grant_de_senha_e_recusado` (2 failed); C4 → `FAILED test_redirect_fora_da_lista_e_recusado` (1 failed). ruff, format e mypy limpos.
Correção sugerida: o teste acima. Usuário "x" inexistente: não conta na força bruta do usuário de dev.
Reverificado: Revisor, 2026-12-08, clone isolado (git clone --no-hardlinks) em 8f286fc — backend/tests/identidade/test_realm.py (7814f92, igual ao proposto): base no Keycloak compartilhado → 3 passed; C3 (sem PKCE, password grant ligado; Keycloak revmut-kc em 28190) → FAILED test_auth_sem_code_challenge_e_recusado e test_grant_de_senha_e_recusado; C4 (redirectUris ["*"]) → FAILED test_redirect_fora_da_lista_e_recusado. FECHADO.

## [REV-R1-C-10] `${VAR:?}` só tem guarda na senha de admin do Keycloak; trocar a do Redis ou do RabbitMQ por padrão passa no CA-1 — 🟡 — lente: testes que mentem — etapa: R1-C (2c503b8) — 2026-12-08
Arquivo: infra/compose.servicos.yml:8, :28, :45, :66 (DB_ADMIN, RABBITMQ, REDIS, KEYCLOAK_DEV); guarda: qa/ca-1.sh:79 (ADV1, só `KEYCLOAK_ADMIN_SENHA`). A D19 promete a regra para todo segredo.
Cenário: mutante B3 `${REDIS_SENHA:-}` (o `config` resolve `REDIS_SENHA: ""` e o Redis sobe com `--requirepass ""`) e B3b `${RABBITMQ_SENHA:-guest}`.
Esperado × obtido: o compose recusa nomeando a variável × `up -d` sai 0 e cria containers; o ADV1 do ca-1 segue PASSA nos dois casos.
Prova (cópia de infra/ em projeto `revmut_adv1_*`, portas deslocadas, `down -v` no fim): base → ADV1 generalizado PASSA para KEYCLOAK_ADMIN, KEYCLOAK_DEV, DB_ADMIN, RABBITMQ e REDIS (vazia e ausente); B3 → `ADV1 REDIS_SENHA vazia REPROVA: up saiu 0` e `ausente REPROVA`; B3b → idem com RABBITMQ_SENHA. (GRAFANA_ADMIN_SENHA só é exigida com `--profile obs`, fica fora.)
Teste (qa/ca-1.sh:77-100: o laço do ADV1 ganha a variável por fora; o corpo é o atual com `$var` no lugar do nome fixo):
```bash
for var in KEYCLOAK_ADMIN_SENHA KEYCLOAK_DEV_SENHA DB_ADMIN_SENHA RABBITMQ_SENHA REDIS_SENHA; do
  for caso in vazia ausente; do
    TMP_ADV1="$(mktemp -d)"
    TMP_DIRS+=("$TMP_ADV1")
    cp -a "$ROOT_DIR/infra" "$TMP_ADV1/infra"
    grep -v "^$var=" "$ENV_FILE" > "$TMP_ADV1/.env"
    [[ "$caso" == vazia ]] && printf '%s=
' "$var" >> "$TMP_ADV1/.env"
    projeto="pampasentinel_ca1_adv1_${caso}_${var,,}"
    ADV1_RC=0
    ADV1_OUT="$(env -u "$var" docker compose -p "$projeto" --env-file "$TMP_ADV1/.env" \
      -f "$TMP_ADV1/infra/compose.yml" up -d 2>&1)" || ADV1_RC=$?
    criados="$(docker ps -aq --filter "label=com.docker.compose.project=$projeto")"
    docker compose -p "$projeto" -f "$TMP_ADV1/infra/compose.yml" down -v >/dev/null 2>&1 || true
    (( ADV1_RC != 0 )) || fail CA1-ADV1 "compose up com $var $caso saiu com 0"
    [[ -z "$criados" ]] || fail CA1-ADV1 "$var $caso: container criado antes da recusa"
    grep -q "$var" <<<"$ADV1_OUT" || fail CA1-ADV1 "$var $caso: erro não nomeou a variável: $ADV1_OUT"
    pass CA1-ADV1 "$var $caso recusada nomeando a variável, 0 containers"
  done
done
```
Saída: o bloco como está escrito não foi rodado; rodou a mesma lógica num harness (função `adv1 <var>`, mesmas checagens) → base: 10 de 10 PASSA; B3 → `ADV1 REDIS_SENHA vazia REPROVA: up saiu 0` e `ausente REPROVA: up saiu 0`; B3b → idem com RABBITMQ_SENHA.
Correção sugerida: o laço acima.
Reverificado: Revisor, 2026-12-08, clone isolado (git clone --no-hardlinks) em 8f286fc — bloco CA1-ADV1 extraído do qa/ca-1.sh do HEAD (8f286fc; sem EX1/ADV2, que mexem na infra compartilhada): base → 10 de 10 PASSA, rc 0; B3 (`${REDIS_SENHA:-}`) → `[FAIL] CA1-ADV1: compose up com REDIS_SENHA vazia saiu com 0` rc 1; B3b (`${RABBITMQ_SENHA:-guest}`) → idem com RABBITMQ_SENHA. O sed de porta efêmera funciona: com o mutante o up sobe sem disputar porta com a infra de dev; 0 projetos ca1_adv1 restantes. FECHADO.

## [REV-R1-C-11] "não escreve cor à mão" deixa passar cor nomeada e função de cor moderna — 🟡 — lente: testes que mentem — etapa: R1-C/CA-10 (tema) — 2026-12-08
Arquivo: frontend/src/styles/temaKeycloak.test.ts:29-32 (regex só pega hex, rgb/hsl e white/black).
Cenário: em `infra/keycloak/themes/pampasentinel/login/resources/css/pampasentinel.css`, `color: var(--color-ink)` vira `color: green` (E3) ou `color: oklch(0.5 0.1 150)` (E3b).
Esperado × obtido: teste vermelho × `Tests 4 passed (4)` nos dois. (O hex `#fff` e o token trocado, E1/E1b/E2, ficam vermelhos: a paridade discrimina.)
Teste (mesmo arquivo, antes de 'só usa variáveis de token…'):
```ts
  test('propriedade de cor só recebe token (sem cor nomeada nem função de cor)', () => {
    const permitidas = new Set(['linear-gradient', 'calc', 'to', 'right', 'left', 'top', 'bottom', 'transparent',
      'inherit', 'currentcolor', 'none', 'important', 'px', 'rem', 'em', 'deg'])
    const propriedadeDeCor = /^\s*([\w-]*(?:color|background|fill|stroke)[\w-]*)\s*:\s*([^;]+)/gim
    const intrusas = [...declaracoes.matchAll(propriedadeDeCor)].flatMap(([, propriedade = '', valor = '']) =>
      (valor.replace(/var\(--[\w-]+\)/g, '').match(/[a-z][\w-]*/gi) ?? [])
        .filter((palavra) => !permitidas.has(palavra.toLowerCase()))
        .map((palavra) => `${propriedade}: ${palavra}`),
    )

    expect(intrusas).toStrictEqual([])
  })
```
Comando: `cd frontend && pnpm test src/styles/temaKeycloak.test.ts`. Base → `5 passed (5)`; E3 e E3b → `× propriedade de cor só recebe token…`, `1 failed | 4 passed (5)`. eslint `--max-warnings 0` e `tsc --noEmit` limpos.
Correção sugerida: o teste acima.
Reverificado: Revisor, 2026-12-08, commit edb32f5 (cópia de 8f286fc). FECHADO. O teste está em `frontend/src/styles/temaKeycloak.test.ts:34-45` como entregue (o bloco do achado está contido no arquivo, 12 linhas) e verde (`5 passed (5)`). E3 (`color: green`, linha 35) e E3b (`color: oklch(0.5 0.1 150)`) → `× propriedade de cor só recebe token…`, `1 failed | 4 passed (5)`. Também mata `crimson`, `color-mix(…, red)` e `var(--x, tomato)`. Lacuna nova fora do escopo do achado (borda, contorno e sombra): REV-R1-B-7.

## [REV-R1-C-12] Mutantes sobreviventes sem teste proposto: varredura do histórico do gitleaks e healthchecks de Redis, RabbitMQ e Postgres — 🔵 — lente: testes que mentem — etapa: R1-C (b9a54da, 2c503b8) — 2026-12-08
- A7, scripts/scanner.sh:39: trocar a varredura `git /historico.git` por `:` → EX2b do ca-8 PASSA e a mordida do gitleaks segue OK (as duas sondas ficam na árvore, nunca num commit). Provar exige um commit com a chave falsa; num worktree ele cai no `.git` compartilhado. Caminho: a mordida usar um `git clone --no-hardlinks` temporário e commitar lá.
- B6, infra/compose.servicos.yml:51: healthcheck do Redis trocado por `true` → `up --wait` 0 em 16 s, 4/4 healthy, EX2 200: o CA-1 lê só a palavra `healthy`. Vale igual para :16 e :36. O do Keycloak discrimina (B5: `true` → EX2 dá 000).
Reverificado: não aplicável (sugestão)
## [REV-R1-A45-1] Log do aio-pika no retry inicial do worker diz "Reconnecting after 5 seconds" e traz a mensagem da exceção no event — 🔵 — lente: semântica do usuário — etapa: R1-A4+A5 (da131f5) — 2026-12-08
- backend/app/plataforma/processo.py:39-47: cada tentativa cria um `RobustConnection`; quando ela falha, o próprio aio-pika loga (logger `aio_pika.robust_connection`) `Connection to amqp://pampa:******@<host>:<porta>//a45 closed. Reconnecting after 5 seconds.`, logo antes do nosso `rabbitmq_indisponivel` com `nova_tentativa_em_s` 1, 2, 4. Quem lê o log vê dois intervalos que se contradizem (5 s × 1/2/4 s). Na queda depois de conectado, o event também leva o texto da exceção (`... failed: Server connection unexpectedly closed. Read 0 bytes but 1 bytes expected. ...`), por fora da regra do log.py (só tipo e pilha).
- Cenário: worker com RabbitMQ recusando (Passagem em modo parada) por 6 s e depois no ar. Obtido: 3× "closed. Reconnecting after 5 seconds" + 3× rabbitmq_indisponivel (1, 2, 4 s); senha mascarada (`******`, grep da senha = 0), todas as linhas JSON, 1 conexão só depois da volta. Esperado: um intervalo só no log.
- Prova: scratchpad do Revisor, `volta.py` e `queda.py` contra o RabbitMQ do compose, vhost /a45.
- Correção sugerida: subir `aio_pika.robust_connection` para ERROR durante o laço de `_conectar` (ou no configurar_log dos processos), ou registrar no contrato que essa linha é do aio-pika. Sem risco de segredo hoje: o aio-pika mascara a senha.
Reverificado: não aplicável (sugestão)
## [MAE-R1-A-1] Suíte do backend falha com proxy herdado: 30 de 96 testes com HTTP_PROXY morto e sem NO_PROXY — 🟡 — origem: ENTREGA R1-A-POL2 (Backend) — 2026-12-08
Arquivos: identidade/test_token, test_api_me, test_realm, plataforma/test_telemetria. Correção: R1-A-PROXY (NO_PROXY no tests/conftest.py).
Reverificado: Revisor, 2026-12-09, R1-A-POL2-REVERIF. Com proxy em `127.0.0.1:1`, sem a linha `NO_PROXY/no_proxy` da correção `9e053f5`: 31 falharam e 105 passaram. Com a correção: 136 passaram em `a35cda6`; 44 testes afetados passaram em `c6beef1` com o mesmo cenário. Após a integração em `6877173`, 84 testes afetados passaram com proxy morto, incluindo os testes contra o Keycloak local.

## [MAE-R1-A-2] gates-mordem.sh sem mordida do vulture; ignore_names do vulture vale para o repo todo (extract, inject, fields, carrier, getter, setter) — 🔵 — origem: R1-A6-FIX1 (Backend) — 2026-12-09

## [MAE-R1-B-1] Contraste de componente que não é texto (WCAG 1.4.11: borda de campo, anel de foco) e estados hover/pressionado sem medição — 🔵 — origem: R1-B-ROTEIRO (QA) — 2026-12-09
A SPEC (CA-6, CA-10) pede AA de texto, medido sem reprovação. Fica para o Gustavo decidir se entra numa rodada.

## [REV-R1-C-13] scripts/gates-mordem.sh não é chamado por nada versionado: as mordidas de semgrep, trivy e front só rodam se alguém lembrar do script — 🔵 — lente: reverificação (achado de desenho, fora do escopo) — etapa: R1-C-REVERIF (cc2160b, 928ff26) — 2026-12-08
- Prova: `git grep -lF gates-mordem` em 8f286fc → vazio (nem Makefile, nem qa/ca-8.sh, nem docs). O ca-8.sh tem mordidas próprias (import-linter, gitleaks, cobertura) e não chama o script.
- Correção sugerida: o ca-8.sh (ou um alvo `make gates-mordem`) chamar o script, ou registrar no contrato/doc dos gates que ele faz parte do CA-8.
Reverificado: não aplicável (sugestão)
## [REV-R1-B-7] Cor à mão em borda, contorno ou sombra do tema passa pelos dois testes de cor — 🟡 — lente: testes que mentem — etapa: R1-B5 e R1-B-TEMA-POL2 (9534c34, edb32f5) — 2026-12-08
Arquivo: `frontend/src/styles/temaKeycloak.test.ts:29-45`. "não escreve cor à mão" só pega hex, rgb/hsl e white/black; "propriedade de cor só recebe token" só lê propriedades com color/background/fill/stroke no nome.
Cenário (cópia `git worktree` de 8f286fc, removida): em `infra/keycloak/themes/pampasentinel/login/resources/css/pampasentinel.css`, TC1 `border: 1px solid var(--color-hairline)` → `border: 1px solid red` (:69); TC2 `outline: 2px solid var(--color-primary)` → `outline: 2px solid green` (:173); TC3 `box-shadow: none` → `box-shadow: 0 0 0 2px red` (:72).
Esperado × obtido: teste vermelho × `Tests 69 passed (69)` nos três.
Teste (mesmo arquivo, antes de 'só usa variáveis de token…'):
```ts
  test('borda, contorno e sombra também só recebem token', () => {
    const permitidas = new Set(['solid', 'dashed', 'dotted', 'double', 'inset', 'none', 'calc', 'important', 'px',
      'rem', 'em', 'auto', 'transparent', 'currentcolor', 'inherit'])
    const comCor = /^\s*([\w-]*(?:border|outline|shadow)[\w-]*)\s*:\s*([^;]+)/gim
    const intrusas = [...declaracoes.matchAll(comCor)].flatMap(([, propriedade = '', valor = '']) =>
      (valor.replace(/var\(--[\w-]+\)/g, '').match(/[a-z][\w-]*/gi) ?? [])
        .filter((palavra) => !permitidas.has(palavra.toLowerCase()))
        .map((palavra) => `${propriedade}: ${palavra}`),
    )

    expect(intrusas).toStrictEqual([])
  })
```
Comando: `cd frontend && pnpm exec vitest run src/styles/temaKeycloak.test.ts`. Base → `6 passed (6)`; TC1, TC2 e TC3 → `× borda, contorno e sombra também só recebem token`, `1 failed | 5 passed (6)`. eslint `--max-warnings 0` e `tsc --noEmit` limpos.
Correção sugerida: o teste acima.
Reverificado: Revisor, 2026-12-08, commit b3604f5 (cópia `git worktree` de 539b3aa, removida). FECHADO. Teste em `frontend/src/styles/temaKeycloak.test.ts` como entregue (bloco do achado contido no arquivo); diff só acrescenta o teste (13 linhas). HEAD: `vitest run` → `Tests 71 passed (71)`. TC1 (`border: 1px solid red`), TC2 (`outline: 2px solid green`) e TC3 (`box-shadow: 0 0 0 2px red`) → `× borda, contorno e sombra também só recebem token`, `1 failed | 5 passed (6)` cada. eslint `--max-warnings 0` e `tsc --noEmit` limpos.

## [REV-R1-B-8] Falha da renovação silenciosa com a sessão aberta: nenhum teste prende o app aberto — 🟡 — lente: testes que mentem — etapa: R1-B3/B8 (889a1be, 333d156) — 2026-12-08
Arquivo: `frontend/src/auth/Sessao.tsx:65` (`if (semSessao && falhou) return <ErroDeLogin />`).
Cenário: mutante S11 troca a condição por `if (falhou)`. Com a sessão aberta, o `automaticSilentRenew` falha (Keycloak fora por um instante): o react-oidc-context 3.3.1 despacha `ERROR` com `source: 'renewSilent'` e mantém `isAuthenticated` (reducer em `node_modules/react-oidc-context/dist/esm/react-oidc-context.js:47-54`, `addSilentRenewError` na :252).
Esperado × obtido: algum teste vermelho (o operador logado perderia o app para a tela "Não foi possível conectar…") × `Tests 69 passed (69)`.
Teste (`frontend/src/auth/Sessao.test.tsx`, no `describe('com sessão')`, antes de 'logout que falha…'):
```tsx
  test('renovação silenciosa que falha mantém o app aberto, sem tela de erro', async () => {
    const { gestor, entrar } = gestorFalso()
    await gestor.storeUser(usuario())
    apiResponde(200, { nome: 'Maria Souza' })
    abrir(gestor)
    await assentar()

    await act(() => gestor.events._raiseSilentRenewError(new Error('Keycloak fora do ar')))
    await assentar()

    expect(nome()).toBe('Maria Souza')
    expect(telaDeErro()).toBeUndefined()
    expect(entrar).not.toHaveBeenCalled()
  })
```
Comando: `pnpm exec vitest run src/auth/Sessao.test.tsx -t 'renovação silenciosa'`. Base → `1 passed`; S11 → `× renovação silenciosa que falha mantém o app aberto, sem tela de erro`, `1 failed`. eslint e tsc limpos.
Correção sugerida: o teste acima.
Reverificado: Revisor, 2026-12-08, commit 539b3aa (cópia `git worktree` de 539b3aa, removida). FECHADO. Teste em `frontend/src/auth/Sessao.test.tsx` como entregue (bloco contido no arquivo, no `describe(com sessão)`); diff só acrescenta o teste (15 linhas). HEAD: `Tests 71 passed (71)`. S11 (`if (falhou) return <ErroDeLogin />` em `Sessao.tsx:65`) → `× renovação silenciosa que falha mantém o app aberto, sem tela de erro`, `1 failed | 27 passed (28)`. eslint e tsc limpos.

## [REV-R1-B-9] Faixa tricolor do login do Keycloak (CA-10) sem teste — 🔵 — lente: testes que mentem — etapa: R1-B5 (9534c34) — 2026-12-08
Cenário: E10, `.login-pf body::before { content: '' }` (pampasentinel.css:42) → `content: none`: a faixa some do login. Vitest (69), E2E da faixa B (12, sem @api) passam; `qa/ca-6-extra.spec.cjs` só olha a `.flag-stripe` do app (:343, :369).
Teste sugerido (`frontend/e2e/faixa-do-tema.e2e.ts`; provado na cópia: base `1 passed`; `content: none`, `height: 0` e `background` sem gradiente → `1 failed` cada; eslint limpo):
```ts
import { expect, test } from '@playwright/test'

import { campoDeSenha } from './apoio.ts'

// CA-10: a tela de login do Keycloak tem a faixa tricolor no topo, como o app.
test('login do Keycloak com a faixa tricolor no topo (CA-10)', async ({ page }) => {
  await page.goto('/')
  await expect(campoDeSenha(page)).toBeVisible()

  const faixa = await page.evaluate(() => {
    const { content, backgroundImage, height } = getComputedStyle(document.body, '::before')
    return { content, backgroundImage, altura: parseFloat(height) }
  })

  expect(faixa.content).not.toBe('none')
  expect(faixa.backgroundImage).toContain('linear-gradient')
  expect(faixa.altura).toBeGreaterThan(0)
})
```
Reverificado: não aplicável (sugestão)

## [REV-R1-B-10] Mutantes sobreviventes de baixo impacto, sem teste proposto — 🔵 — lente: testes que mentem — etapa: R1-B2/B3 — 2026-12-08
- S16, `Sessao.tsx:81`: `{ replace: true }` → `false`. O Voltar do navegador depois do login cairia no `/callback?code=…` velho (novo login pelo SSO). Nenhum teste olha o histórico.
- T5, `TelaDeLogin.tsx:10`: tirar a `.flag-stripe` do esqueleto. A P-9 fala em "faixa e cabeçalho"; os testes só exigem o texto PampaSentinel.
- A8, `SideNav.tsx:35`: tirar o `preventDefault()`. Setas, Home e End também rolariam a página; o teste só cobre o atalho que não é nosso.
- A9, `SideNav.tsx:54`: tirar o `aria-controls`.
- S4, S5 e C3 (`Sessao.tsx:38`, `:35`; `cliente.ts:6`): cancelamento do `/api/me`. Hoje sem efeito visível (o nome é o mesmo e o React 19 ignora estado de componente desmontado).
Reverificado: não aplicável (sugestão)
### REV-R1-A6-1 🟡 — lente 1 corretude — backend/app/plataforma/log.py:104 (_LinhaPorOtlp.emit)
- Cenário: API com OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4348 e LOG_NIVEL=DEBUG, parada (nenhuma requisição) por 25 s.
- Esperado: com a API parada, nada novo vai ao Collector (o comentário do emit diz que a falha do OpenTelemetry não realimenta o envio).
- Obtido: cada envio gera a linha DEBUG do urllib3 ('POST /v1/logs HTTP/1.1 200'), que vai para o handler OTLP e dispara o envio seguinte: 25 POST /v1/logs em 25 s, para sempre (~86 mil linhas/dia de ruído no Loki por instância). O filtro só cobre loggers 'opentelemetry*'.
- Prova: `LOG_NIVEL=DEBUG OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4348 timeout -s TERM 25 uv run uvicorn app.main:app --port 8241 > api-debug.log 2>&1`; `jq -r .logger api-debug.log | sort | uniq -c` → 26 urllib3.connectionpool (25 'POST /v1/logs ... 200').
- Teste que falha, em backend/tests/plataforma/test_telemetria.py (mais `import logging` no topo):
```python
def test_log_de_debug_do_proprio_envio_nao_realimenta_o_envio(coletor: Coletor, linhas_de_log: Ler) -> None:
    logging.getLogger().setLevel("DEBUG")
    cliente, desligar = _app(coletor.url)

    cliente.get("/api/itens/1")
    time.sleep(4)  # API parada: depois do primeiro envio, não há linha nova da aplicação para mandar
    desligar()

    envios_de_log = [rota for rota, _ in coletor.envios if rota == "/v1/logs"]
    assert len(envios_de_log) <= 2, f"{len(envios_de_log)} envios de log com a API parada"
```
  `uv run pytest -q tests/plataforma/test_telemetria.py -k realimenta` → AssertionError: 4 envios de log com a API parada (1 failed). Com o filtro trocado por `startswith(("opentelemetry", "urllib3"))` numa cópia: 8 passed.
- Correção sugerida: o handler OTLP ignora também os loggers do cliente HTTP do exportador (urllib3; requests se logar), que continuam no stdout.
Reverificado: Revisor, 2026-12-09, R1-A-REVERIF2. Em `fdc2190`, `test_log_de_debug_do_proprio_envio_nao_realimenta_o_envio` passou com 1 `POST /v1/logs` observado no DEBUG. Na cópia sem `8ae9be6`, o mesmo teste falhou com 4 envios em 4 s de espera (limite 2). Coletor HTTP local do teste.

### REV-R1-A6-2 🔵 — lente 3 semântica — backend/app/plataforma/telemetria.py:81
- Cenário: GET /docs (200) e /openapi.json na API real (8240).
- Obtido: http_requisicao com rota null e status 200, e série no Prometheus sem http_target; o contrato de Log diz rota null só para requisição que não casa com rota (404). Causa: as rotas de docs do FastAPI são Route do Starlette, que não grava scope['route']. Impacto baixo (rota de dev); corrigir só se /docs ficar ligado fora de dev (ex.: docs_url=None ou ler o path da Route).
### QA-R1-A6-1 🟡 — qa/ca-9.sh, checagem do Prometheus (script de aceitação, não é produto)
- Passos: rodar o ca-9 uma vez; rodar de novo em até poucos minutos com OTEL_EXPORTER_OTLP_ENDPOINT vazio no script (cópia).
- Esperado: FAIL no Prometheus. Obtido: a checagem do Prometheus passa com a série da execução anterior; o script só falha adiante, no Loki.
- Evidência: com a exportação desligada, a única falha foi '[FAIL] CA9-EX2: Loki não retornou a linha de /api/me desta execução' (a do Prometheus vem antes e não disparou).
- Correção sugerida: exigir série com rótulo instance que não existia antes de a API subir (cada processo tem o seu). Fora do cartão R1-A6-QA.

### QA-R1-A6-2 🔵 — qa/ca-9.sh não exercita o token expirado da SPEC CA-9
- Provado à mão em dc00624: expirado há 72 s → 401 token_invalido; api.log, Loki e Tempo sem token. O script cobre só adulterado e malformado.

## SEG-R1-A6 — Segurança — 2026-12-08 (escopo: 539b3aa..9e053f5, perguntas 1 a 3 do cartão)

Veredito: 2 🟡, nenhum 🔴. Pergunta 3 (500 com CORS) limpa. Pergunta 2: o filtro de span, métrica e log segura query
string, Host, mensagem de exceção, método e id cru; o único vazamento é o tracestate (SEG-R1-A6-2).

### SEG-R1-A6-1 — O cliente escolhe o trace_id e entra no trace de outra pessoa · 🟡 Médio
- Reverificado: Segurança, 2026-12-09 ~03:00, FECHADO em fdc2190. Prova em SEG-R1-A6-REVERIF (fim da nota).
- Local: `backend/app/plataforma/telemetria.py:166` (`FastAPIInstrumentor.instrument_app` com o propagador global
  W3C, que extrai o `traceparent` da requisição); `tests/plataforma/test_telemetria.py:167` fixa o comportamento
  (`== ["a" * 32]`).
- Cenário (executado, API da cópia isolada em 8440 exportando para o Collector 4348):
  1. Vítima: `curl /api/recurso-da-vitima` → 404 com `trace_id=cb832bfda6076e4eb5d992f7dbe39951` no corpo.
  2. Atacante sem token: 3× `curl -H "traceparent: 00-cb832bfd…39951-00f067aa0ba902b7-01" /api/me` → 401; mais um
     GET num 404 devolve ao atacante o mesmo `trace_id` da vítima.
  3. 15 s depois: `GET :3240/api/traces/cb832bfd…` no Tempo → 5 spans (1 da vítima e 4 do atacante, pai
     `APBnqgupArc=` inexistente); `query_range` no Loki por esse trace_id → 5 linhas `http_requisicao` (3× `/api/me`
     401 e 2× 404).
- Impacto: sem autenticação, qualquer cliente junta requisições dele ao trace de outra pessoa, ou dá o mesmo
  trace_id a todas as suas requisições. Hoje isso contamina a correlação de log e trace. Na rodada 3, o trace_id é a
  ligação entre Tempo, LangSmith, Langfuse e o registro de auditoria: com ele escolhido pelo cliente, o "ver rastreio"
  e a auditoria por trace_id juntam execuções de usuários diferentes. O id não é único nem confiável (vault:
  `mistakes/biblioteca-semeia-random-global-e-colide-trace-ids.md`).
- Teste que falha (entra em `backend/tests/plataforma/test_telemetria.py`, usa o `coletor` e o `_app` de lá; o
  `test_cliente_nao_desliga_o_trace` passa a exigir um span exportado com trace_id diferente de `"a" * 32`):
```python
TRACE_DO_CLIENTE = "4bf92f3577b34da6a3ce929d0e0e4736"


def test_traceparent_do_cliente_nao_escolhe_o_trace_id(coletor: Coletor, linhas_de_log: Ler) -> None:
    cliente, desligar = _app(coletor.url)

    resposta = cliente.get("/falha", headers={"traceparent": f"00-{TRACE_DO_CLIENTE}-00f067aa0ba902b7-01"})
    desligar()

    (span,) = coletor.spans()
    (linha,) = _requisicoes(linhas_de_log())
    assert span.trace_id.hex() != TRACE_DO_CLIENTE
    assert linha["trace_id"] != TRACE_DO_CLIENTE
    assert resposta.json()["trace_id"] != TRACE_DO_CLIENTE
    assert span.parent_span_id == b""
```
  Saída hoje: `E  assert '4bf92f3577b34da6a3ce929d0e0e4736' != '4bf92f3577b34da6a3ce929d0e0e4736'` (1 failed).
- Correção recomendada: na borda pública, a API não extrai o contexto de entrada; todo span de servidor é raiz, com
  trace_id gerado pelo servidor. Em `instrumentar`, um propagador vazio (`set_global_textmap(CompositePropagator([]))`)
  basta, porque nada na API nem no front usa `traceparent` (grep em `frontend/src` e `docs/` → 0). Middleware que
  apaga o header não serve se entrar por `add_middleware`, porque fica por dentro do middleware do OpenTelemetry. Para
  a rodada 3: chave do registro de auditoria é o id da resposta gerado no servidor, trace_id sem UNIQUE, e o "ver
  rastreio" filtra por organização e usuário (RLS), nunca só por trace_id.

### SEG-R1-A6-2 — tracestate do cliente chega ao Tempo, por fora da lista de atributos · 🟡 Médio
- Reverificado: Segurança, 2026-12-09 ~03:00, FECHADO em 6877173 + fdc2190 (duas camadas). Prova em SEG-R1-A6-REVERIF (fim da nota).
- Local: `backend/app/plataforma/telemetria.py:93-110` (`_sem_dado_sensivel` copia `context=span.context`, que traz o
  `trace_state` extraído do header).
- Cenário (executado, mesmo roteiro do -1): `-H "tracestate: cpf=12345678900,email=fulano-arroba-exemplo"` → o Tempo
  devolve `"traceState":"cpf=12345678900,email=fulano-arroba-exemplo"` nos 3 spans de `/api/me`. O `baggage` não sai
  (testado: `baggage-secreto` ausente dos bytes enviados).
- Impacto: canal de texto livre do cliente (até 32 pares de 256 caracteres) para o Tempo, que fura a promessa da
  docstring ("sai só o que as listas daqui permitem"). Um SDK, extensão ou proxy no caminho que ponha dado do usuário
  no tracestate grava dado pessoal no Tempo.
- Teste que falha (mesmo arquivo; `SEGREDOS` do `test_nada_do_cliente…` pode receber os mesmos valores):
```python
def test_tracestate_e_baggage_do_cliente_nao_saem_do_processo(coletor: Coletor, linhas_de_log: Ler) -> None:
    cliente, desligar = _app(coletor.url)

    cliente.get(
        "/api/itens/1",
        headers={
            "traceparent": f"00-{TRACE_DO_CLIENTE}-00f067aa0ba902b7-01",
            "tracestate": "cpf=12345678900,email=fulano-arroba-exemplo",
            "baggage": "usuario=baggage-secreto",
        },
    )
    desligar()

    enviado = b"".join(corpo for _, corpo in coletor.envios)
    assert [s for s in (b"12345678900", b"fulano-arroba-exemplo", b"baggage-secreto") if s in enviado] == []
    assert "12345678900" not in json.dumps(linhas_de_log())
```
  Saída hoje: `E  AssertionError: assert [b'1234567890...roba-exemplo'] == []` (1 failed).
- Correção recomendada: a do -1 fecha este também. Como defesa no exportador, `_sem_dado_sensivel` monta o contexto
  com `TraceState()` vazio.

### Pergunta 3 — 500 com CORS (9c54fbb): limpo
- Executado na app real (`app.main.app`) com rota que levanta `RuntimeError("segredo-da-excecao senha=hunter2")` e
  outra com `HTTPException(400, detail="detalhe-interno-secreto")`, com `Origin` da lista de CORS: corpo fixo
  `{"codigo":"erro_interno","mensagem":"Erro interno.","trace_id":…}` e `{"codigo":"erro_http",…}`, headers só
  `content-*`, `access-control-allow-origin` e `vary`; 0 ocorrências do segredo no corpo, nos headers e no log (a
  linha de erro sai com `excecao: RuntimeError` e sem mensagem).

### Cobertura
- Revisado: `telemetria.py`, `log.py` (ponte OTLP), `erros.py`, `main.py`, `config.py` do intervalo e
  `infra/obs/collector.yaml` (sem processador que acrescente atributos). Não revisado: `qa/ca-9.sh`, mudanças de
  teste fora de `test_telemetria.py` e `test_erros.py`, configuração de Loki, Tempo, Prometheus e Grafana (fora do
  intervalo).
## [REV-R1-A-POL2-REVERIF-1] Cenário de proxy herdado depende do ambiente do pytest — 🔵 — lente: reverificação — 2026-12-09
Arquivo: `backend/tests/conftest.py:18` e `backend/tests/test_api_processo.py:33`.
Cenário e prova: em cópia descartável de `a35cda6`, remover a linha `NO_PROXY/no_proxy` e rodar `uv run pytest` sem proxy → 136 passaram. Rodar o mesmo mutante com `HTTP(S)_PROXY=http://127.0.0.1:1` e sem `NO_PROXY/no_proxy` → 31 falharam, inclusive `test_api_processo.py` e `test_telemetria.py`. Com a linha, os 136 passaram sob o mesmo proxy.
Sugestão: rodar `pytest tests/test_api_processo.py` com proxy morto e sem exceção herdada em uma verificação automatizada. Assim ela volta a falhar se o bypass de loopback desaparecer.
## SEG-R1-A6-REVERIF — Segurança — 2026-12-09 (escopo fechado: 6877173, fdc2190)

Veredito: APROVADO. SEG-R1-A6-1 e SEG-R1-A6-2 fechados; nenhum achado novo.

- Testes do achado, na suíte como entregues (diff conferido linha a linha com os blocos acima). Cópia isolada
  (`git worktree` em fdc2190), `pytest tests/plataforma/test_telemetria.py`:
  - HEAD: `10 passed`.
  - Sem `set_global_textmap(SemPropagacaoDeEntrada())`: `2 failed` (`test_traceparent_do_cliente_nao_escolhe_o_trace_id`,
    `assert 4bf92f35… != 4bf92f35…`; `test_cliente_nao_desliga_o_trace`); o teste do -2 fica verde, porque o
    `_sem_tracestate` sozinho segura o tracestate.
  - Sem as duas correções: `3 failed` (o do -2 com `assert [b1234567890...roba-exemplo] == []`).
  - Só sem `_sem_tracestate`: `3 passed` (o propagador vazio fecha o -2 também). São duas camadas independentes.
- Cenário dos 3 curls (API da cópia em 8440 exportando para o Collector 4348; Tempo 3240; Loki 3140):
  1. Vítima `GET /api/recurso-da-vitima` → 404, `trace_id=bdb0947c…43b7`.
  2. Atacante sem token, 3× `/api/me` com `traceparent: 00-bdb0947c…43b7-…-01`, `tracestate: cpf=12345678900,email=…`
     e `baggage` → 401 com trace_ids novos (`595b327d…`, `c701189f…`, `d97cdf8f…`); o GET num 404 → `42e8f393…`.
  3. 15 s depois: Tempo no trace da vítima → 1 span (raiz, 404); cada trace do atacante → 1 span raiz, `traceState`
     vazio; segredos em 0 dos 5 JSON do Tempo. Loki: 1 linha com o trace_id da vítima (antes, 5); 0 linhas com
     `12345678900|fulano-arroba|baggage-secreto`, de 16 linhas da API na janela.
- Efeito colateral (propagador global vazio): só `main.py:55` chama `instrumentar`; nenhum `inject`/`extract` no
  backend nem no front. Provado: depois de `instrumentar`, `propagate.inject({})` dentro de um span → `{}`. Hoje não
  quebra nada e ainda evita mandar o trace_id interno a terceiros (Anthropic, CEMADEN, ANA) se alguém ligar
  instrumentação de `httpx`. Risco para a rodada 3 (🔵, não vira cartão): o global é do processo inteiro, então
  (a) trace API → outbox → worker por header do RabbitMQ não se liga se usar `propagate.inject`/`extract`, e a
  tentação será voltar o padrão W3C, o que reabre o -1. Recomendação: na rodada 3, propagação interna com uma
  instância explícita de `TraceContextTextMapPropagator()` no publicador do outbox e no consumidor (só em canal
  interno, nunca na borda HTTP); o trace_id vai também como coluna do outbox, gerado no servidor; os testes do -1
  continuam na suíte como guarda. (b) Dentro do mesmo processo (LangGraph, tools) o contexto corre por contextvars e
  não depende de propagador; o LangSmith usa header próprio, fora do OTel. (c) Se o worker passar a chamar
  `instrumentar`, herda o propagador vazio: decidir lá de propósito.
- Cobertura: diff de 6877173 e fdc2190, `telemetria.py` inteiro e os 3 testes. Não revisado: o resto da faixa.
## [REV-R1-A-1] Os testes da D28 aceitam uma nova busca de JWKS antes dos 5 s — 🔴 — lente: testes que mentem — R1-A-LENTE2 — 2026-12-09
Arquivo: `backend/app/identidade/token.py:22` e `backend/tests/identidade/test_d28.py:51`.
Mutante na cópia de `f2bbcfb`: `ESPERA_COM_CACHE_VAZIO_S = 5` → `3`.
Cenário: o cache começa vazio, a primeira busca falha e o JWKS volta antes de 4 s. Pela D28, a requisição em 4 s ainda recebe `jwks_indisponivel` sem uma segunda busca. Em 5 s a busca já pode ocorrer. No mutante, a requisição em 4 s é validada porque já houve uma segunda busca.
Prova: `python -m pytest -q tests/identidade/test_d28.py` → 3 passaram no HEAD e 3 no mutante. O teste atual verifica 2 s e, em seguida, 8 s (os desvios do relógio se acumulam).
Correção sugerida: cobrir 4 s e o limite de 5 s com relógio controlado só no módulo sob teste. Acrescente em `backend/tests/identidade/test_d28.py`:
```python
def test_d28_so_repete_a_busca_depois_de_cinco_segundos(
    emissor: Emissor, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    agora = 100.0
    monkeypatch.setattr(modulo, "time", SimpleNamespace(monotonic=lambda: agora))
    validador = ValidadorDeToken(emissor.url, ISSUER, AUDIENCE)
    token = emissor.token()
    emissor.no_ar = False
    with pytest.raises(TokenRecusado, match="jwks_indisponivel"):
        validador.validar(token)

    emissor.no_ar = True
    agora = 104.0
    with pytest.raises(TokenRecusado, match="jwks_indisponivel"):
        validador.validar(token)
    assert emissor.buscas == 1

    agora = 105.0
    assert validador.validar(token)["sub"]
    assert emissor.buscas == 2
```
Comando da prova em cópia: `python -m pytest -q tests/identidade/test_d28.py::test_d28_so_repete_a_busca_depois_de_cinco_segundos` → HEAD: 1 passou. Mutante: 1 falhou (`DID NOT RAISE TokenRecusado`).
Reverificado: Revisor, 2026-12-09, R1-A-REVERIF3. Em `51b3b30`, os 13 testes de `test_d28.py` e `test_erros.py` passaram. O teste novo cobriu o limite de 4,9 s e 5,0 s. Com `ESPERA_COM_CACHE_VAZIO_S` de 5 para 3 apenas na cópia, ficou vermelho com `DID NOT RAISE TokenRecusado`. FECHADO.

## [REV-R1-A-2] Os testes aceitam mensagem vazia no envelope HTTP 500 — 🔴 — lente: testes que mentem — R1-A-LENTE2 — 2026-12-09
Arquivo: `backend/app/plataforma/erros.py:16` e `backend/tests/plataforma/test_erros.py:41`.
Mutante na cópia de `f2bbcfb`: trocar `"Erro interno."` por `""` no mapeamento de 500.
Cenário: falha inesperada na rota de teste `/quebra`. A D23 pede texto legível para gente. No mutante, o corpo preserva `codigo="erro_interno"` e `trace_id`, mas o usuário recebe `mensagem=""`.
Prova: `python -m pytest -q tests/plataforma/test_erros.py tests/identidade/test_api_me.py tests/plataforma/test_telemetria.py::test_falha_da_rota_fica_no_trace_e_no_log_so_com_o_tipo` → 27 passaram com o mutante.
Correção sugerida: exigir texto não vazio no 500. Acrescente em `backend/tests/plataforma/test_erros.py`:
```python
def test_500_tem_mensagem_legivel_no_envelope(cliente: TestClient) -> None:
    mensagem = cliente.get("/quebra").json()["mensagem"]

    assert isinstance(mensagem, str) and mensagem.strip()
```
Comando da prova em cópia: `python -m pytest -q tests/plataforma/test_erros.py::test_500_tem_mensagem_legivel_no_envelope` → HEAD: 1 passou. Mutante: 1 falhou (`AssertionError: assert (True and '')`).
Reverificado: Revisor, 2026-12-09, R1-A-REVERIF3. Teste do commit `2f58976` verde em `51b3b30` (13 testes de `test_d28.py` e `test_erros.py`). Com a mensagem padrão do 500 vazia apenas na cópia, ficou vermelho com `AssertionError: assert (True and '')`. FECHADO.

### QA-R1-A-1 — 🔴 `make gates` sai com 2 no HEAD: o vulture reprova app/plataforma/telemetria.py (CA-8)
- Passos: `cd backend && uv run --locked vulture` (ou `make gates`) em e82c2b8, árvore limpa.
- Esperado (SPEC CA-8, 1º exemplo): o comando único sai com 0 e cada um dos gates mostra OK.
- Obtido: `[gate] vulture: FALHOU`, `make gates` sai com 2; os outros 14 gates saem OK. Saída do vulture: telemetria.py:59 `extract` (60%), :60 `carrier` e `getter` (100%), :64 `inject` (60%), :65 `carrier` e `setter` (100%), :69 `fields` (60%). São os métodos da classe de propagador sem entrada, nascida no commit fdc2190 (SEG-R1-A6-1); nenhum gate rodou depois dele.
- Evidência: .maestri/capturas/R1-A-PROVA/vulture-head.log (exit=3) e ca-8-rodada2.log (`[FAIL] CA8-EX1: make gates saiu com 2`; as mordidas EX2a-c, ADV1-3 passam).
- Não corrigido (QA não altera código de produção). Correção cabe ao Backend: `ignore_names` no [tool.vulture] com justificativa, ou whitelist; depois rodar `make gates` inteiro.

### QA-R1-A-2 — 🔵 o aio_pika loga a URL do RabbitMQ com a senha mascarada (CA-7 ADV3)
- Com o RabbitMQ fora, o worker emite "Connection to amqp://<usuario>:******@localhost:<porta>// closed. Reconnecting…" (logger aio_pika.robust_connection, JSON, 5 linhas em 5 s). A senha não aparece (grep -F da senha = 0), mas o usuário do broker sim.
- O regex do qa/ca-7.sh ADV3 tratava a máscara como vazamento; ajustado para ignorar `******` (commit 904ead1). Sem cartão.
### QA-R1-B1-FIX1-1 — 🔴 make gates sai 2: trivy acha CVE-2026-136270 (HIGH, corrigido) na imagem do Postgres (CA-8, head f01779d, 2026-12-10)
- Passos: infra do compose no ar; make gates no head f01779d (flock + systemd-run, teto 8G). Esperado: 15 de 15 OK, saída 0. Obtido: 14 OK, '[gate] trivy: FALHOU', saída 2.
- Causa: trivy image sobre infra/postgres (Debian 13.8) → 'Total: 4 (HIGH: 4, CRITICAL: 0)': CVE-2026-136270 em libc-bin, libc-l10n, libc6 e locales, instalado 2.41-12+deb13u5, corrigido em 2.41-12+deb13u6. O banco de vulnerabilidades foi atualizado na execução ('Need to update DB', 2026-12-10T06:29Z); o .trivyignore.yaml só cobre o gosu e o DS-0002. Os outros 14 gates passam.
- Evidência: qa-local:2026-12-08-fundacao/R1-B1-FIX1/make-gates.txt@cb0da2ad9f378533e3fdae9bc44dede7c4207ad3cdcf3ac9986ab9833bc03b4a
- Não corrigido (QA não altera código de produção). Opções para o Maestro/Segurança: reconstruir a imagem com a base atualizada (apt upgrade da libc no infra/postgres/Dockerfile) ou exceção com id, motivo e data (D20). Depois, QA repete make gates inteiro e atualiza a linha C1 do CA-8 nas PROVAs.
- Reverificado: QA, 2026-12-10, FECHADO em c879853 (correção do DevOps, R1-C4-FIX3). make gates inteiro: 15 de 15 OK, trivy OK, exit=0; trivy image: /postgres.tar (debian 13.8) com 0 vulnerabilidades, sem CVE-2026-136270, sem nova exceção em .trivyignore.yaml. Prova: qa-local:2026-12-08-fundacao/R1-B1-FIX1-REVERIF/make-gates.txt@ffcc5aa4bdd75ee33077407dacc9de3ef77268fe68edebe5ac8d00dbeb2265d7
### QA-R1-C-PROVA-1 — 🔵 o client embutido admin-cli aceita grant de senha no realm pampasentinel (CA-5, CA-6; head c879853, 2026-12-10)
- Passos: POST /realms/pampasentinel/protocol/openid-connect/token com grant_type=password e client_id=admin-cli (usuário de dev, e usuário inexistente para não travar a conta). Esperado (D18 e SPEC CA-6/CA-5): sem grant de senha no realm. Obtido: pampasentinel-web, account-console e security-admin-console respondem unauthorized_client; admin-cli responde invalid_grant (grant aceito) e, com a senha certa, devolve token (aud=http://localhost:8190/admin/realms/pampasentinel, azp=admin-cli).
- Impacto medido: GET /api/me com esse token → 401 token_invalido (a API exige aud pampasentinel-api); o CA-5 e o CA-6 seguem verdes. É caminho de tentativa de senha sem PKCE, mitigado pela proteção contra força bruta do realm.
- Evidência: qa-local:2026-12-08-fundacao/R1-C-PROVA/nv-executores.log@3563e87d503d560384e5f29bfc1d6f14a90c5b0e03763de5dd74f3b0b8749f9f
- Não corrigido, sem cartão (🔵). Sugestão ao DevOps, se o Maestro quiser: declarar admin-cli no realm JSON com directAccessGrantsEnabled=false.
## [QA-R1-C-PROVA-1] admin-cli aceita grant de senha no realm — 🔵 — lente: aceitação — R1-C-PROVA — 2026-12-10
Cenário: grant de senha no admin-cli · Obtido: token emitido; a API recusa o token (401). Sugestão: directAccessGrantsEnabled=false no admin-cli. Gustavo decide se entra em outra rodada.

### [ESC-2] Glob sem aspas em comando de rede (Segurança) — categoria: processo — devia ter sido pego em: execução do cartão — por que não: curl --noproxy * sem aspas expandiu nomes de arquivo e mandou requisições a hosts externos com headers fictícios — checagem criada: nenhuma ainda; candidata: gancho PreToolUse que nega curl/wget com * sem aspas.
### [ESC-3] Maestro perguntou ao Gustavo o que o modo autônomo já decide (novo julgamento) — categoria: processo — devia ter sido pego em: role do Maestro — por que não: a role reserva o novo julgamento ao Gustavo e o AGENTS.md do modo autônomo prevalece, sem citar esse caso — checagem: só texto (memória do Maestro e nota para o AGENTS.md: o modo autônomo cobre também o novo julgamento), porque não há como checar por comando.
### [ESC-4] Gancho git-commit-gate pede confirmação humana em comando com git dentro de outra ferramenta — categoria: processo — devia ter sido pego em: setup — checagem: item no PARA_GUSTAVO.md (é configuração dele).
### [ESC-1] confere-prova.sh --final não aceita novo julgamento — categoria: processo (kit) — devia ter sido pego em: fechamento — por que não: rodada-integrada.py fixa .maestri/cartoes/rodada-julgamento.md e entregas/rodada-julgamento-Juiz.md; o segundo julgamento (rodada-julgamento2) diverge da versão do primeiro — checagem criada: nenhuma; para o kit: aceitar o cartão de julgamento como argumento do --final. Contorno usado: a mesma função final() com CARD e VERDICT do julgamento 2.

<!-- fim -->
