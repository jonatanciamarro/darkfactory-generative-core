# ADR-028: DarkFactory Agent-Native Surface (Contratos, CLI e MCP para Agentes de IA)

> **Status**: Accepted (Gate 1 confirmado pelo usuário via `corp-pipeline`)
> **Data**: 2027-01-01
> **Ticket**: IMP-0036
> **Branch**: `feat/IMP-0036-agent-native-surface`
> **Relacionados**: ADR-021 (DTOs Pydantic v2), ADR-022 (triage dict domínio vs protocolo), ADR-025 (checkpoints/CI), ADR-027 (zero-quota offline-first)
> **Guia operacional do domínio**: `docs/AI_AGENT_GUIDE.md` (criado na Fatia 1)
> **Plano**: `docs/plans/imp-0036-agent-native-surface-plan.md`

---

## 1. Contexto e Declaração do Problema

O DarkFactory já é uma esteira completa de produção de documentários (`run_pilot_pipeline.py`,
motores em `src/`, Dashboard FastAPI `:8502`, suíte pytest extensa, governança `corp-pipeline`).
Porém, a superfície que um agente de IA (OpenCode, Codex, Antigravity, Claude Code) consegue
descobrir e operar ainda é fraca:

| # | Lacuna | Evidência no repositório |
|---|---|---|
| 1 | Guia próprio inexistente | Não havia `docs/AI_AGENT_GUIDE.md`; o guia disponível era o do repo irmão `corporate-engineer` |
| 2 | Sem CLI de domínio agent-native | `run_pilot_pipeline.py` é argparse monolítico; `pyproject.toml` não define `[project]` nem entrypoint; sem `--format json` padronizado |
| 3 | Sem MCP de domínio abrangente | Só `src/mcp/google_flow_server.py` (server `darkfactory-google-flow`, 5 tools) |
| 4 | MCP existente inalcançável | `.opencode/opencode.json` só registra `corporate-engineer`; `.agents/mcp_config.json` só tem `context7`; não existe `.mcp.json` raiz; `.codex/` só tem hooks |
| 5 | MCP sem gate de mutação/confinamento | `google_flow_server.py` expõe tools mutáveis (`flow_generate_scene`, `flow_sync_clips` com `move_file`, `flow_sync_studio`) sem `allow_mutations`, sem confinamento de path e sem timeouts |
| 6 | Sem contrato comum de tool | DTOs de domínio existem (ADR-021/022), mas não há envelope `ToolSpec`/`ToolResult`/`ToolError` nem JSON Schema derivado |
| 7 | Wiring/reachability do domínio | `audit --wiring` cobre o framework `corporate-engineer`, não a reachability dos módulos DarkFactory; registries genéricos |
| 8 | Paridade multi-harness incompleta | Hooks usam `.venv`/fallbacks variados; `.opencode` fixa caminho Windows de `venv`; só `/sysinit` exposto em `.opencode/commands` e `.claude/commands` |
| 9 | Docs orientados a operação humana | README focado em produção/YouTube; sem catálogo de tools, schemas ou playbooks para agentes |

A avaliação de Fase 0 (`sysinit`, `prompt refine`, `gate-advise` HIGH, `staff-brief`) e a
validação dialética HIGH (`dialectic`, status `VERIFIED`) convergiram para a mesma diretriz:
**contratos imutáveis primeiro, superfície read-only por default e mutação apenas por opt-in
explícito**.

---

## 2. Decisão

Adotar uma **superfície agent-native em camadas**, evoluindo o DarkFactory sem quebrar a operação
atual (pipeline e dashboard continuam funcionando):

1. **Guia canônico do domínio** — `docs/AI_AGENT_GUIDE.md` adaptado ao inventário real
   (não é cópia do guia do `corporate-engineer`): boot order, inventário, playbooks, DoD,
   armadilhas e glossário.
