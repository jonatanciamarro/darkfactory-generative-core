# Corp-Pipeline Master Capability Registry (`capability-registry.md`)

> **Autonomous Capability Intelligence & Routing Registry**  
> *Authoritative mapping of Antigravity subagents, skills, workflows, CLI commands, and workspace MCP tools available in DarkFactory with `corporate-engineer`.*

---

## 1. Visão Geral da Arquitetura

O **Corp-Pipeline** opera como a camada permanente de orquestração e inteligência do projeto DarkFactory. Este registro centraliza a descoberta de recursos reais do ambiente, estabelece a matriz de roteamento inteligente e mapeia as interfaces operacionais do ecossistema.

```text
                               [REQUISIÇÃO DO USUÁRIO]
                                          │
                                          ▼
                      ┌───────────────────────────────────────┐
                      │    Corp-Pipeline Master Orchestrator  │
                      │  (Planejamento, Roteamento & Gates)   │
                      └──────────────────┬────────────────────┘
                                         │
        ┌────────────────────────────────┼────────────────────────────────┐
        ▼                                ▼                                ▼
┌──────────────┐                 ┌──────────────┐                 ┌──────────────┐
│  Subagentes  │                 │    Skills    │                 │  Workflows   │
│  Antigravity │                 │  Reutilizáveis│                │  Operacionais│
└───────┬──────┘                 └───────┬──────┘                 └───────┬──────┘
        │                                │                                │
        └────────────────────────────────┼────────────────────────────────┘
                                         ▼
                      ┌───────────────────────────────────────┐
                      │ CLI corporate-engineer & MCP Plugin   │
                      │ (.agents/plugins/corporate-engineer/) │
                      └──────────────────┬────────────────────┘
                                         │
                                         ▼
                             [Pre-Flight & Validação]
```

---

## 2. Matriz de Roteamento Inteligente

O orquestrador seleciona automaticamente a menor combinação efetiva de recursos para cada tarefa:

| Natureza da Tarefa | Recurso Primário | Recurso Secundário / Apoio | Validação Mandatória |
|---|---|---|---|
| **Wake-Up Multi-Harness (`/sysinit`)** | `UniversalSysInitEngine` ([sysinit.md](../workflows/sysinit.md)) | CLI `sysinit`, MCP `sysinit_probe`, `EnvironmentDoctor` | Probes reais (`state.md`/Git, `doctor`, ONNX NLI, handshake MCP, secret/wiring) |
| **Exploração Read-Only de Código** | Subagente nativo `research` | Tools MCP `ast_symbols`, `blast_radius`; CLI `index` | Evidências exatas com caminhos e símbolos verificados |
| **Consultoria Técnica & Gates (`o-que-voce-faria`)** | Persona `frontier-staff-advisor.md` | MCP `frontier_advise`, CLI `gate-advise`, skill `o-que-voce-faria` | Escada de Agência `0..4`, Pareto, falsificação e recomendação `CONFIRM`/`DENY` |
| **Mentoria & Defesa Staff (`staff-mentor`)** | `StaffMentorEngine` (`staff-tech-lead-mentor.md`) | Tool MCP `staff_brief`, CLI `staff-brief`, `professor-mode` | Analogia leiga, raio-X/macetes, defesa STAR + follow-ups em `MEDIUM`/`HIGH` |
| **Nova Feature Corporativa** | Skill `corp-pipeline` | Subagentes `research` / `self` / `swarm` com personas `.agents/agents/` | Gate 1 (ADR + Plano), TDD (`RED→GREEN`), Gate 2 |
| **Arquitetura & Contratos DTO** | Subagente `self` (`architect.md`) | Skills `grill-v2`, `plan-v2`, `api-design`; MCP `dialectic` (`MEDIUM`/`HIGH`) | ADR em `docs/adr/`, `_FrozenDTO` Pydantic v2 e Chaos Matrix |
| **Implementação & Testes TDD** | Subagente `self` (`tdd-guide.md`) | Skills `tdd-workflow`, `python-testing`; MCP `surgical_tests_plan` | Teste `RED` inicial, `GREEN`, cobertura `>=80%` |
| **Revisão de Código & Padrões** | Subagente `self` (`code-reviewer.md`, `python-reviewer.md`) | MCP `eval_scorecard`; skill `python-patterns` | `pytest`, `secret_scanner.py`, `eval src` |
| **Auditoria de Segurança & OWASP** | Subagente `self` (`security-reviewer.md`) | MCP `secret_scan`; `.agents/skills/corp-pipeline/scripts/secret_scanner.py` | 0 segredos expostos, confinamento de caminho, `shell=False` |
| **Indexação AST & Blast Radius** | MCP `ast_symbols`, `blast_radius` | CLI `index`, `blast-radius`; `rag-pipeline-reviewer.md` | Integridade de grafos e testes afetados |
| **Correção Rápida de Build/Testes** | Subagente `self` (`build-error-resolver.md`) | Workflow `build-fix.md`; `test-surgical` | Máximo 3 iterações cirúrgicas |
| **Refatoração Segura** | Subagente `self` (`refactor-cleaner.md`) | Workflow `orch-refine-code.md` | Preservação comportamental com suíte verde |
| **Ferramentas MCP do Workspace** | Plugin `.agents/plugins/corporate-engineer/` | CLI `mcp serve`, `mcp ping`, `mcp list-tools`, `mcp hub-list` | Handshake JSON-RPC 2.0 `stdio`, `allow_mutations=False` |
| **Pre-Flight & Auditoria** | Workflow `preflight.md` | CLI `audit`, `secret_scanner.py`, `scripts/audit_codebase_freshness.py` | 0 erros e zero vazamentos |

---

## 3. Classificação de Status Operacional

- `AVAILABLE`: Testado e pronto para execução imediata no ambiente atual.
- `AVAILABLE_WITH_RESTRICTIONS`: Operacional com dependências ou limitações documentadas.
- `PERSONA_TEMPLATE`: Arquivo de instruções de papel em `.agents/agents/*.md` (requer `self`/`swarm`/`define_subagent`).
- `REQUIRES_AUTHENTICATION`: Necessita de tokens de autenticação ou chaves de API.
- `REQUIRES_APPROVAL`: Operação sensível que requer confirmação explícita do usuário (ex.: push, PR, mutações).
- `UNAVAILABLE`: Não suportado ou com dependência faltante no host.
- `DEPRECATED`: Mantido temporariamente para compatibilidade, com substituto designado.

---

## 4. Sub-Registros Especializados

1. [Subagentes Nativos e Personas](./agent-registry.md) (`agent-registry.md`)
2. [Skills e Conhecimento Reutilizável](./skills-registry.md) (`skills-registry.md`)
3. [Workflows e Pipelines](./workflow-registry.md) (`workflow-registry.md`)
4. [Ferramentas Nativas e CLI](./tool-registry.md) (`tool-registry.md`)
5. [Integrações, MCPs e Plugins](./integration-registry.md) (`integration-registry.md`)
6. [Backlog Contínuo de Melhorias](./improvement-backlog.md) (`improvement-backlog.md`)

---

## 5. Diretriz de Não-Suposição

O orquestrador **NUNCA** deve inventar nomes de ferramentas, arquivos de configuração ou status de execução. Toda capacidade deve ser descoberta, verificada e executada de acordo com as fronteiras reais do ambiente DarkFactory.
