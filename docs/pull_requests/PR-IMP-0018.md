# chore(IMP-0018): record swarm LLM executor resolution via OpenRouter config

> **Ticket/Issue**: `IMP-0018`
> **Type**: Governance / Configuration record
> **Target Branch**: `main`
> **Source Branch**: `chore/IMP-0018-swarm-llm-openrouter`

---

## 1. Business Context & Problem Statement

O swarm reportava `swarm_llm.active: true` mas `0 AGENT_EXECUTED / 2 STATIC_PROXY`. A investigação mostrou que o wiring funciona: o transporte `opencode` foi rate-limited (`ProviderRequestError: rate_limit:429`) e o protocolo IMP-0078 rotulou corretamente o fallback como `STATIC_PROXY`.

## 2. Technical Decisions & Trade-offs

1. **Provider HTTP via configuração** (decisão do usuário): `CORP_SWARM_PROVIDER=openrouter`, `CORP_SWARM_MODEL=openrouter/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`, `OPENROUTER_API_KEY` no `.env` (gitignored).
2. **Zero mudança de código**: `swarm_llm.py` já suportava os providers HTTP.
3. **Modelos free são instáveis** (429 intermitente): o fallback determinístico rotulado permanece o comportamento correto.

## 3. How to Test & Verification Commands

Chamada MCP `swarm_consensus` com `use_llm: true` e 2 papéis → observado `2 AGENT_EXECUTED / 0 STATIC_PROXY` com `model_ref=openrouter/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`.

## 4. Rollback & Disaster Recovery Plan

Remover as 3 linhas `CORP_SWARM_*`/`OPENROUTER_API_KEY` do `.env`; o swarm volta ao provider local com fallback rotulado.

## 5. Security & Compliance Checklist

- [x] **Zero Hardcoded Secrets**: a key vive apenas no `.env` gitignored.
- [x] **Branch Protection Compliance**: `chore/IMP-0018-swarm-llm-openrouter`.
- [x] **Backlog atualizado**: `IMP-0018` → `IMPLEMENTED` com causa raiz documentada.
