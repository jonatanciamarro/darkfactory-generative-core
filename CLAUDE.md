# DarkFactory — Claude Code Root Pointer

Este repositório opera sob o **Master Orchestrator Protocol**. Antes de qualquer ação, leia:

- `AGENTS.md` — protocolo do orquestrador, regras ALWAYS ON e matriz de roteamento.
- `PROJECT_CONTEXT.md` — contexto arquitetural e ADRs.
- `state.md` — estado vivo do pipeline, backlog e histórico de entregas.

## Wake-up obrigatório

Rode `/sysinit` (`.claude/commands/sysinit.md`) ao iniciar ou retomar uma sessão:
`venv\Scripts\corporate-engineer.exe sysinit --format markdown`

Não invente métricas: reporte o resultado real (`READY` | `REMEDIATED` | `DEGRADED`).

## Governança

- Nunca commitar ou dar push direto na `main`/`master`; use `feat/<ticket>-<slug>` ou `fix/<ticket>-<slug>`.
- Commits atômicos em Conventional Commits.
- Gate 1 antes de código de produção; Gate 2 antes da entrega.
