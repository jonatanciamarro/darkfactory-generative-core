## 📋 Identificação da Demanda
- **Ticket / Issue**: `DF-CORP-02`
- **Tipo**: `feat`
- **Módulo Afetado**: `requirements.txt`, `.agents/`, `AGENTS.md`, `GEMINI.md`, `.gitignore`, `state.md`, `tests/test_corporate_engineer_integration.py`
- **Classificação de Risco**: `[ ] Baixo` | `[x] Médio` | `[ ] Alto` | `[ ] Crítico`

---

## 🎯 Resumo da Mudança
> Atualização completa da integração do framework `corporate-engineer` dentro do DarkFactory até a versão `cc891bf` (pós-PR #60 `IMP-0057`), com adaptação explícita para o `venv` do DarkFactory e preservação integral das regras ALWAYS ON, backlog (`IMP-0016`) e hooks locais de proteção de branch.

- **Instalação & Dependências**: Correção de `requirements.txt` (`-e "../corporate engineer"` em substituição ao caminho quebrado `../../Nova pasta/corporate-engineer`) e instalação editável de `corporate-engineer==0.1.0` no `venv`.
- **Plugin MCP do Workspace**: Adição de `.agents/plugins/corporate-engineer/` (`plugin.json`, `mcp_config.json`, `launch_mcp.mjs`, `launch_mcp.py`, `assets/logo.svg`) com resolução de `venv` e `.venv`.
- **Lifecycle Hooks**: Sincronização de `.agents/orchestration/hooks/` (`run_hook.py`, `session_start.py`, `proactive_advisor.py`, `pre_tool_security_guard.py`, `post_tool_auto_healer.py`, `session_turnover_gate.py`, `pr_link_generator.py`) e `.agents/hooks.json` priorizando `..\venv\Scripts\python.exe` e preservando `session-welcome`, `auto-error-recovery`, `keep-alive` e os `.git/hooks/` de proteção de branch do DarkFactory.
- **Ecossistema `.agents/` & Documentação**: Atualização de `.agents/skills/corp-pipeline/`, adição das skills (`o-que-voce-faria`, `staff-mentor`, `security-scan`, `conventional-commit-review`, `content-hash-cache-pattern`, `agentic-engineering`, `orch-*`), personas (`frontier-staff-advisor.md`, `staff-tech-lead-mentor.md`, `python-reviewer.md`, `rag-pipeline-reviewer.md`), workflows (`sysinit.md`, `preflight.md`, `review.md`), regras, registries (sem links absolutos externos), `AGENTS.md`, `GEMINI.md`, `.gitignore` (`.cache/`) e `state.md`.

---

## 📐 Contratos e DTOs (Fase 1)
- [x] Contratos de integração validados via Shift-Left TDD (`tests/test_corporate_engineer_integration.py`)
- Preservação de `StackDetector`, `BranchPolicyValidator` e `CorporatePRGenerator` em `.agents/skills/corp-pipeline/scripts/stack_detector.py` (consumidos por `tests/test_corp_pipeline.py`) junto à nova função `detect_stack()`.

---

## 🧪 Evidências de Teste (Fases 2 & 3 - Shift-Left TDD)
- [x] **Certificação RED**: `tests/test_corporate_engineer_integration.py` falhou 6/6 antes da atualização.
- [x] **Certificação GREEN**: Implementação e sincronização aprovadas com 6/6 PASS.
- **Comando de Teste**: `venv\Scripts\python.exe -m pytest tests/test_corporate_engineer_integration.py tests/test_corp_pipeline.py tests/test_pipeline_connectivity.py tests/test_codebase_freshness.py -v`
- **Resultado da Execução**:
```text
28 passed in 4.91s
```
*(Nota sobre suíte global da `main`: `458 passed, 1 skipped`, com 4 falhas e 2 erros de coleta pré-existentes por ausência de `scipy` no `venv` para `src/video/foley_ir_convolver.py`.)*

---

## 🛡️ Pre-Flight Gate & Auditoria Local (Fase 4)
- [x] **Freshness Sentinel**: `venv\Scripts\python.exe scripts/audit_codebase_freshness.py` (`100% CLEAN & SYNCHRONIZED`)
- [x] **EDD Scorecard**: `venv\Scripts\corporate-engineer.exe eval src` (`84.7 / 100.0 [Grade: B, PASS]`)
- [x] **Secret Scan**: `venv\Scripts\python.exe .agents/skills/corp-pipeline/scripts/secret_scanner.py` em `src/`, `tests/` e `.agents/` (`0 vazamentos`; `.env` local permanece fora do Git via `.gitignore`)
- [x] **MCP Stdio Handshake**: `sysinit` validou `20/20` tools via `.agents/plugins/corporate-engineer/launch_mcp.mjs`

---

## 🔄 Plano de Rollback & Contingência
- **Procedimento de reversão**: `git revert <COMMIT_HASH>` ou retornar para `main` (`550e58a`).
- **Impacto em banco / migrações**: `[x] N/A`
- **Métricas a monitorar**: Disparo dos hooks em `.agents/hooks.json`, handshake MCP e execução de `tests/test_corporate_engineer_integration.py`.
