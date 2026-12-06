# Registro de Workflows Operacionais (`workflow-registry.md`)

> **Catálogo de Workflows Determinísticos do Workspace**  
> *Mapeamento dos workflows operacionais disponíveis em `.agents/workflows/` integrados ao `corporate-engineer` e ao DarkFactory.*

---

## 1. Workflows de Governança, Qualidade & Pre-Flight

| Workflow | Slash Command | Finalidade | Portões / Ferramentas Reais | Arquivo de Definição |
|---|---|---|---|---|
| `sysinit` | `/sysinit` | Wake-up universal multi-harness: reconcilia `state.md`/Git, `EnvironmentDoctor`, ONNX NLI, handshake MCP e fast gate. | CLI `sysinit`, MCP `sysinit_probe`. | [.agents/workflows/sysinit.md](../workflows/sysinit.md) |
| `preflight` | `/preflight` | Auditoria completa de pre-flight local: Ruff, Mypy, Pytest e Secret Scanner. | `venv\Scripts\python.exe` + `secret_scanner.py`. | [.agents/workflows/preflight.md](../workflows/preflight.md) |
| `quality-gate` | `/quality-gate` | Auditoria estática, scorecard AST e conformidade corporativa. | CLI `audit`, `eval`, MCP `eval_scorecard` & hooks `run_hook.py`. | [.agents/workflows/quality-gate.md](../workflows/quality-gate.md) |
| `security-scan` | `/security-scan` | Auditoria de segredos, injeção de comandos, path traversal e MCP least privilege. | `secret_scanner.py`, MCP `secret_scan` & `security-reviewer.md`. | [.agents/workflows/security-scan.md](../workflows/security-scan.md) |
| `test-coverage` | `/test-coverage` | Análise e relatório de cobertura de código (`pytest --cov=src`). | Cobertura global com Pytest. | [.agents/workflows/test-coverage.md](../workflows/test-coverage.md) |

---

## 2. Workflows de Ciclo de Vida e Entrega de Software

| Workflow | Finalidade | Sequência Operacional | Arquivo de Definição |
|---|---|---|---|
| `corp-pipeline` | Pipeline corporativo de ponta a ponta (Fases 0–6 + 1.5–1.7). | `state.md` → `grill-v2`/`plan-v2` → `dialectic` → Gate 1 → TDD `RED→GREEN` → Pre-Flight → Gate 2 (PR) → `state.md`. | [.agents/workflows/corp-pipeline.md](../workflows/corp-pipeline.md) |
| `feature-dev` | Desenvolvimento ponta a ponta de novas funcionalidades corporativas. | Requisitos → Gate 1 (ADR/Plano) → TDD RED → Implementação GREEN → Pre-Flight → Gate 2 (PR). | [.agents/workflows/feature-dev.md](../workflows/feature-dev.md) |
| `orch-add-feature` | Orquestração multi-agente para novas features. | Delegação estruturada com isolamento de contexto e checkpoints. | [.agents/workflows/orch-add-feature.md](../workflows/orch-add-feature.md) |
| `orch-fix-defect` | Correção determinística de defeitos e bugs reportados. | Reprodução obrigatória em teste falho (`RED→GREEN`). | [.agents/workflows/orch-fix-defect.md](../workflows/orch-fix-defect.md) |
| `orch-refine-code` | Refatoração arquitetural com garantia de não-regressão. | Testes verdes antes da refatoração → alteração estrutural → testes verdes mantidos. | [.agents/workflows/orch-refine-code.md](../workflows/orch-refine-code.md) |
| `build-fix` | Recuperação cirúrgica e autocorreção de falhas de build/lint/testes. | Diagnóstico de traceback → isolamento → máximo de 3 tentativas cirúrgicas. | [.agents/workflows/build-fix.md](../workflows/build-fix.md) |
| `checkpoint` | Gerenciamento de checkpoints FSM e snapshots Git / `state.md`. | CLI `dag --checkpoints`, `run --dry-run`. | [.agents/workflows/checkpoint.md](../workflows/checkpoint.md) |

---

## 3. Workflows de Planejamento, Revisão e Documentação

| Workflow | Slash Command | Finalidade | Arquivo de Definição |
|---|---|---|---|
| `plan` / `plan-v2` | `/plan`, `/plan-v2` | Planejamento técnico com Blast-Radius, DAG, STRIDE e contratos DTO. | [.agents/workflows/plan-v2.md](../workflows/plan-v2.md) |
| `grill-v2` | `/grill-v2` | Entrevista Socrática em 4 quadrantes + geração de ADR. | [.agents/workflows/grill-v2.md](../workflows/grill-v2.md) |
| `orch-v2` | `/orch-v2` | Roteamento multivetorial autônomo do DarkFactory. | [.agents/workflows/orch-v2.md](../workflows/orch-v2.md) |
| `review` | `/review` | Revisão sênior local ou de PR usando CLI/MCP, `AGENTS.md` e `docs/adr/`. | [.agents/workflows/review.md](../workflows/review.md) |
| `python-review` | `/python-review` | Revisão técnica especializada em Python 3.11/3.12+, tipos estritos e PEP 8. | [.agents/workflows/python-review.md](../workflows/python-review.md) |
| `refactor-clean` | `/refactor-clean` | Higienização de imports, remoção de dead code e alinhamento com PEP 8. | [.agents/workflows/refactor-clean.md](../workflows/refactor-clean.md) |
| `update-docs` | `/update-docs` | Sincronização perene de documentação técnica, ADRs e histórico de decisões. | [.agents/workflows/update-docs.md](../workflows/update-docs.md) |
| `ecc-guide` | `/ecc-guide` | Guia operacional interativo da superfície real do repositório (`AGENTS.md`, `.agents/`). | [.agents/workflows/ecc-guide.md](../workflows/ecc-guide.md) |

---

## 4. Invariantes de Execução

1. **Nunca executar workflows cegamente**: O orquestrador deve checar os pré-requisitos e dependências reais antes de disparar um workflow.
2. **Respeitar os Gates Humanos**: Workflows com confirmação explícita (Gate 1 e Gate 2) jamais devem prosseguir sem autorização do usuário.
