# Registro de Skills do Ecossistema (`skills-registry.md`)

> **Catálogo de Conhecimento e Procedimentos Reutilizáveis**  
> *Mapeamento das skills corporativas `corp-pipeline` + skills especializadas do DarkFactory instaladas em `.agents/skills/`.*

---

## 1. Skills Corporativas & Engenharia (`corp-pipeline` / `corporate-engineer`)

| Skill | Status | Finalidade Operacional | Gatilho / Invocação | Localização |
|---|---|---|---|---|
| `corp-pipeline` | `AVAILABLE` | Pipeline corporativo completo (Fases 0–6 + Dialectic 1.5–1.7 + Gates 1 e 2 + `pr_automator.py`). | `/corp-pipeline` | [.agents/skills/corp-pipeline](../skills/corp-pipeline/SKILL.md) |
| `o-que-voce-faria` | `AVAILABLE` | Decisão arquitetural Staff+ × PhD em IA de fronteira (Escada de Agência 0–4, Pareto, falsificação, eval-first). | Gates 1 e 2 (`frontier-staff-advisor`) | [.agents/skills/o-que-voce-faria](../skills/o-que-voce-faria/SKILL.md) |
| `staff-mentor` | `AVAILABLE` | Mentoria adaptativa Senior/Staff (analogia leiga, raio-X/macetes, defesa STAR + Banca Simulada). | `PreInvocation` / Gates 1–2 | [.agents/skills/staff-mentor](../skills/staff-mentor/SKILL.md) |
| `grill-v2` | `AVAILABLE` | Entrevista investigativa Socrática em 4 quadrantes para geração de ADRs e sementes TDD. | `/grill-v2` | [.agents/skills/grill-v2](../skills/grill-v2/SKILL.md) |
| `plan-v2` | `AVAILABLE` | Planejamento técnico corporativo com Blast-Radius, grafo DAG e contratos DTO tipados. | `/plan-v2` | [.agents/skills/plan-v2](../skills/plan-v2/SKILL.md) |
| `orchestrator-v2` | `AVAILABLE` | Orquestrador autônomo multivetorial em 7 domínios DarkFactory com matriz de fallbacks. | `/orch-v2` | [.agents/skills/orchestrator-v2](../skills/orchestrator-v2/SKILL.md) |
| `python-patterns` | `AVAILABLE` | Padrões idiomáticos de Python 3.10+, tipagem rigorosa, PEP 8 e arquitetura limpa. | Contexto Python | [.agents/skills/python-patterns](../skills/python-patterns/SKILL.md) |
| `python-testing` | `AVAILABLE` | Estratégias de teste com Pytest, fixtures, mocks, parametrização e cobertura. | Contexto de Testes | [.agents/skills/python-testing](../skills/python-testing/SKILL.md) |
| `tdd-workflow` | `AVAILABLE` | Metodologia rigorosa Test-Driven Development (Red-Green-Refactor) com 80%+ cobertura. | `/tdd` | [.agents/skills/tdd-workflow](../skills/tdd-workflow/SKILL.md) |
| `security-scan` | `AVAILABLE` | Auditoria operacional de segredos e segurança alinhada ao workflow `security-scan.md`. | `/security-scan` | [.agents/skills/security-scan](../skills/security-scan/SKILL.md) |
| `api-design` | `AVAILABLE` | Padrões de design de APIs RESTful, contratos DTO e tratamento padronizado de erros. | Design de Interfaces | [.agents/skills/api-design](../skills/api-design/SKILL.md) |
| `mcp-server-patterns` | `AVAILABLE` | Padrões para clientes e servidores MCP: stdio, SSE, schemas de ferramentas e validação. | Módulo MCP | [.agents/skills/mcp-server-patterns](../skills/mcp-server-patterns/SKILL.md) |
| `agentic-engineering` | `AVAILABLE` | Engenharia orientada a agentes com decomposição de tarefas e execução orientada a evals. | Orquestração | [.agents/skills/agentic-engineering](../skills/agentic-engineering/SKILL.md) |
| `conventional-commit-review` | `AVAILABLE` | Auditoria de diffs para redação de commits semânticos no padrão Conventional Commits. | Pré-commit | [.agents/skills/conventional-commit-review](../skills/conventional-commit-review/SKILL.md) |
| `verification-loop` | `AVAILABLE` | Ciclo contínuo de verificação pós-implementação com checagem estática e dinâmica. | Pós-implementação | [.agents/skills/verification-loop](../skills/verification-loop/SKILL.md) |
| `agent-sort` | `AVAILABLE` | Auditoria e perfilamento de repositório para distribuição de skills DAILY vs LIBRARY. | `/agent-sort` | [.agents/skills/agent-sort](../skills/agent-sort/SKILL.md) |
| `ecc-guide` | `AVAILABLE` | Guia canônico do ecossistema ECC consultando a superfície real do repositório. | Workflow `ecc-guide` | [.agents/skills/ecc-guide](../skills/ecc-guide/SKILL.md) |
| `orch-add-feature` | `AVAILABLE` | Orquestração ponta a ponta de nova funcionalidade via agentes especializados. | Workflow `orch-add-feature` | [.agents/skills/orch-add-feature](../skills/orch-add-feature/SKILL.md) |
| `orch-change-feature` | `AVAILABLE` | Alteração de comportamento existente com atualização prévia de especificações e testes. | Orquestração | [.agents/skills/orch-change-feature](../skills/orch-change-feature/SKILL.md) |
| `orch-fix-defect` | `AVAILABLE` | Correção de defeitos com reprodução em teste regressivo falhando (`RED→GREEN`). | Workflow `orch-fix-defect` | [.agents/skills/orch-fix-defect](../skills/orch-fix-defect/SKILL.md) |
| `orch-refine-code` | `AVAILABLE` | Refatoração preservando comportamento sob suíte verde contínua. | Workflow `orch-refine-code` | [.agents/skills/orch-refine-code](../skills/orch-refine-code/SKILL.md) |
| `content-hash-cache-pattern` | `AVAILABLE` | Padrão de cache incremental baseado em hash SHA-256 utilizado pelo `CachedASTCodebaseIndexer`. | Módulo RAG/AST | [.agents/skills/content-hash-cache-pattern](../skills/content-hash-cache-pattern/SKILL.md) |

