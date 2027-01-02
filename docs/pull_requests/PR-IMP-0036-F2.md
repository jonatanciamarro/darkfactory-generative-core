# feat(agent-cli): domain CLI with JSON envelopes and mutation gate (IMP-0036 F2)

> **Ticket**: `IMP-0036` · **ADR**: `docs/adr/ADR-028-agent-native-surface.md`
> **Fatia**: 2 de 4 — CLI de domínio
> **Target**: `main` · **Branch**: `feat/IMP-0036-f2-domain-cli`
> **Depende de**: PR #113 (F1 — contratos + guia), já mergeado.

---

## 1. Contexto

A F1 entregou os contratos imutáveis (`ToolSpec`/`ToolResult`/`ToolError`/`ToolCatalog`) e o
guia do agente. A F2 liga esses contratos a uma CLI real e testável, sem alterar o
`run_pilot_pipeline.py`: o orquestrador legado continua sendo o motor, e a CLI agent-native
atua como fachada com envelope JSON, exit codes e gate de mutação.

## 2. O que foi entregue

| Arquivo | Papel |
|---|---|
| `src/darkfactory_cli/app.py` | Parser argparse, renderização texto/JSON e exit codes estáveis. |
| `src/darkfactory_cli/catalog.py` | Specs (`ToolSpec.from_model`) + modelos de entrada Pydantic + registro dos handlers. |
| `src/darkfactory_cli/registry.py` | Executor: validação, gate de mutação (`allow_mutations`/`dry_run`) e tradução de exceções para `ToolResult`. |
| `src/darkfactory_cli/handlers.py` | Operações reais: `system_doctor`, `pipeline_steps`, `pipeline_run` (subprocesso do legado) e `qa_editorial`. |
| `src/darkfactory_cli/meta.py` | Catálogo canônico de 17 steps e 9 phases. |
| `src/darkfactory_cli/__main__.py` | Entrypoint `python -m src.darkfactory_cli`. |
| `src/agent_surface/paths.py` | Confinamento canônico de caminhos ao workspace (traversal → `not_allowed`). |
| `tests/test_darkfactory_cli.py` | 19 testes: contrato do registry, exit codes, gate, path traversal, drift AST e entrypoint vivo. |
| `docs/AI_AGENT_GUIDE.md` | Seção 6.1 com comandos/exit codes; inventário e estado do wiring atualizados. |
| `state.md` | F1 mergeado (#113) e status da F2. |

Comandos:

```powershell
venv\Scripts\python.exe -m src.darkfactory_cli system doctor --format json
venv\Scripts\python.exe -m src.darkfactory_cli pipeline steps --format json
venv\Scripts\python.exe -m src.darkfactory_cli pipeline run --step research --dry-run --format json
venv\Scripts\python.exe -m src.darkfactory_cli qa editorial --format json
```

Exit codes: `0` ok · `2` invalid_input · `3` not_allowed · `4` not_found · `5` conflict ·
`6` timeout · `7` upstream_error · `1` internal_error.

## 3. Decisões

- **Reuso do registry para o MCP (F3)**: a F3 vai expor exatamente este `CommandRegistry` via
  JSON-RPC, sem duplicar handlers/validação.
- **Gate fail-closed**: `pipeline_run` é `EXTERNAL_ACTION`; sem `--dry-run` nem
  `--allow-mutations` o executor retorna `not_allowed` antes de qualquer subprocesso.
- **Zero drift**: teste AST extrai as choices reais do `run_pilot_pipeline.py` e compara com
  `meta.py`; não há lista duplicada no legado.
- **Saída limitada**: tails de stdout/stderr (4000 chars) dentro do envelope para evitar
  respostas gigantes de render.

## 4. Evidências

- `pytest tests/test_darkfactory_cli.py` → **19 passed**.
- `pytest tests/test_ai_agent_guide.py tests/test_agent_surface_contracts.py` → verdes.
- `ruff check` nos arquivos novos: **All checks passed** · `mypy src/darkfactory_cli src/agent_surface`: **Success**.
- Smoke manual: `pipeline steps` (texto), `system doctor --format json`, `qa editorial` no
  shotlist rastreado (`passed=true`) e `pipeline run` bloqueado com exit 3.
- Secret scanner: PASS.

## 5. Testes

```powershell
venv\Scripts\python.exe -m pytest tests/test_darkfactory_cli.py -q
venv\Scripts\python.exe -m pytest tests/test_ai_agent_guide.py tests/test_agent_surface_contracts.py -q
```

## 6. Rollback

Mudanças aditivas (novo pacote + teste + docs/state). Reverter o merge do PR remove a CLI sem
afetar `run_pilot_pipeline.py`, dashboard ou MCP existente.

## 7. Segurança

- [x] Mutação exige `--allow-mutations` ou `--dry-run`.
- [x] Parâmetros de arquivo confinados ao workspace (`../` → `not_allowed`).
- [x] Sem segredos no diff; secret scanner PASS.
- [x] Nenhum arquivo de `data/` ou de outra sessão incluído.
