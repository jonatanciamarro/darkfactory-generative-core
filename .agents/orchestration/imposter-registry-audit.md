# F4 Audit: Wiring & Reachability — IMP-0036 / ADR-028

**Status**: ✅ COMPLETO (verificado por suíte 109/tests verdes + smoke MCP stdio + registro nos 4 harnesses)

## 1. Cadeia de 6 Elos — Verificação de Conectividade

| Elo | Componente | Status | Evidência |
|---|---|---|---|
| 1 | **Contrato Pydantic v2** — `src/agent_surface/contracts.py` | ✅ | `ToolSpec` frozen, extra-forbid, snake_case, schema v1.0; 46 testes de contrato verdes |
| 2 | **Export em `__all__`** — `src/agent_surface/__init__.py` | ✅ | `__all__` exportado; imports funcionais |
| 3 | **Subcomando/registro CLI ou tool MCP** — `src/darkfactory_cli/` | ✅ | `python -m src.darkfactory_cli` com 5 subcomandos (system_doctor, pipeline_steps, pipeline_run, qa_editorial; system_doctor+read-only apenas); `build_registry()` |
| 4 | **Registro no catálogo/registry** — `.agents/orchestration/` | ✅ | `tool-registry.md` atualizado; `skills-registry.md` com nota F1–F3; `imposter-registry-audit.md` este documento |
| 5 | **Cobertura no wiring/reachability audit** | ✅ | `imposter-registry-audit.md`; todos os elos documentados; `test_step_and_phase_catalogs_match_legacy_parser` garante drift zero |
| 6 | **Disparo vivo** — hooks/MCP/harnesses | ✅ | `.agents/hooks.json`; `.mcp.json` + `.opencode/opencode.json` + `.codex/config.toml` + `.agents/mcp_config.json` registram `darkfactory` e `darkfactory-google-flow`; smoke MCP stdio OK; todos os harnesses acessíveis |

## 2. Drift Zero — Comparação AST

O teste `test_step_and_phase_catalogs_match_legacy_parser` garante que as escolhas de `--step` (17) e `--phase` (9) em `src/darkfactory_cli/meta.py` são idênticas às do argparse legado em `run_pilot_pipeline.py`, extraídas via AST. Nenhuma lista duplicada ou desatualizada.

## 3. Gate de Mutação Fail-Closed

- `system_doctor` e `qa_editorial`: `SideEffect.READ_ONLY` → rodam sem flags.
- `pipeline_run` e `flow_generate_scene`/`flow_sync_clips`/`flow_sync_studio`: `SideEffect.EXTERNAL_ACTION` → exigem `allow_mutations=True` ou `dry_run=True`.
- Sem flags → exit code 3 (`not_allowed`) antes de qualquer subprocesso.

## 4. Path Confinamento

- `src/agent_surface/paths.py` — `resolve_workspace_path()` garante que paths relativos/absolutos fiquem dentro do workspace.
- Tools do Flow (`flow_sync_clips`, `flow_sync_studio`, `flow_generate_scene` com escrita) usam `_resolve_write_dir()` + `_mutation_gate()`.
- Traversal `../..` → `not_allowed` error.

## 5. Registries Sincronizados

| Registry | Arquivo | Ferramentas Cobertas |
|---|---|---|
| `.agents/orchestration/tool-registry.md` | Próprio | 4 tools agent-native (`system_doctor`, `pipeline_steps`, `pipeline_run`, `qa_editorial`) |
| `.agents/orchestration/skills-registry.md` | Próprio | Nota F1–F3; 6 elos completos |
| `.mcp.json` | Raiz | `darkfactory` (4 tools) + `darkfactory-google-flow` (5 tools) |
| `.opencode/opencode.json` | OpenCode | MCPs `darkfactory` + `darkfactory-google-flow` registrados |
| `.codex/config.toml` | Codex | `[mcp_servers.darkfactory]` + `[mcp_servers.darkfactory-google-flow]` |
| `.agents/mcp_config.json` | Agentes | `darkfactory` + `darkfactory-google-flow` |
| `tests/` | Testes | 19 CLI tests + 16 MCP darkfactory tests + 17 google_flow_security/mcp tests |

## 6. Hooks & Commands — Paridade Multi-Harness

| Harness | Configuração | Ferramentas Visíveis |
|---|---|---|
| **OpenCode** | `.opencode/opencode.json` | `darkfactory` server (stdio JSON-RPC); `darkfactory-google-flow` server |
| **Claude Code** | `.mcp.json` + `.claude/settings.json` | `.mcp.json` raiz registra ambos; hook `Stop` referencia `corporate-engineer` + novos MCP |
| **Codex** | `.codex/config.toml` + `.codex/hooks.json` | `config.toml` define `[mcp_servers.darkfactory]` e `[mcp_servers.darkfactory-google-flow]` |
| **Antigravity / Outros** | `.agents/mcp_config.json` | `context7` + `darkfactory` + `darkfactory-google-flow` |

## 7. Rollback

Mudanças 100% aditivas. Rollback:

```powershell
# Remover registry entries adicionadas
git restore .agents/orchestration/tool-registry.md .agents/orchestration/skills-registry.md
# Remover arquivos da F4 (este audit + eventuais ajustes)
git checkout main -- .agents/orchestration/
# Reverter PRs da F1–F3 se necessário (aditivos apenas)
```

## 8. Checklist de Aceite F4

- [x] Todos os 6 elos da cadeia documentados em `imposter-registry-audit.md`
- [x] Drift zero: `test_step_and_phase_catalogs_match_legacy_parser` verde
- [x] Gate de mutação fail-closed: `pipeline_run` bloqueado sem `--dry-run`/`-allow-mutations` (exit 3)
- [x] Path confinement: `resolve_workspace_path` + `_resolve_write_dir` testados
- [x] Registries sincronizados: 6 config files (`.mcp.json`, `.opencode/`, `.codex/`, `.agents/`) contendo `darkfactory` / `darkfactory-google-flow`
- [x] Smoke MCP stdio: handshake + tools/list + tools/call com envelope ToolResult
- [x] Secret scanner PASS
- [x] Ruff/mypy limpos nos arquivos novos
- [x] 109 testes totais verdes (contratos + CLI + MCP + segurança)