2. **Contratos Pydantic v2 imutáveis** — `src/agent_surface/contracts.py` (exportado em
   `src/agent_surface/__init__.py`) com:
   - `ToolSpec`: `name` snake_case (`^[a-z][a-z0-9_]{1,63}$`), `description`, `domain`
     (`ToolDomain`), `side_effect` (`SideEffect`: `read_only` / `local_write` /
     `external_action`), `input_schema` JSON Schema com `type="object"` e `properties`.
     Propriedades derivadas `mutating` e `needs_mutation_opt_in`; `from_model()` deriva o
     schema de um `BaseModel` Pydantic v2; `to_mcp_tool()` gera o item de `tools/list` com
     `annotations` (`readOnlyHint`, `destructiveHint`, `openWorldHint`).
   - `ToolError` / `ToolErrorCode`: códigos estáveis (`invalid_input`, `not_allowed`,
     `not_found`, `conflict`, `timeout`, `upstream_error`, `internal_error`); códigos
     determinísticos **não** podem ser `retryable=True`.
   - `ToolResult`: envelope congelado com `schema_version = "1.0"`; invariantes
     `ok=True ⇒ error is None` e `ok=False ⇒ error is not None ∧ data is None`;
     `to_envelope()` com ordem de chaves fixa para saída determinística.
   - `ToolCatalog`: coleção sem nomes duplicados, ordenada alfabeticamente, com
     `to_mcp_tools()` determinístico.
   - Helpers `tool_ok()` e `tool_error()`.
3. **CLI de domínio modular** (Fatia 2) — subcomandos por domínio, `--format json`,
   exit codes estáveis, `--dry-run` e fachada compatível em `run_pilot_pipeline.py`.
4. **MCP server `darkfactory`** (Fatia 3) — tools de domínio com DTOs de entrada/saída,
   **read-only por default**, mutação apenas com `allow_mutations=True` explícito,
   confinamento canônico de paths ao workspace, timeouts e erros via `ToolResult`.
   Inclui **hardening** do `src/mcp/google_flow_server.py` sob as mesmas regras.
5. **Registro nos harnesses** (Fatia 3) — `.mcp.json` raiz (Claude Code),
   `.opencode/opencode.json`, configuração MCP do Codex e launcher portátil único.
6. **Wiring, registries e paridade** (Fatia 4) — auditoria de reachability do domínio,
   registries de tools atualizados e paridade de hooks/commands entre harnesses.

### 2.1 Regra de segurança fail-closed

- Tool `READ_ONLY` pode ser executada sem flag.
- Tool `LOCAL_WRITE` ou `EXTERNAL_ACTION` **exige** `allow_mutations=True`; sem a flag o
  servidor responde `ToolResult(ok=False, error.code=not_allowed)`.
- Todo caminho recebido por tool é resolvido e confinado a raízes permitidas do workspace
  (rejeita traversal/absoluto externo com `not_allowed` ou `invalid_input`).
- Operações externas (Flow, RunningHub, YouTube) permanecem opt-in manual, coerente com o
  modo `zero_quota` default da ADR-027; `--dry-run` obrigatório nos fluxos de mutação.
- Segredos só via ambiente/`.env` (nunca em `ToolResult.data`, logs ou docs).

---

## 3. Fatiamento (IMP-0036)

| Fatia | Escopo | Critério de aceite |
|---|---|---|
| **Fatia 1 — Contratos & Guia** | Este ADR, `docs/AI_AGENT_GUIDE.md`, `src/agent_surface/{__init__,contracts}.py`, testes de contrato e de verdade documental | Testes de contrato verdes; guia cita apenas caminhos existentes; ADR aprovado |
| **Fatia 2 — CLI de domínio** | CLI modular com subcomandos de domínio, `--format json`, `--dry-run`, exit codes; `run_pilot_pipeline.py` vira fachada compatível | `--help` funcional; envelopes JSON determinísticos; testes de compatibilidade |
| **Fatia 3 — MCP + segurança + registro** | MCP server `darkfactory` com `ToolSpec`/`ToolCatalog`/`ToolResult`; hardening do `google_flow_server.py`; registro nos 4 harnesses | Handshake JSON-RPC; `tools/list`; mutação bloqueada sem `allow_mutations`; testes de path traversal/timeout |
| **Fatia 4 — Wiring + paridade + docs** | Reachability audit do DarkFactory, registries sincronizados, paridade de hooks/commands e atualização do guia | Suíte completa verde; auditoria de wiring/reachability PASS |

