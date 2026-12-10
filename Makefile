# Todos os gates de qualidade (D20). `make gates` roda os 15, sem parar no primeiro que falha; `make gate-<nome>`, um só.
# Pré-requisitos: uv sync, pnpm install, Docker, rede e a infra do compose no ar (testes de integração).
GATES := lint format typecheck testes cobertura import-linter vulture deptry knip pip-audit pnpm-audit semgrep gitleaks trivy build

GATE := bash scripts/gate.sh
NO_BACK := cd backend && uv run --locked
NO_FRONT := cd frontend && pnpm

# Gate não instala nada: com o padrão do pnpm 11, rodar numa cópia reinstalaria o node_modules.
export pnpm_config_verify_deps_before_run := false

.PHONY: gates $(addprefix gate-,$(GATES))
.NOTPARALLEL:

gates:
	@$(MAKE) --no-print-directory -k $(addprefix gate-,$(GATES))

gate-lint:
	@$(GATE) lint '$(NO_BACK) ruff check .' '$(NO_FRONT) lint'

gate-format:
	@$(GATE) format '$(NO_BACK) ruff format --check .'

gate-typecheck:
	@$(GATE) typecheck '$(NO_BACK) mypy app' '$(NO_FRONT) typecheck'

gate-testes:
	@$(GATE) testes '$(NO_BACK) pytest' '$(NO_FRONT) test'

gate-cobertura:
	@$(GATE) cobertura '$(NO_BACK) pytest --cov --cov-report=json && uv run --locked python scripts/piso_cobertura.py' '$(NO_FRONT) coverage'

gate-import-linter:
	@$(GATE) import-linter '$(NO_BACK) lint-imports'

gate-vulture:
	@$(GATE) vulture '$(NO_BACK) vulture'

gate-deptry:
	@$(GATE) deptry '$(NO_BACK) deptry .'

gate-knip:
	@$(GATE) knip '$(NO_FRONT) knip'

gate-pip-audit:
	@$(GATE) pip-audit '$(NO_BACK) pip-audit'

gate-pnpm-audit:
	@$(GATE) pnpm-audit '$(NO_FRONT) audit'

gate-semgrep:
	@$(GATE) semgrep 'bash scripts/scanner.sh semgrep'

gate-gitleaks:
	@$(GATE) gitleaks 'bash scripts/scanner.sh gitleaks'

gate-trivy:
	@$(GATE) trivy 'bash scripts/scanner.sh trivy'

gate-build:
	@$(GATE) build '$(NO_FRONT) build'