---

## 2. Skills Específicas de Produção DarkFactory

- `darkfactory-pipeline`, `darkfactory-nolan`, `darkfactory-review`, `darkfactory-status`, `darkfactory-deploy`
- `nolan-dark-history-director`, `codebase-freshness-sentinel`, `what-would-you-do`, `professor-mode`
- **Síntese de Vídeo Generativo & Motion Design**:
  - `gemini-4-argon-motion-design` (Swiss-Telemetry Kinetic Manifesto)
  - `lanshu-create-ai-presenter-video` (Apresentadores digitais e timing master)
  - `cinetic` (Motion films e animações cinematográficas HyperFrames/GSAP)
  - `openmotion` (Suíte `openmotion`, `openmotion-design`, `openmotion-director`, `openmotion-media`, `openmotion-production`, `openmotion-recreate`, `openmotion-template-to-video`, `openmotion-video-to-template`)

---

## 3. Diretriz de Progressive Disclosure

O Corp-Pipeline Orchestrator consulta o catálogo de skills conforme o domínio da tarefa, garantindo economia de tokens de contexto e precisão técnica cirúrgica.

### Integração IMP-0036 / ADR-028 (F1–F3)

A partir da F1, a superfície agent-native introduz contratos imutáveis (`ToolSpec`/`ToolResult`/`ToolError`) e a CLI `src/darkfactory_cli/` com registry executável. A F3 estende isso a dois MCP servers stdio (`darkfactory-agent-surface` e `darkfactory-google-flow`), ambos registrados nos 4 harnesses (OpenCode, Claude Code, Codex, .agents/mcp_config.json). A cadeia de 6 elos agora se completa:

1. **Contrato Pydantic v2** — `src/agent_surface/contracts.py` (ToolSpec, ToolResult, ToolError, ToolCatalog, side_effects imutáveis, schema v1.0).
2. **Export em `__all__`** — `src/agent_surface/__init__.py`.
3. **Subcomando/registro na CLI ou tool MCP** — CLI `src/darkfactory_cli/` (system_doctor, pipeline_steps, pipeline_run, qa_editorial) + MCP servers.
4. **Registro no catálogo/registry** — `.agents/orchestration/tool-registry.md` atualizado com entries agent-native; `CommandRegistry` compartilhado entre CLI e MCP.
5. **Cobertura no wiring/reachability audit** — auditoria do domínio (checklist F4).
6. **Disparo vivo** — hooks `.agents/hooks.json` já referenciam tools via registry; os servidores MCP são acessíveis por todos os harnesses.

As Fatias 2–4 seguem `corp-pipeline` (TDD RED→GREEN, pre-flight, Gate 2 humano, branch própria, nunca commit direto na `main`).