Cada fatia segue `corp-pipeline` (TDD RED→GREEN, pre-flight, Gate 2 humano, branch própria,
nunca commit direto na `main`).

---

## 4. Segurança e Modelagem de Ameaças

| Ameaça | Vetor | Mitigação contratual |
|---|---|---|
| Mutação silenciosa | Agente chama tool que grava/move arquivos ou publica externamente | `SideEffect` obrigatório + `needs_mutation_opt_in` + `allow_mutations=True` (Fatias 2/3); `to_mcp_tool` expõe `annotations` |
| Path traversal | Parâmetros `source_dir`/`target_dir`/`output_dir` livres | Confinamento canônico ao workspace na camada de invocação (Fatia 3) + erro `not_allowed` |
| Retry storm | Agente repete erro determinístico | `ToolError` proíbe `retryable=True` em `invalid_input`/`not_allowed`/`not_found`/`conflict` |
| Saída não determinística | Ordem de chaves/lista variável quebrando agentes e CI | `to_envelope()` com ordem fixa; `ToolCatalog.names()`/`to_mcp_tools()` ordenados |
| Vazamento de segredos | Erros ecoando credenciais ou `.env` | Segredos só via ambiente; proibição de logar/dump em `ToolResult`; secret scanner no pre-flight |
| Módulo órfão | Tool implementada mas fora do catálogo/registro | Cadeia de 6 elos + reachability audit (Fatia 4) |
| Timeout/upstream lento | Flow/RunningHub/YouTube pendurados | Erro `timeout`/`upstream_error` retryable + timeouts explícitos (Fatia 3) |

---

## 5. Consequências

**Positivas**
- Agentes descobrem e operam a fábrica por contrato (JSON Schema, catálogo, envelopes),
  não por flags ad hoc.
- Base única para CLI e MCP (Fatias 2/3) sem duplicar validação.
- Segurança auditável: mutação exige opt-in e erros são classificados para retry.
- Documentação viva verificada por teste (caminhos citados precisam existir).

**Negativas / Trade-offs**
- Fatia 1 adiciona apenas contratos e docs; valor operacional pleno só chega nas Fatias 2–4.
- `ToolSpec.input_schema` é um `dict` (JSON Schema) — usado explicitamente como PROTOCOL
  envelope, ok para ADR-022; a validação de payloads de domínio continua nos DTOs Pydantic.
- O hardening do `google_flow_server.py` (Fatia 3) tornará mutações explícitas; clientes
  atuais precisarão passar `allow_mutations=True`.

**Neutras**
- Nenhuma migração de dados; alterações da Fatia 1 são aditivas e não alteram pipeline,
  dashboard nem testes existentes.

---

## 6. Rollback

- Fatia 1: reverter os arquivos aditivos
  (`git restore --source=HEAD -- docs/AI_AGENT_GUIDE.md docs/adr/ADR-028-agent-native-surface.md docs/plans/imp-0036-agent-native-surface-plan.md src/agent_surface tests/test_agent_surface_contracts.py tests/test_ai_agent_guide.py`).
- Fatias 2–4: cada uma entrega atrás de fachada/flags compatíveis (`--format`, `--dry-run`,
  `allow_mutations`) e pode ser revertida por slice sem afetar `run_pilot_pipeline.py` ou o
  dashboard.

---

## 7. Evidências (Fase 0–2)

- `sysinit --format markdown`: ambiente HEALTHY, MCP 27/27, ONNX NLI PASS (wake-up DEGRADED
  apenas por `state.md` citar branch `main`).
- `gate-advise ... --gate GATE_1 --ticket IMP-0036 --risk-level HIGH`: `CONFIRM`.
- `staff-brief` HIGH: timeouts, circuit breaker, least privilege MCP, confinamento de path.
- `dialectic ... --risk-level HIGH`: `VERIFIED`.
- Gate 1 humano: confirmado pelo usuário (`Confirmar Gate 1 e iniciar Fase 1`).
- Testes da Fatia 1: `tests/test_agent_surface_contracts.py` e `tests/test_ai_agent_guide.py`.
