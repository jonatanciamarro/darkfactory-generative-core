# Plano de Implementação (DAG) — IMP-0036 / ADR-028: DarkFactory Agent-Native Surface

> **Ticket**: IMP-0036 · **ADR**: `docs/adr/ADR-028-agent-native-surface.md`
> **Branch**: `feat/IMP-0036-agent-native-surface` (nunca `main`)
> **Framework**: Corporate 5-Phase Pipeline (Fase 0 → Gate 2)
> **Origem**: `grill-v2` (`grill_analyzer.py`) + `plan-v2` (`plan_engine.py`) executados na Fase 1;
> este documento foi curado manualmente para remover ruído do scan automático (`.venv`/`.cache`
> listados pelo gerador bruto).

---

## 1. Blast Radius (escopo real)

Arquivos aditivos da Fatia 1 (nenhum arquivo existente é modificado):

| Arquivo | Papel |
|---|---|
| `docs/adr/ADR-028-agent-native-surface.md` | Decisão arquitetural (Accepted) |
| `docs/AI_AGENT_GUIDE.md` | Guia canônico de operação por agentes de IA |
| `src/agent_surface/__init__.py` | Export público (`__all__`) |
| `src/agent_surface/contracts.py` | `ToolSpec`, `ToolResult`, `ToolError`, `ToolCatalog`, enums e helpers |
| `tests/test_agent_surface_contracts.py` | Testes de contrato + caos |
| `tests/test_ai_agent_guide.py` | Testes de verdade documental (paths existentes) |

Consumidores futuros (Fatias 2–3): CLI de domínio e MCP server `darkfactory`; hardening de
`src/mcp/google_flow_server.py`; harnesses `.opencode/`, `.claude/`, `.codex/` e `.mcp.json` raiz.

Risco de regressão da Fatia 1: baixo (aditivo). Risco das Fatias 2–3: médio/alto (MCP mutável,
paths e chamadas externas) → gates e testes de caos obrigatórios.

---

## 2. DAG de Execução

### T1 — Fatia 1: Contratos & Guia (atual)
- **Componentes**: `docs/AI_AGENT_GUIDE.md`, `docs/adr/ADR-028-agent-native-surface.md`,
  `docs/plans/imp-0036-agent-native-surface-plan.md`, `src/agent_surface/__init__.py`,
  `src/agent_surface/contracts.py`, `tests/test_agent_surface_contracts.py`,
  `tests/test_ai_agent_guide.py`.
- **Dependências**: nenhuma.
- **Validação**: `venv\Scripts\python.exe -m pytest tests/test_agent_surface_contracts.py tests/test_ai_agent_guide.py -q`
  + pre-flight completo (ruff, mypy, secret scanner, suíte global).
- **Rollback**: remover os arquivos aditivos da Fatia 1.

### T2 — Fatia 2: CLI de domínio agent-native (bloqueada pelo Gate 2 da Fatia 1)
- **Componentes**: pacote CLI modular, subcomandos por domínio, `--format json`, `--dry-run`,
  exit codes estáveis, fachada compatível em `run_pilot_pipeline.py`, testes de contrato.
- **Dependências**: T1 (contratos `ToolSpec`/`ToolResult`/`ToolError`).
- **Validação**: testes de CLI JSON + caracterização do `run_pilot_pipeline.py`.
- **Rollback**: manter `run_pilot_pipeline.py` original como fachada; reverter CLI aditiva.

### T3 — Fatia 3: MCP server `darkfactory` + hardening Google Flow + registro (bloqueada pelo Gate 2 da Fatia 2)
- **Componentes**: MCP server de domínio sobre stdio JSON-RPC usando `ToolCatalog`;
  hardening de `src/mcp/google_flow_server.py` (`allow_mutations`, confinamento canônico de
  path, timeouts); registro em `.mcp.json`, `.opencode/opencode.json`, Codex e launcher portátil.
- **Dependências**: T1, T2 (handlers da CLI reutilizados como backend das tools).
- **Validação**: handshake JSON-RPC, `tools/list` determinístico, mutação bloqueada sem
  `allow_mutations=True`, testes de path traversal/timeout, `clientInfo` dos 4 harnesses.
- **Rollback**: remover registro MCP dos harnesses e reverter hardening mantendo a flag
  desligada por default.

### T4 — Fatia 4: Wiring/reachability + registries + paridade (bloqueada pelo Gate 2 da Fatia 3)
- **Componentes**: auditoria de reachability dos módulos DarkFactory, registries
  (`.agents/orchestration/`), paridade de hooks/commands, atualização do guia e `state.md`.
- **Dependências**: T1, T2, T3.
- **Validação**: suíte global verde + auditoria de wiring/reachability PASS.
- **Rollback**: restaurar registries/hooks versionados.

---

## 3. Zero-Downtime & Expand/Contract

Sem migração de banco. A estratégia é **expand-only**:
1. Adicionar contratos e guia (T1) sem alterar código em uso.
2. Adicionar CLI (T2) mantendo `run_pilot_pipeline.py` como fachada compatível.
3. Adicionar MCP e `allow_mutations` (T3) mantendo `dry_run` e chamadas legadas até migração.
4. Só então trocar registries/wiring (T4).

---

## 4. Matriz de Contratos TDD (Shift-Left)

- [x] `tests/test_agent_surface_contracts.py::test_tool_spec_is_frozen_and_forbids_extra_fields`
- [x] `tests/test_agent_surface_contracts.py::test_tool_spec_rejects_invalid_names`
- [x] `tests/test_agent_surface_contracts.py::test_tool_spec_requires_object_input_schema`
- [x] `tests/test_agent_surface_contracts.py::test_tool_spec_mutation_classification`
- [x] `tests/test_agent_surface_contracts.py::test_tool_spec_from_model_derives_json_schema`
- [x] `tests/test_agent_surface_contracts.py::test_tool_spec_to_mcp_tool_shape_and_annotations`
- [x] `tests/test_agent_surface_contracts.py::test_tool_error_rejects_retryable_for_deterministic_codes`
- [x] `tests/test_agent_surface_contracts.py::test_tool_result_invariants`
- [x] `tests/test_agent_surface_contracts.py::test_tool_result_envelope_is_deterministic_and_roundtrips`
- [x] `tests/test_agent_surface_contracts.py::test_tool_catalog_rejects_duplicate_names`
- [x] `tests/test_agent_surface_contracts.py::test_tool_catalog_orders_deterministically_and_serializes_mcp`
- [x] `tests/test_ai_agent_guide.py::test_guide_boot_order_and_canonical_sources`
- [x] `tests/test_ai_agent_guide.py::test_guide_documents_real_repository_surface`
- [x] `tests/test_ai_agent_guide.py::test_guide_does_not_cite_nonexistent_repo_paths`
- [x] `tests/test_ai_agent_guide.py::test_adr_028_records_accepted_decision`

Caos / bordas cobertos na Fatia 1: nome com `\n`, schema sem `type="object"`/`properties`,
`retryable=True` em código determinístico, `ok=True` com erro, `ok=False` sem erro, `data` em
falha, duplicata no catálogo, aliasing do `inputSchema` no payload MCP, `schema_version`
divergente.

---

## 5. Rollback & Recuperação

- Falha em qualquer teste da Fatia 1: reverter apenas o arquivo envolvido (`git restore` ou
  remoção do arquivo aditivo) e reexecutar o teste alvo.
- Nunca deixar o working tree com alteração parcial bloqueante.
- Falhas nas Fatias 2–4: cada slice tem rollback próprio descrito em T2/T3/T4 e nunca toca a
  branch `main`.
