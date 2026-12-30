---
name: corp-pipeline
description: Esteira corporativa completa (Fase 0 -> Gate 2) com sysinit obrigatório, grill-v2/plan-v2, dialético 1.5-1.7, TDD shift-left, pre-flight e PR.
---

# Corporate Pipeline (`/corp-pipeline`) — Fase 0 → Gate 2

Este workflow é o ponto de entrada canônico. **Nunca pule a Fase 0.** Gates 1 e 2 exigem confirmação humana explícita (`proceed`/`sim` ou `não`).

## Uso
```powershell
/corp-pipeline <TICKET-ID> <descricao curta da demanda>
```

## Fase 0 — Context Init (OBRIGATÓRIA, PRIMEIRO)
1. Ler `state.md` (estado vivo, pendências, branch ativa).
2. Executar o wake-up real:
   ```powershell
   venv\Scripts\corporate-engineer.exe sysinit --format markdown
   ```
3. Se `DEGRADED`/falha crítica: remediar antes de avançar. Só seguir com `READY`/`REMEDIATED` ou bloqueio explícito registrado.
4. Confirmar git limpo e branch atual (`git status --short --branch`).

## Fase 1 — Discovery + Contratos + Escopo
1.1 **Discovery/Routing**: consultar `.agents/orchestration/capability-registry.md`, `workflow-registry.md`, `ast_symbols`/`blast_radius` conforme necessário; escolher menor conjunto efetivo de skills/agentes.

1.2 **Grill-v2 (ADR/Socratic)** — gerar contrato de decisão:
```powershell
venv\Scripts\python.exe .agents/skills/grill-v2/scripts/grill_analyzer.py `
  --demand "<TICKET>: <descricao>" --adr-number <NNN> --slug <slug> `
  --out docs/adr/ADR-<NNN>-<slug>.md
```
Revisar/ajustar o ADR com decisões reais antes do Gate 1.

1.3 **Plan-v2 (DAG/Blast Radius/TDD seeds)**:
```powershell
venv\Scripts\python.exe .agents/skills/plan-v2/scripts/plan_engine.py `
  --slug <ticket-slug> --target-files <a,b,c> `
  --out docs/plans/<ticket-slug>-plan.md
```

## Fase 1.5–1.7 — Dialético adversarial (MEDIUM/HIGH; completo no grafo)
```powershell
venv\Scripts\corporate-engineer.exe dialectic --task "<escopo validado>" --risk-level MEDIUM
```
Se aplicável, usar `--evidence-from-git` / `--target-file` / `--force-attack` conforme o caso.

## 🔴 Gate 1 (humano) — antes de qualquer código de produção
Apresentar: ADR, plano/DAG, blast radius, veredito dialético/Chaos Matrix, riscos, DTOs/contratos.
Comandos de parecer (obrigatórios quando exigidos pelo protocolo):
```powershell
venv\Scripts\corporate-engineer.exe gate-advise "<tópico>|" --gate GATE_1 --ticket <TICKET> --risk-level MEDIUM
venv\Scripts\corporate-engineer.exe staff-brief "<tema>"
```
**PARE.** Só avance com `proceed`/`sim` explícito.

## Fase 2 — Shift-Left TDD (RED)
- Criar branch convencional antes de editar: `git checkout -b feat/<ticket>-<slug>` (ou `fix/...`).
- Detectar stack:
  ```powershell
  venv\Scripts\python.exe .agents/skills/corp-pipeline/scripts/stack_detector.py
  ```
- Escrever testes de contrato (incluindo cenários de Chaos/edge cases da Fase 1.7).
- Rodar teste alvo e confirmar **RED** pelo motivo esperado.

## Fase 3 — Implementação cirúrgica (GREEN)
- Implementar o mínimo para GREEN.
- Auto-recuperação cirúrgica: máx. 3 tentativas; se falhar, parar e reportar diagnóstico.

## Fase 4 — Pre-Flight / Auditoria local
Executar (conforme stack):
```powershell
venv\Scripts\python.exe -m ruff check .
venv\Scripts\python.exe -m mypy .
venv\Scripts\python.exe .agents/skills/corp-pipeline/scripts/secret_scanner.py .
venv\Scripts\python.exe -m pytest -q
```
Opcional/complementar: `venv\Scripts\corporate-engineer.exe audit` e `eval src`.

## 🔴 Gate 2 (humano) — entrega
Apresentar diff, evidências (pytest/ruff/mypy/secret scan/audit), risco residual, plano de rollback.
```powershell
venv\Scripts\corporate-engineer.exe gate-advise "<tópico>|" --gate GATE_2 --ticket <TICKET> --risk-level MEDIUM --audit-passed
venv\Scripts\corporate-engineer.exe staff-brief "<tema>"
```
**PARE.** Só avance com `proceed`/`sim` explícito.

## Fase 5 — Entrega (nunca na main)
```powershell
venv\Scripts\python.exe .agents/skills/corp-pipeline/scripts/pr_automator.py `
  --ticket-id "<TICKET>" --slug "<slug>" `
  --title "<conventional commit title>" `
  --body-file "docs/pull_requests/PR-<TICKET>.md"
```
O PR deve apontar para `main` a partir da feature branch; nunca push direto na `main`.

## Fase 6 — Turnover / melhoria contínua
- Atualizar `state.md` (métricas, entregas, próximos passos, histórico, `Branch Ativa`).
- Registrar melhorias em `.agents/orchestration/improvement-backlog.md` apenas com consentimento (`SAVED_NOT_APPROVED` por padrão).