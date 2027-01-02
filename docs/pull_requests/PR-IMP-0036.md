# feat(agent-surface): ADR-028 contracts and AI agent guide (IMP-0036 Fatia 1)

> **Ticket/Issue**: `IMP-0036`
> **ADR**: `docs/adr/ADR-028-agent-native-surface.md`
> **Type**: Feature — Agent-Native Surface (Fatia 1 de 4: Contratos & Guia)
> **Target Branch**: `main`
> **Source Branch**: `feat/IMP-0036-agent-native-surface`

---

## 1. Business Context & Problem Statement

O DarkFactory já possui uma esteira completa de produção (pipeline de 11+ steps, Dashboard
FastAPI `:8502`, MCP Google Flow, suíte pytest extensa), mas a superfície para agentes de IA
(OpenCode, Codex, Antigravity, Claude Code) era fraca:

1. Não existia guia próprio do domínio (`docs/AI_AGENT_GUIDE.md`); o único guia era o do repo
   irmão `corporate-engineer`.
2. Não havia contrato comum de tool (envelope/erro/catálogo) para CLI e MCP.
3. O único MCP de domínio (`src/mcp/google_flow_server.py`, 5 tools) não estava registrado em
   nenhum harness e expunha mutações sem `allow_mutations`, confinamento de path ou timeouts.
4. CLI monolítica (`run_pilot_pipeline.py`) sem `--format json`; registries com drift; paridade
   multi-harness incompleta.

A Fatia 1 entrega a base contratual e documental, **sem alterar nenhum código de produção
existente** (mudanças 100% aditivas + `state.md`).

---

## 2. Technical Decisions & Trade-offs

1. **Contratos Pydantic v2 imutáveis** em `src/agent_surface/contracts.py`:
   - `ToolSpec` (frozen, extra-forbid, nome snake_case, `input_schema` JSON Schema object),
     `ToolCatalog` (sem duplicatas, ordenação determinística), `ToolResult`/`ToolError`
     (envelope `schema_version=1.0`, invariantes de sucesso/falha).
   - `SideEffect` (`read_only`/`local_write`/`external_action`) e
     `ToolErrorCode`; códigos determinísticos não podem ser `retryable=True`.
   - `ToolSpec.from_model()` deriva JSON Schema de DTO Pydantic; `to_mcp_tool()` gera
     `tools/list` com annotations MCP (`readOnlyHint`, `destructiveHint`, `openWorldHint`).
2. **Guia verificado por teste**: `tests/test_ai_agent_guide.py` garante seções obrigatórias e
   que todo caminho de repositório citado em inline code existe no disco (anti-doc-fantasma).
3. **Plano curado**: o DAG bruto do `plan-v2` veio poluído com `.venv`/caches; o plano versionado
   foi manualmente curado para escopo real e 4 fatias.
4. **Segurança fail-closed como contrato**: mutação só com `allow_mutations=True` (Fatias 2/3),
   paths confinados ao workspace e erros classificados para retry.
5. **Escopo deliberado**: CLI de domínio (F2), MCP `darkfactory` + hardening do Google Flow +
   registro nos harnesses (F3) e wiring/reachability + paridade (F4) ficam em PRs próprios.

---

## 3. Files Changed

| Arquivo | Papel |
|---|---|
| `docs/AI_AGENT_GUIDE.md` | Guia canônico do DarkFactory para agentes |
| `docs/adr/ADR-028-agent-native-surface.md` | Decisão arquitetural aceita |
| `docs/plans/imp-0036-agent-native-surface-plan.md` | Plano DAG curado (F1–F4) |
| `src/agent_surface/__init__.py` | Export público (`__all__`) |
| `src/agent_surface/contracts.py` | Contratos de tool |
| `tests/test_agent_surface_contracts.py` | 46 testes de contrato/caos |
| `tests/test_ai_agent_guide.py` | 7 testes de verdade documental/ADR |
| `state.md` | Branch ativa + status IMP-0036 |

---

## 4. How to Test & Verification Commands

```powershell
# Testes novos (53)
venv\Scripts\python.exe -m pytest tests/test_agent_surface_contracts.py tests/test_ai_agent_guide.py -q

# Regressão global
venv\Scripts\python.exe -m pytest -q
# Resultado: 884 passed, 2 skipped (424s)

# Qualidade dos arquivos novos
venv\Scripts\python.exe -m ruff check src\agent_surface tests\test_agent_surface_contracts.py tests\test_ai_agent_guide.py
venv\Scripts\python.exe -m mypy src\agent_surface

# Segurança / governança
venv\Scripts\python.exe .agents\skills\corp-pipeline\scripts\secret_scanner.py .
venv\Scripts\corporate-engineer.exe audit
```

Evidências do processo: Fase 0 (`sysinit`, `prompt refine`, `gate-advise GATE_1=CONFIRM`),
dialético HIGH (`VERIFIED`), Gate 1 humano confirmado, TDD RED→GREEN, `gate-advise GATE_2=CONFIRM`.

**Débito pré-existente na `main` (não introduzido por este PR)**: 2 achados ruff BLE001 em
`src/generate_motion_assets.py:1046,1054` e 1 erro mypy em
`src/video/color_psychology.py:383`. Arquivos não tocados neste PR; sugerir ticket de remediação.

---

## 5. Rollback & Disaster Recovery

Mudanças 100% aditivas. Rollback:

```powershell
git revert <merge-commit>
# ou, antes do merge:
git checkout main
git branch -D feat/IMP-0036-agent-native-surface
```

Nenhuma migração de dados, nenhuma alteração em pipeline/dashboard/MCP existente.

---

## 6. Security & Compliance Checklist

- [x] Zero segredos (secret scanner PASS).
- [x] Branch feature (sem commit/push direto na `main`); pre-commit e pre-push hooks verdes.
- [x] Contratos fail-closed: mutação exige opt-in; erros determinísticos não retryable.
- [x] TDD RED observado antes do GREEN; 53 testes novos; suíte global verde.
- [x] Gate 1 e Gate 2 humanos respeitados.
- [x] Escopo limpo: artefatos de outra sessão (`ADR-029`/`IMP-0037`) e `data/` não incluídos.

---

## 7. Out of Scope (próximas fatias)

- **F2**: CLI de domínio modular (`--format json`, `--dry-run`, exit codes; fachada no `run_pilot_pipeline.py`).
- **F3**: MCP server `darkfactory`, hardening do `google_flow_server.py` (`allow_mutations`,
  confinamento de path, timeouts) e registro em `.mcp.json`/OpenCode/Codex/Claude.
- **F4**: auditoria de reachability/wiring do domínio, registries sincronizados e paridade de hooks/commands.
