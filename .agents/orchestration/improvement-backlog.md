# Backlog Contínuo de Melhorias — DarkFactory & Corporate Pipeline (`improvement-backlog.md`)

> **Repositório Persistente de Oportunidades de Evolução do DarkFactory e do Framework**  
> *Governança estrita: Descoberta → Recomendação via `[CORP-PIPELINE / IMPROVEMENT DETECTED]` → Salvamento com Aprovação do Usuário → Implementação.*

---

## 1. Protocolo de Governança do Backlog

Este catálogo preserva ideias e melhorias identificadas pelo **Corp-Pipeline Master Orchestrator** para o projeto **DarkFactory**, garantindo que nenhuma oportunidade valiosa de otimização da esteira cinematográfica ou de governança seja perdida ou implementada sem aprovação prévia.

### Estados do Ciclo de Vida:
- `PROPOSED`: Descoberta inicial pela inteligência do orquestrador; aguardando apreciação do usuário.
- `SAVED_NOT_APPROVED`: Usuário aprovou o salvamento para backlog, mas ainda não autorizou a implementação.
- `APPROVED`: Usuário autorizou formalmente o início do desenvolvimento.
- `IN_PROGRESS`: Em desenvolvimento ativo seguindo o Corp-Pipeline (Fase 1 a 5).
- `IMPLEMENTED`: Código implementado e pre-flight aprovado com testes verdes.
- `VERIFIED`: Validado formalmente em produção ou mergeado no branch principal.
- `REJECTED`: Analisado e descartado com justificativa documentada.
- `DEFERRED`: Postergado para milestones futuras.
- `SUPERSEDED`: Substituído por uma proposta ou arquitetura mais moderna.

---

## 2. Tabela de Registro Geral de Melhorias

| ID | Título da Melhoria | Categoria | Complexidade | Status Atual | Data de Descoberta |
|---|---|---|---|---|---|
| `IMP-0001` | Detecção Automática do `.venv` no `stack_detector.py` | `AUTOMATION` | Baixa (S) | `VERIFIED` | `2026-11-19` |
| `IMP-0002` | Circuit Breaker e Reconexão com Backoff no `RemoteMCPSSEClient` | `RELIABILITY` | Média (M) | `VERIFIED` | `2026-11-19` |
| `IMP-0003` | Script de Hook `SessionStart` com Injeção de Contexto Corp-Pipeline | `AUTOMATION` | Baixa (S) | `VERIFIED` | `2026-11-19` |
| `IMP-0004` | Cache de Indexação AST Baseado em Hash SHA-256 de Conteúdo | `EFFICIENCY` | Média (M) | `VERIFIED` | `2026-11-19` |
| `IMP-0005` | Exportação de Diagramas Mermaid Dinâmicos a partir da CLI `dag` | `CAPABILITY` | Baixa (S) | `VERIFIED` | `2026-11-19` |
| `IMP-0006` | Motor Nativo de Mutation Testing via AST para Validação de Testes AI | `QUALITY` | Média (M) | `VERIFIED` | `2026-11-20` |
| `IMP-0007` | Evaluation-Driven Development (EDD) & Scorecard Semântico | `GOVERNANCE` | Média (M) | `VERIFIED` | `2026-11-20` |
| `IMP-0008` | Code GraphRAG & Análise de Blast Radius / Impacto de Mudanças | `EFFICIENCY` | Média (M) | `VERIFIED` | `2026-11-20` |
| `IMP-0009` | OpenTelemetry Agent Tracing & Span Telemetry (OTel LLMOps) | `OBSERVABILITY` | Média (M) | `VERIFIED` | `2026-11-20` |
| `IMP-0010` | Surgical TDD Runner Integrado ao Git Diff & Blast Radius | `EFFICIENCY` | Baixa-Média (S-M) | `VERIFIED` | `2026-11-20` |
| `IMP-0011` | MCP Enterprise Hub & Tool Multiplexer (.mcp.json pools) | `INTEGRATION` | Média (M) | `VERIFIED` | `2026-11-20` |
| `IMP-0012` | AST Auto-Refactor & Self-Healing Fixer (Auto-Remediação) | `AUTOMATION` | Média-Alta (M-L) | `VERIFIED` | `2026-11-20` |
| `IMP-0013` | Contratos Fortemente Tipados Pydantic v2 nos Retornos de `ai_engine_suite.py` | `QUALITY` | Média (M) | `VERIFIED` (9 slices; PRs #18, #20–#28) | `2026-11-20` |
| `IMP-0014` | Redução da Complexidade Ciclomática e Modularização de `StoryValidator` | `ARCHITECTURE` | Média (M) | `VERIFIED` (helpers por estágio; C901/PLR0912/PLR0915 zerados) | `2026-11-20` |
| `IMP-0015` | Integração do DAG Orchestrator com Checkpoints de Recuperação no `run_pilot_pipeline.py` | `RELIABILITY` | Média (M) | `VERIFIED` (`--resume`/`--fresh` + checkpoint store) | `2026-11-20` |
| `IMP-0016` | Portabilidade, CI/CD & Hardening de Portfólio (`DF-GH-01`: Blocos A–D) | `ARCHITECTURE` | Média (M) | `VERIFIED` (A: dev tooling `requirements-dev.txt` + `pyproject.toml`; B: CI ratchet, ADR-023; C: README sync + `.gitignore`, PR #32; D: CORS + venv multiplataforma + testes comportamentais, ADR-024) | `2026-11-26` |
| `IMP-0017` | Correção de 3 nomes indefinidos (`F821`) detectados no baseline estático | `QUALITY` | Baixa (S) | `VERIFIED` (PR #35) | `2026-12-21` |
| `IMP-0018` | Wiring do executor LLM no Swarm (`AGENT_EXECUTED` real) | `INTEGRATION` | Média (M) | `VERIFIED` (config OpenRouter; 2/2 AGENT_EXECUTED) | `2026-12-21` |
| `IMP-0019` | Launcher MCP portátil sem Node (venv Python relativo ao workspace) | `PORTABILITY` | Baixa (S) | `VERIFIED` (PR #41 antecedente: caminho absoluto do Node) | `2026-12-23` |
| `IMP-0020` | Resolvedor central de executáveis (PATH-independente) + probe via `ffmpeg -i` | `PORTABILITY` | Média (M) | `VERIFIED` | `2026-12-23` |
| `IMP-0021` | Estimativa pré-render + barra de progresso honesta no Step 3.5 (`render_progress.py`) | `CAPABILITY` | Média (M) | `VERIFIED` (registro retroativo; ver `state.md` 2026-12-24) | `2026-12-24` |
| `IMP-0022` | Gates locais verdes: mypy `cinematography_dop` + golden float-tie + CHAOS-001 flaky | `QUALITY` | Baixa-Média (S-M) | `VERIFIED` | `2026-12-25` |
| `IMP-0023` | Higiene de working tree: `.gitignore` de artefatos `data/` + sync `state.md`/`README.md` | `GOVERNANCE` | Baixa (S) | `VERIFIED` | `2026-12-25` |
| `IMP-0024` | Auditoria de falhas silenciosas restantes (`except: pass` runtime ×51 + `subprocess.run` bare ×13/65) | `RELIABILITY` | Média (M) | `VERIFIED` | `2026-12-25` |
| `IMP-0025` | Complexidade & modularidade EDD (eixos FAIL 77.8% / 72.5%; 545 violações) | `ARCHITECTURE` | Alta (L) | `VERIFIED` (fatias 1-12 entregues; eixos EDD ≥80% atingidos) | `2026-12-25` |
| `IMP-0026` | Retornos `dict` nus restantes em `src/` (54+ fora do escopo IMP-0013/ADR-022) | `QUALITY` | Média (M) | `VERIFIED` | `2026-12-25` |
| `IMP-0027` | M?dulos duplicados (YouTube boosters; audio engines) + export fantasma `research_engine` | `ARCHITECTURE` | M?dia (M) | `VERIFIED` (export fantasma + dedup DTO youtube conclu?do) | `2026-12-25` |
| `IMP-0028` | Módulos test-only sem consumidor em `src/` (decidir wiring vs. arquivar) | `ARCHITECTURE` | Baixa-Média (S-M) | `VERIFIED` | `2026-12-25` |
| `IMP-0029` | Reprodutibilidade: `-e "../corporate engineer"` em `requirements.txt` (fresh clone) | `PORTABILITY` | Média (M) | `VERIFIED` | `2026-12-25` || `IMP-0030` | Toolchain/ambiente: `.venv`+py312, git/node fora do PATH, probe `models/` do doctor | `PORTABILITY` | Baixa (S) | `VERIFIED` | `2026-12-25` |
| `IMP-0031` | Higiene documental/artefatos: `AUDIT_REPORT.md` superseded, JSONs gerados trackeados, nomes sprint7–10 | `GOVERNANCE` | Baixa (S) | `VERIFIED` | `2026-12-25` |
| `IMP-0032` | Required checks na `main` + ratchet por diff do CI que não se auto-pula em PRs | `GOVERNANCE` | Baixa-Média (S-M) | `VERIFIED` | `2026-12-26` |
| `IMP-0033` | Automacao do corp-pipeline Fase 0 -> Gate 2 no harness (sysinit obrigatorio, workflow 0-6+1.5-1.7, CLIs grill-v2/plan-v2, contratos) | `AUTOMATION` | Media (M) | `VERIFIED` (PR #88, suite 685 passed/1 skipped) | `2026-12-29` |

---

## 3. Especificação Detalhada das Propostas

### 🔹 IMP-0001: Detecção Automática do `.venv` no `stack_detector.py`
- **Categoria**: `AUTOMATION` | `RELIABILITY`
- **Status**: `IMPLEMENTED`
- **Data de Descoberta**: 2026-11-19
- **Problema / Limitação Atual**: No Windows, se o desenvolvedor executa `pytest` ou `python` pelo terminal padrão sem o `.venv` ativado no path, o Python global pode não conter as dependências instaladas (`hypothesis`, `pytest-cov`, `pydantic`), causando falhas falsas. O `stack_detector.py` atualmente emite comandos genéricos como `pytest` ao invés de apontar para `.venv\Scripts\pytest` quando o `.venv` existe localmente.
- **Solução Proposta**: Atualizar `stack_detector.py` para inspecionar se a pasta `.venv` existe no root. Em caso afirmativo no Windows, sugerir `.venv\Scripts\<tool>` ou `.venv/bin/<tool>` em sistemas Unix/macOS.
- **Benefícios Esperados**: Execução determinística dos testes e ferramentas de qualidade sem necessidade de ativação manual do virtualenv.
- **Componentes Afetados**: `.agents/skills/corp-pipeline/scripts/stack_detector.py`.
- **Complexidade**: Baixa (10-15 linhas de código).
- **Riscos**: Mínimos.
- **Critérios de Aceite**: `stack_detector.py` retorna caminhos do virtualenv quando detectado; testes unitários cobrem o comportamento.

---

### 🔹 IMP-0002: Circuit Breaker e Reconexão com Backoff no `RemoteMCPSSEClient`
- **Categoria**: `RELIABILITY` | `CAPABILITY`
- **Status**: `IMPLEMENTED`
- **Data de Descoberta**: 2026-11-19
- **Problema / Limitação Atual**: O cliente SSE para MCP (`RemoteMCPSSEClient`) trata desconexões imediatas, mas não possui um padrão de circuit breaker integrado com retentativas automáticas e backoff exponencial quando o endpoint remoto fica intermitente.
- **Solução Proposta**: Implementar padrão Circuit Breaker com três estados (`CLOSED`, `OPEN`, `HALF_OPEN`) e política configurável de reconexão no cliente SSE.
- **Benefícios Esperados**: Resiliência contra flutuações de rede corporativa e proteção contra sobrecarga em endpoints MCP degradados.
- **Componentes Afetados**: `src/corporate_engineer/mcp/client.py`, `tests/test_mcp_client.py`.
- **Complexidade**: Média (estimado: 60-80 linhas com PBT).
- **Riscos**: Complexidade de concorrência em streaming.
- **Critérios de Aceite**: Suíte de testes com simulação de timeout, transição de estados do circuit breaker e 100% dos testes verdes.

---

### 🔹 IMP-0009: OpenTelemetry Agent Tracing & Span Telemetry (OTel LLMOps)
- **Categoria**: `OBSERVABILITY` | `QUALITY`
- **Status**: `IMPLEMENTED` (Ref: `PR-CORP-007.md`, `ADR-007`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: A execução de DAGs, nós de agentes e ferramentas MCP não gera traces de telemetria estruturados compatíveis com OpenTelemetry.
- **Solução Proposta**: Implementar módulo `src/corporate_engineer/telemetry/` com `AgentTracer` gerando spans padronizados (`trace_id`, `span_id`, latência, contagem de tokens, prompt/completion payload, status de erro) e exportadores locais para JSON e coletores OTel.
- **Benefícios Esperados**: Observabilidade de nível sênior em produção para mitigar o "observability gap" em sistemas multi-agentes.
- **Componentes Afetados**: `src/corporate_engineer/telemetry/`, `src/corporate_engineer/orchestrator/graph.py`, `src/corporate_engineer/mcp/client.py`.
- **Complexidade**: Média (M).
- **Riscos**: Overhead de serialização se não for mantido assíncrono.
- **Critérios de Aceite**: Spans gerados para cada nó do grafo com validação de formato e testes unitários.

---

### 🔹 IMP-0010: Surgical TDD Runner Integrado ao Git Diff & Blast Radius
- **Categoria**: `EFFICIENCY` | `QUALITY`
- **Status**: `IMPLEMENTED` (Ref: `PR-CORP-008.md`, `ADR-008`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: O desenvolvedor ou agente precisa rodar `corporate-engineer blast-radius` manualmente e em seguida copiar o comando de teste para validar mudanças no código.
- **Solução Proposta**: Criar o subcomando `corporate-engineer test-surgical` que inspeciona o `git diff` contra a branch base (ex.: `main`), calcula automaticamente o blast radius dos símbolos/arquivos alterados e executa cirurgicamente apenas os testes afetados.
- **Benefícios Esperados**: Redução de até 80% no tempo de ciclo do loop TDD em repositórios grandes.
- **Componentes Afetados**: `src/corporate_engineer/cli.py`, `src/corporate_engineer/rag/impact.py`.
- **Complexidade**: Baixa-Média (S-M).

---

### 🔹 IMP-0011: MCP Enterprise Hub & Tool Multiplexer (.mcp.json pools)
- **Categoria**: `INTEGRATION` | `CAPABILITY`
- **Status**: `IMPLEMENTED` (Ref: `PR-CORP-009.md`, `ADR-009`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: Não há suporte para carregar arquivos de configuração como `.mcp.json` e orquestrar múltiplos servidores corporativos simultaneamente (ex.: GitHub, Jira, Postgres, Sentry).
- **Solução Proposta**: Criar `MCPEnterpriseHub` que lê arquivos `.mcp.json`, instancia pools de conexões stdio/SSE com circuit breakers individuais e oferece um namespace unificado de ferramentas.
- **Benefícios Esperados**: Transforma o framework em uma plataforma unificada de consumo MCP enterprise.
- **Componentes Afetados**: `src/corporate_engineer/mcp/hub.py`, `src/corporate_engineer/cli.py`.

---

### 🔹 IMP-0012: AST Auto-Refactor & Self-Healing Fixer (Auto-Remediação)
- **Categoria**: `AUTOMATION` | `QUALITY`
- **Status**: `IMPLEMENTED` (Ref: `PR-CORP-010.md`, `ADR-010`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: Quando auditorias detectam violações estruturais, a correção necessita de intervenção manual.
- **Solução Proposta**: Adicionar o comando `corporate-engineer fix --auto` que utiliza `ast.NodeTransformer` para aplicar correções seguras e cirúrgicas sem introduzir regressões.
- **Benefícios Esperados**: Aumento autônomo na pontuação do scorecard semântico sem atrito manual.
- **Componentes Afetados**: `src/corporate_engineer/eval/fixer.py`, `src/corporate_engineer/cli.py`.

---

### 🔹 IMP-0013: Contratos Fortemente Tipados Pydantic v2 nos Retornos de `ai_engine_suite.py`
- **Categoria**: `QUALITY` | `GOVERNANCE`
- **Status**: `IMPLEMENTED` (9 slices entregues; triagem ADR-022 concluída; `voice_router` no PR #27, `knowledge_distiller` no PR #28 e `self_certification`/`edsa_framing` do bridge no PR #30)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: A auditoria EDD detectou múltiplos retornos de dicionários soltos (`dict`) em funções centrais como `check_engine_auth_status` e `test_flow_video`.
- **Solução Proposta**: Criar modelos DTO imutáveis Pydantic v2 para padronizar os contratos entre os motores de vídeo e o dashboard.
- **Progresso (2026-12-20)**: `ai_engine_suite` (7 DTOs), dashboard completo (auth, KPIs, operações, filas, áudio, quarentena, mutações de assets, daemon state, reset, tópicos, SFX), YouTube booster (retenção, lint, capítulos, outro, playlist, codec, STEPPS, community poll, Key Moments JSON-LD), `voice_router` (4 DTOs; PR #27) e `knowledge_distiller` (`BookMetadata`, `KnowledgeModules`, `MasterKnowledgeIndex`; PR #28) migrados com testes. Eval de tipagem: 86.6 → 87.9+ (em medição).
- **Pendente**: nada — `self_certification`/`edsa_framing` do bridge convertidos para `SelfCertificationManifest`/`EdsaFramingAudit` (slice 9, PR #30). Triagem concluída no `ADR-022` (protocolo/wire e mapas permanecem `dict`; documentos `_build_*_knowledge` são serialização write-only).
- **Benefícios Esperados**: Eliminação de `KeyError`, validação em tempo de compilação/teste e tipagem estrita no Mypy.
- **Componentes Afetados**: `src/ai_engine_suite.py`, `src/dashboard/` (`app.py`, `readers.py`, `runner.py`, `schemas.py`), `src/video/youtube_booster.py`, `src/youtube_algorithm_booster.py`, `src/video/dashboard_routes.py`.
- **Complexidade**: Média (M).

---

### 🔹 IMP-0014: Redução da Complexidade Ciclomática e Modularização de `StoryValidator`
- **Categoria**: `ARCHITECTURE` | `MAINTAINABILITY`
- **Status**: `IMPLEMENTED` (helpers por estágio; C901/PLR0912/PLR0915 zerados)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: O módulo `story_validator.py` acumula auditorias dos 27 livros canônicos em funções extensas com aninhamento excessivo.
- **Solução Proposta**: Decompor as regras em validadores modulares baseados no padrão Chain of Responsibility.
- **Benefícios Esperados**: Alta testabilidade unitária isolada por regra narrativa.
- **Componentes Afetados**: `src/story/story_validator.py`, `tests/test_story_validator.py`.
- **Complexidade**: Média (M).

---

### 🔹 IMP-0015: Integração do DAG Orchestrator com Checkpoints de Recuperação no `run_pilot_pipeline.py`
- **Categoria**: `RELIABILITY` | `AUTOMATION`
- **Status**: `IMPLEMENTED` (`--resume`/`--fresh` + checkpoint store)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: O pipeline sequencial de 12 etapas do piloto documental reinicia fases anteriores se houver queda de rede em APIs externas.
- **Solução Proposta**: Persistir checkpoints granulares de estado por nó do DAG com reexecução idempotente.
- **Benefícios Esperados**: Zero retrabalho em etapas custosas (render de vídeo e warp vocal).
- **Componentes Afetados**: `run_pilot_pipeline.py`, `src/video/cinematic_pipeline.py`.
- **Complexidade**: Média (M).

---

### 🔹 IMP-0016: Portabilidade, CI/CD & Hardening de Portfólio (`DF-GH-01`: Blocos A–D)
- **Categoria**: `ARCHITECTURE` | `QUALITY`
- **Status**: `IMPLEMENTED`
- **Data de Descoberta**: 2026-11-26
- **Problema / Limitação Atual**: `requirements.txt` referencia path local externo (`-e ../../Nova pasta/corporate-engineer`), não há workflow CI em `.github/workflows/`, `README.md` está dessincronizado (77 vs 465 testes), `tests/test_pipeline_connectivity.py` usa asserções frágeis com `inspect.getsource`, `run_pilot_pipeline.py` assume Windows para o `venv` e `src/dashboard/app.py` usa `allow_origins=["*"]` com `allow_credentials=True`.
- **Solução Proposta**:
  - ✅ **Bloco A** *(concluído)*: ~~Remover `-e ../../Nova pasta/corporate-engineer` de `requirements.txt`~~ *(mantido por decisão de junction aprovada)*, criar `requirements-dev.txt` (`ruff`, `mypy`, `pytest-timeout`) e `pyproject.toml`.
  - **Bloco B**: Adicionar `.github/workflows/ci.yml` com lint (`ruff`), `mypy`, `secret_scanner.py` e `pytest -m "not slow"`.
  - **Bloco C**: Sincronizar `README.md` (465+ testes, guia `--dry-run`) e adicionar regras preventivas de binários no `.gitignore`.
  - **Bloco D**: Refatorar `tests/test_pipeline_connectivity.py` para testes comportamentais, resolver `venv` multiplataforma em `run_pilot_pipeline.py` e restringir CORS em `src/dashboard/app.py`.
- **Progresso (2026-12-21)**: Bloco A entregue (`requirements-dev.txt` + configuração de ferramentas no `pyproject.toml`; linha `-e "../corporate engineer"` mantida por decisão de junction aprovada no Gate 1). Blocos B–D já mergeados (ADR-023, PR #32, ADR-024) → `IMPLEMENTED`.
- **Componentes Afetados**: `requirements.txt`, `requirements-dev.txt`, `pyproject.toml`, `.github/workflows/ci.yml`, `README.md`, `.gitignore`, `tests/test_pipeline_connectivity.py`, `run_pilot_pipeline.py`, `src/dashboard/app.py`.
- **Complexidade**: Média (M).

---

### 🔹 IMP-0017: Correção de 3 nomes indefinidos (`F821`) detectados no baseline estático
- **Categoria**: `QUALITY` | `RELIABILITY`
- **Status**: `IMPLEMENTED` (PR #35)
- **Data de Descoberta**: 2026-12-21
- **Problema / Limitação Atual**: O baseline `ruff --select F821` acusa 3 nomes indefinidos, todos latentes em runtime:
  - `src/generate_pilot_audio.py:71` → `logger` não definido.
  - `src/video/minimax_h3_engine.py:175` → `json` não importado.
  - `.agents/skills/cinetic/scripts/forensics.py:4004` → `last` não definido.
- **Solução Proposta**: TDD RED→GREEN por arquivo (teste que exercita o caminho + import/definição corretos), validação com `ruff --select F821 .` zerado e regressão global.
- **Benefícios Esperados**: Eliminar `NameError` em produção e zerar o último gate estático barato do repositório.
- **Componentes Afetados**: `src/generate_pilot_audio.py`, `src/video/minimax_h3_engine.py`, `.agents/skills/cinetic/scripts/forensics.py`.
- **Complexidade**: Baixa (S).

---

### 🔹 IMP-0018: Wiring do executor LLM no Swarm (`AGENT_EXECUTED` real)
- **Categoria**: `INTEGRATION` | `CAPABILITY`
- **Status**: `IMPLEMENTED` (2026-12-21) — resolvido por configuração de provider, sem mudança de código.
- **Data de Descoberta**: 2026-12-21
- **Problema / Limitação Atual**: `swarm_consensus` com `use_llm=true` reportava `swarm_llm: {requested: true, active: true, model_ref: "opencode/deepseek-v4.1-flash-free#low"}`, porém a execução resultava em `0 AGENT_EXECUTED / 2 STATIC_PROXY` (`execution_kind: STATIC_PROXY`).
- **Causa raiz (investigada)**: o wiring do executor LLM **funciona**; o transporte `opencode` respondia `ProviderRequestError: rate_limit:429` e o protocolo de markers (IMP-0078) rotulava corretamente o fallback como `STATIC_PROXY`.
- **Resolução**: configurar provider HTTP no `.env` do DarkFactory: `CORP_SWARM_PROVIDER=openrouter`, `CORP_SWARM_MODEL=openrouter/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` e `OPENROUTER_API_KEY` (tier free; `liquid/lfm-3-1.7b:free` também validado). Verificação ao vivo via MCP: **2 AGENT_EXECUTED / 0 STATIC_PROXY**.
- **Nota operacional**: o `.env` é gitignored; a config é local por máquina. Modelos free sofrem 429 intermitente → fallback determinístico continua correto e rotulado.
- **Componentes Afetados**: `.env` (local), `src/corporate_engineer/orchestrator/swarm_llm.py` (nenhuma mudança necessária).

---

### 🔹 IMP-0019: Launcher MCP portátil sem Node (venv Python relativo ao workspace)
- **Categoria**: `PORTABILITY` | `INTEGRATION`
- **Status**: `IMPLEMENTED` (2026-12-23)
- **Data de Descoberta**: 2026-12-23
- **Problema / Limitação Atual**: `.opencode/opencode.json` invocava o MCP via `node` bare; o serviço em background do OpenCode não tem `nodejs` no PATH (`mcp connect failed`, exit code 1, indicador vermelho na UI). O PR #41 corrigiu com o caminho absoluto `C:\Program Files\nodejs\node.exe` (mesmo padrão do repo `corporate-engineer`), mas caminho absoluto é específico da máquina.
- **Solução Implementada**: Eliminar o Node da cadeia — o comando MCP passou a usar o Python do `venv` em caminho relativo ao workspace (`../../../venv/Scripts/python.exe`, relativo ao `cwd` do plugin) invocando `launch_mcp.py` diretamente, que já resolve o Python do venv e repassa stdio para `corporate_engineer.cli mcp serve`. Em POSIX o equivalente é `../../../venv/bin/python`.
- **Benefícios Esperados**: Funciona em qualquer máquina Windows com o `venv` do repo, sem depender de PATH nem de instalação do Node; uma camada de processo a menos.
- **Componentes Afetados**: `.opencode/opencode.json`, `tests/test_corporate_engineer_integration.py` (contrato IMP-0019: comando relativo, sem Node, launcher executável ponta a ponta).
- **Complexidade**: Baixa (S).
- **Critérios de Aceite**: Teste RED→GREEN; log `mcp connected ... tools=27` neste workspace; tool MCP respondendo ao vivo.

---

### 🔹 IMP-0020: Resolvedor central de executáveis (PATH-independente) + probe via `ffmpeg -i`
- **Categoria**: `PORTABILITY` | `RELIABILITY`
- **Status**: `IMPLEMENTED` (2026-12-23)
- **Data de Descoberta**: 2026-12-23
- **Problema / Limitação Atual**: Sem `ffprobe` no PATH (o `ffmpeg` vem via imageio-ffmpeg, que não distribui ffprobe), `probe_video` e vários call sites (`resolve_ffmpeg_env`, `measure_audio_duration`, pacing, voice) falhavam com `FFprobe executable not found in system PATH`, derrubando 25 testes locais (sprint7/sprint8/svg) embora o CI (Ubuntu) fosse verde. Mesma classe do problema do `node` ausente do PATH (IMP-0019).
- **Solução Implementada**: `src/executable_resolver.py` (`resolve_executable`/`require_executable`): override `DARKFACTORY_<NAME>_BINARY` → PATH → fallback imageio-ffmpeg → ffprobe irmão do ffmpeg → diretórios conhecidos (Program Files `nodejs`/`GitHub CLI`/`ffmpeg`, WinGet, nvm). `ffmpeg_processor` passou a usar o resolvedor e ganhou `probe_duration_with_ffmpeg` + fallback `_probe_video_with_ffmpeg` (parse de `ffmpeg -i`) usados por probe de vídeo/áudio, pacing e voice; `hyperframes_engine` resolve `hyperframes`/`npx` pelo resolvedor e `resolve_ffmpeg_env` tolera ffprobe ausente; `cinetic_teaser_assembler` não exige ffprobe na construção.
- **Benefícios Esperados**: Suíte local verde sem depender do PATH do serviço/shell; degradação graciosa em máquinas só com imageio-ffmpeg.
- **Componentes Afetados**: `src/executable_resolver.py` (novo), `src/video/ffmpeg_processor.py`, `src/video/hyperframes_engine.py`, `src/video/pacing_analyzer.py`, `src/video/voice_engine.py`, `src/video/cinetic_teaser_assembler.py`, `tests/test_executable_resolver.py`.
- **Complexidade**: Média (M).
- **Critérios de Aceite**: RED→GREEN nos testes do resolvedor e do fallback de probe; arquivos sprint7/sprint8/svg verdes localmente; ruff/mypy limpos nos alterados.

---

### 🔹 IMP-0021: Estimativa pré-render + progresso honesto no Step 3.5
- **Categoria**: `CAPABILITY` | **Status**: `IMPLEMENTED` (registro retroativo em 2026-12-25; implementação entregue em 2026-12-24, ver `state.md`)
- **Problema**: render de motion sem estimativa prévia nem progresso confiável (ETA fictício).
- **Solução entregue**: `src/video/render_progress.py` (work-units frames×pixels×custo-engine, faixa CALIBRATED/UNCALIBRATED, tracker monotônico ≤95% do job, snapshot atômico) + `MotionAssetPipeline.build_render_plan` com flag `--no-progress`; 19 testes TDD.
- **Componentes Afetados**: `src/video/render_progress.py`, `src/generate_motion_assets.py`, engines de motion.
- **Critérios de Aceite**: cumpridos na entrega (suíte 579 passed na época; revalidado pelo IMP-0022).

### 🔹 IMP-0022: Gates locais verdes (mypy + golden tie + CHAOS-001 flaky)
- **Categoria**: `QUALITY` | **Status**: `IMPLEMENTED` (2026-12-25; suíte 579 passed / 3 skipped) | **Branch**: `fix/IMP-0022-0023-health-gates`
- **Problema**: baseline “zero” do `state.md` não se sustentava localmente — (1) `mypy src` com 2 erros em `cinematography_dop.py:344` (overload de `np.floating` em `max()` sobre resultado de `np.mean` sem cast); (2) golden de `story_validator` com igualdade exata sobre tie floats (`round(3.775,2)` → 3.77/3.78 conforme plataforma); (3) `test_chaos_baseline_cancellation` (CHAOS-001) intermitente: passa isolado, falha na suíte porque `gc.collect()` dentro do `catch_warnings` atribui `ResourceWarning` de testes anteriores ao run atual.
- **Solução**: cast `float()` nos meios de luminância; tolerância ±0.01 apenas no campo `avg_stimulus_interval_sec` do golden; `gc.collect()` **antes** de capturar warnings nos 3 testes CHAOS-001 do mesmo padrão.
- **Benefícios Esperados**: suíte rápida e mypy full-repo verdes localmente de forma determinística.
- **Componentes Afetados**: `src/video/cinematography_dop.py`, `tests/test_story_validator.py`, `tests/test_ai_engine_suite.py`, `tests/test_voice_router_contracts.py`, `tests/test_knowledge_distiller_contracts.py`.
- **Critérios de Aceite**: `mypy src` = 0 erros; pytest `-m "not slow"` = 0 falhas (incl. os 2 testes nomeados).

### 🔹 IMP-0023: `.gitignore` de artefatos + sync `state.md`/`README.md`
- **Categoria**: `GOVERNANCE` | **Status**: `IMPLEMENTED` (2026-12-25; untracked de `data/` zerados no `git status`) | **Branch**: `fix/IMP-0022-0023-health-gates`
- **Problema**: toda execução do pipeline sujava a tree (`data/raw/`, `data/subtitles/`, `data/processed/algorithm_packages/`, `narrator_locks.json` sem ignore); header do `state.md` defasado (branch/data) e contagens divergentes entre `state.md` (579), `README.md` (557/562) e realidade (581 coletados).
- **Solução**: padrões novos no `.gitignore` (contrato pinado em `test_ci_workflow.py`) + sync de header, histórico e contagens em `state.md`/`README.md` com os números da execução de certificação.
- **Critérios de Aceite**: `git status` sem os untracked acima; docs exibindo os mesmos números da suíte certificada.

### 🔹 IMP-0024: Falhas silenciosas restantes
- **Categoria**: `RELIABILITY` | **Status**: `IMPLEMENTED` (2026-12-26; branch `fix/IMP-0024-silent-failures`) | **Branch**: `fix/IMP-0024-silent-failures`
- **Problema**: restam **85 blocos `except: pass` (pass-only) em `src/`** — contagem corrigida em 2026-12-26 (o regex anterior quebrava nos comentários `# noqa:` e subcontava): 33 são guards de import no topo de módulos (padrão legítimo de stubs, fora de escopo), 4 são fallbacks `ImportError` em runtime (`audio_mixer_master.py` ×3, `youtube_compliance_qc.py` ×1; verificar caso a caso) e **51 estão dentro de funções** pela definição AST final do contrato (concentrados em `music_flow_bot.py` ×5, `dashboard/readers.py` ×5, `google_flow_bot.py` ×5; inclui os 4 fallbacks `ImportError` em runtime, que passam a logar em debug mantendo o fallback). Somam-se 65 chamadas `subprocess.run` sem auditoria atual de verificação de `returncode` (auditoria de 2026-11-16 tinha 133/62; HTTP sem timeout já foi zerado).
- **Solução Proposta**: auditoria por arquivo com logs/`check` explícito nos caminhos críticos (FFmpeg/bots), mantendo stubs de import funcionais como estão.
- **Critérios de Aceite**: zero `except: pass` em caminhos de produção; subprocessos críticos com retorno verificado; testes comportamentais por caminho alterado.
- **Resolução (2026-12-26)**: contratos AST permanentes em `tests/test_silent_failures.py` (except-pass só é tolerado fora de funções — guards de import — ou em handlers de control-flow; `subprocess.run` bare sem `check=True` é proibido). 51 sites convertidos para `logger.debug` com exceção vinculada (sem mudança de fluxo); `S110` removido só dos headers convertidos (41 sites — um `ruff --fix --select RUF100` amplo tocaria 389 supressões pré-existentes e foi revertido/refeito cirurgicamente). Dos 65 `subprocess.run`, 13 eram bare e foram verificados: `daemon_darkfactory` (steps críticos abortam com erro; enrichment só avisa), Kokoro/Argon/dry-run (levantam em falha de ffmpeg; caller do Kokoro já converte para `False`), Music Flow (retorna `False` em vez de sucesso falso). Bônus: CHAOS-001 endurecido com `gc.freeze()`/`unfreeze()` (a pré-coleta do IMP-0022 falhou em suíte completa — objetos antigos só coletáveis depois) e asserts exibindo o warning vazado. Suíte completa certificada: **583 passed, 3 skipped**; ruff/mypy limpos.

### 🔹 IMP-0025: Complexidade & modularidade (EDD)
- **Categoria**: `ARCHITECTURE` | **Status**: `IMPLEMENTED` (fatias 1-12; eixos EDD ≥80% atingidos em 2026-12-27) | **Branch**: `fix/IMP-0025-slice12-param-batch3`
- **Problema**: `corporate-engineer eval src` = 88.4/100 (B), mas os eixos Cyclomatic Complexity (77.8%) e Modularity & Hygiene (72.5%) estão em FAIL — 545 violações, 162+ de complexidade >8 (ex.: `test_flow_image` = 13) e 247+ de funções >50 linhas.
- **Solução Proposta**: decomposição incremental por módulo mais crítico (mesmo padrão do IMP-0014), sempre com golden/characterization tests antes do refactor.
- **Critérios de Aceite**: eixos ≥80% no EDD; nenhuma regressão comportamental.
- **Fatia 1 (2026-12-26)**: ranking AST próprio (743 funções; 165 com cx>8, 187 com >50 linhas — metodologia equivalente à do EDD). Decomposições behavior-preserving com testes de caracterização escritos **antes** (verdes no código antigo, verdes após): `daemon_darkfactory.execute_pipeline_cycle` (cx24/len137 → `_run_step` + estágios prepare/audio/visual/publish + `_record_completed_episode`, orquestrador cx≈5) e `dashboard.readers.get_auth_status` (cx33/len103 → `_load_storage_state` + `_google/_runninghub/_flowmusic_authenticated` + `_flowmusic_origin_authenticated` + `_auth_engine_status`). Métricas pós-fatia: cx>8 **165→163**, len>50 **187→185**, EDD **88.7** (complexidade 78.4%, modularidade 73.1%, 540 violações) — eixos ainda FAIL no agregado; fatias seguintes pelo ranking (próximos alvos: `generate_motion_assets.process_all_scenes` cx69, `generate_pilot_audio.run_pipeline` cx50, bots Playwright com caracterização via mocks). Correção colateral: `type: ignore[arg-type, call-arg]` em `test_dashboard_contracts.py` (erro latente exposto pelo ratchet).
- **Fatia 2 (2026-12-26)**: `generate_motion_assets.process_all_scenes` (cx69/len289) decomposto em estágios — `_setup_render_tracking`, `_simulate_dry_run_scene` (+`_count_dry_run_primary`), `_render_map/_hyperframes/_archival_asset` via `_process_primary_asset`, `_process_overlay`, `_process_netflix_scene` (+`_build_netflix_scene_dto`/`_netflix_archetype`), `_process_argon_scene` (+`_build_argon_config`), `_process_scene` orquestrador por cena e helpers compartilhados `_job_for`/`_frame_callback`/`_start_job`/`_complete_job`/`_copy_to_broll` — precedido de 4 caracterizações novas (contadores dry-run exatos por estilo, modo real com mocks contando e copiando para broll, continuidade sob exceção do Netflix e do Argon). Métricas pós-fatia: cx>8 **163→162**, len>50 **185→184**, EDD **88.8** (complexidade 79.0%, modularidade 73.1%). Colateral: `assert out_img is not None` ×3 em `test_motion_pipeline.py` (latentes de mypy expostos pelo ratchet). Próximos pelo ranking: `build_render_plan` (cx31, mesmo arquivo), `generate_pilot_audio.run_pipeline` (cx50), `shorts_repurposer.repurpose_to_vertical_short` (cx57).
- **Fatia 3 (2026-12-26)**: `build_render_plan` (cx31/len86) decomposto em `_append_render_job` + `_add_job_unless_cached` (padrão cache-or-skip repetido 5× vira helper único), `_plan_primary_jobs` (dispatch por estilo + `_hyperframes_template`, preservando o arquivo virtual de broll), `_plan_overlay_job`, `_plan_cinetic_job` (lógica virtual preservada) e `_plan_argon_job`; orquestrador cx≈2. Precedido de 2 caracterizações exatas (ordem/contagem de jobs e `skipped` com archival não-virtual; paths de cache por template de hyperframes). Métricas pós-fatia: cx>8 **162→161**, len>50 **184→183**, EDD **89.0** (complexidade 79.3%, modularidade 73.3%). Próximos pelo ranking: `generate_pilot_audio.run_pipeline` (cx50), `shorts_repurposer.repurpose_to_vertical_short` (cx57), `youtube_publisher.upload_video` (cx40).
- **Fatia 4 (2026-12-26)**: `generate_pilot_audio.run_pipeline` (cx50/len239) decomposto em `_resolve_script_file`, `_resolve_narrator_lock`, `_init_kokoro_runtime`, `_synthesize_dry_run_scene`, `_try_cosyvoice_scene` (Tier 1 com semântica de falha travada preservada), `_synthesize_kokoro_or_edge_scene` (Tiers 2/3), `_establish_narrator_lock`, `_record_scene_completion`, `_master_scene_audio`, `_process_scene` (orquestrador por cena), `_master_full_intro_kokoro`, `_synthesize_full_intro`, `_print_pipeline_summary` e `_load_pipeline_context` (extraído após medição mostrar o orquestrador com 69 linhas; compactação final → **47 linhas**). Precedido de 5 caracterizações novas (dry-run exato, teaser+preferência kokoro, falha travada do Tier 1, Tier 2 Kokoro com ONNX fake, sucesso Tier 1 com bot fake + edge fake). Métricas pós-fatia: cx>8 **161→160**, len>50 **183→182**, EDD **89.1** (complexidade 79.8%, modularidade 73.1%). Observação de caracterização: o Tier 3 (Edge) escreve `scene_mp3` mas não `scene_raw`, então a masterização subsequente falha em runtime real — comportamento pré-existente **preservado** nesta fatia (candidato a IMP própria de correção, não a refactor disfarçado).
- **Fatia 5 (2026-12-26)**: `shorts_repurposer.repurpose_to_vertical_short` (cx57/len258) decomposto em `_validate_repurpose_inputs`, `_missing_input_result`, `_resolve_master_duration`, `_resolve_word_timings` (+`_align_word_timings`), `_shift_timings_to_window`, `_prepare_repurpose` (com o DTO interno `_RepurposePreparation`), `_crop_base_vertical`, `_render_procedural_base`, `_build_base_vertical`, `_audio_extract_source`, `_extract_window_audio`, `_render_captioned_with_cleanup` (o `finally` que apaga a fatia de áudio temporária e a base sem B-roll continua cobrindo o render de captions), `_final_short_props` e `_finalize_result`; orquestrador cx3/len24. Precedido de 9 caracterizações novas (guards de título/zona e missing com precedência fonte>áudio, shift exato em janela 0 e tardia, comandos/efeitos da extração de áudio e fallback em falha do ffmpeg, cleanup quando `export_clean_broll=False`, mensagens distintas `9:16 B-roll crop failed` vs `9:16 crop failed`, base procedural via HyperFrames com título higienizado, defaults de falha de caption com manifesto escrito, aligner com áudio+script e fallback de timings pelo título). Métricas pós-fatia: cx>8 **160→159**, len>50 **182→181**, EDD **89.3** (complexidade **80.3% PASS** — o eixo sai do FAIL; modularidade 73.5% ainda FAIL). Próximos pelo ranking: `youtube_publisher.upload_video` (cx40), `audio_mixer_master.create_procedural_foley_stem` (cx36), depois os bots.
- **Fatia 6 (2026-12-26)**: `youtube_publisher.upload_video` (cx40/len191) decomposto em `_run_compliance_gate` (bloqueio `BLOCKED_QUARANTINE` levanta `RuntimeError` antes de qualquer gravação; remediações substituem título/descrição), `_apply_algorithm_booster` (fill-only-missing na ordem chapters→localizations→dubbing→pinned, com uma única falha engolida), `_build_upload_record` + `_record_metadata` (shape dry/real preservado: compliance e `pinned_comment_preview[:120]` só no dry-run), `_build_upload_body` (truncamentos 100/5000/50, `parts` com/sem `,localizations`), `_execute_resumable_upload` (loop `next_chunk` com progresso), `_upload_thumbnail`/`_post_pinned_comment`/`_upload_caption_tracks` (falhas engolidas por etapa; `.srt` ausente ignorado) e `_dry_run_upload`; orquestrador cx4/len46. Precedido de 10 caracterizações novas (bloqueio sem histórico, remediação com `project_id` de stem truncado a 30, defaults `skip_qc`, booster nos três modos, body/parts/media kwargs exatos, falhas pós-upload engolidas, thumbnail ausente ignorada). Métricas pós-fatia: cx>8 **159→158**, len>50 **181→180**, EDD **89.3** (complexidade 80.7% PASS; modularidade 73.2% ainda FAIL). Próximos pelo ranking: `audio_mixer_master.create_procedural_foley_stem` (cx36), depois os bots.
- **Fatia 7 (2026-12-26)**: `audio_mixer_master.create_procedural_foley_stem` (cx36/len243) decomposto em `_resolve_foley_manifest` (explícito ou primeiro existente pilot→nolan→teaser), `_append_overlay_cue` (stamp tem prioridade sobre teletype), `_append_radar_glitch_cues`, `_append_camera_cue`, `_append_pause_or_impact_cue` (pausa tem prioridade sobre impact), `_build_scene_foley_cues`, `_try_library_foley_stem` (exceção única engolida com o mesmo warning; sucesso só com arquivo presente), `_write_wav_atomic` (tmp+replace compartilhado numpy/puro), `_add_foley_act` (janela/período/limiar/decaimento parametrizados dos 4 atos longos), `_render_foley_long_timeline`, `_render_foley_short_timeline`, `_try_numpy_foley_stem` (fronteira `<=45.0` e `except ImportError` preservados), `_foley_python_sample` e `_write_pure_python_foley_stem`; orquestrador cx3/len9. Precedido de 10 caracterizações novas (13 cues exatas com ordem/timestamp/gain em 4 cenas, `sub_riser` negativo quando `dur<2`, fallback em `success=False` e em exceção do construtor, skip por manifesto ausente e por `scenes` vazio, prioridade pilot>nolan via `DATA_DIR` monkeypatchado, amostras do alarme com tolerância de 2 LSB, timeline longa de 46s com frames/estéreo exatos, fallback puro com `sys.modules["numpy"]=None`). Métricas pós-fatia: cx>8 **158→157**, len>50 **180→179**, EDD **89.4** (complexidade 81.1% PASS; modularidade 73.6% ainda FAIL). Próximos pelo ranking: `dashboard.readers.delete_episode_data` (cx37, não-bot), depois os bots Playwright (`music_flow_bot` cx45, `runninghub_bot`).
- **Fatia 8 (2026-12-26; Fase 0 `/sysinit` na abertura)**: `dashboard.readers.delete_episode_data` (cx37/len129) decomposto em `_delete_path_entry` (unlink/rmtree com append incondicional pós-rmtree preservado), `_remove_episode_path` (`seen` antes da guarda `is_safe_asset_path`; symlink quebrado cai no `exists()` falso e nunca é removido, como antes), `_sweep_episode_dirs`, `_episode_sweep_plan` (os 6 grupos e os patterns `*.srt/*.json/*.txt` + `*` na ordem original, com os dirs derivados de `DATA_DIR` resolvidos no call-time para respeitar monkeypatch), `_is_episode_match`/`_without_episode` (str exata; dict por `video_id` **ou** `id`; resto mantido) e `_clean_daemon_state_for_episode` (sempre salva via `save_daemon_state`, exceção engolida com o mesmo warning); orquestrador cx4/len24. Precedido de 8 caracterizações novas (conjunto exato nos 6 grupos com dir rmtree e dedup entre OUTPUT/`DATA_DIR/output` alias, path fora de `DATA_DIR` pulado com daemon salvo mesmo assim, os dois casos de symlink, append com rmtree no-op, leitura do daemon explodindo, save incondicional sem matches). Colateral: `type: ignore[arg-type]` latente em `test_dashboard_operational_contracts.py:37`. Métricas pós-fatia: cx>8 **157→156**, len>50 **179→178**, EDD **89.5** (complexidade 81.3% PASS; modularidade 73.9% ainda FAIL). Próximos pelo ranking: bots Playwright (`music_flow_bot._run_human_playwright_flowmusic` cx45; `runninghub_bot.run_factory_bot` cx156 em fatia própria maior) e os não-bot restantes (`render_pilot_video.render_scene_video` cx32).
- **Fatia 9 (2026-12-26; Fase 0 `/sysinit` na abertura)**: `music_flow_bot._run_human_playwright_flowmusic` (cx45/len266) decomposto em `_resolve_flowmusic_state_file`, `_launch_flowmusic_page`, `_handle_flowmusic_login` (os três ramos originais com banner/`input()`/save e o `close()`+`False` sem headed), `_click_compose_button`, `_ensure_instrumental_mode`, `_find_sound_description_input` (log do Passo 3 antes da busca, como antes), `_type_sound_prompt`, `_capture_audio_response` + `_register_response_capture` (limiar `>30000` e exceção de `body()` engolida preservados), `_click_generate_button`, `_poll_audio_tag_download` (primeiro src http válido), `_poll_captured_audio` (rede antes da tag; janela de 90s) e `_finalize_captured_track` (conversão WAV com unlink+`False` em exit≠0); orquestrador cx5/len48, com `close()` por caminho e o `except` externo sem close explícito preservados. Precedido de 14 caracterizações novas com Playwright fake completo (módulo em `sys.modules`, página/contexto scriptados, `time.sleep`/`input`/`urlretrieve`/`subprocess.run`/`time.time` fakes): opts de launch e goto exatos, limiar do handler, login nos 3 modos, desc ausente, instrumental/prompt/compose, tag fallback, comando ffmpeg exato, timeout. Métricas pós-fatia: cx>8 **156→155**, len>50 **178→177**, EDD **89.7** (complexidade 81.7% PASS; modularidade 74.4% ainda FAIL). Nota de execução: a 1ª suíte completa repetiu o flake CHAOS-001 (`ResourceWarning` em `test_ai_engine_suite`) — verde isolado e na repetição. Próximos pelo ranking: bots RunningHub (`run_factory_bot` cx156 em fatia própria maior, `click_runninghub_execute` cx35, `cancel_runninghub_task` cx34) e o não-bot `render_pilot_video.render_scene_video` (cx32).
- **Fatia 10 (2026-12-26; Fase 0 `/sysinit` na abertura) — lote acelerado 1 (varredura de parâmetros)**: fórmula do eixo confirmada no `scorecard.py` do corporate-engineer — modularidade = conformes (≤5 params e ≤50 linhas, aninhadas inclusas) ÷ total; antes do lote: 631/848 conformes (133 só-por-tamanho, 40 só-por-parâmetros, 44 por ambos). `youtube_publisher`: DTOs `_ComplianceGateInputs`/`_BoosterMetadata`/`_UploadBodyInputs`/`_ResumableUploadRequest`/`_DryRunInputs`/`_UploadOptions`; helpers internos com 1–5 params e `upload_video` público como wrapper de compatibilidade (options-object novo + kwargs legados mapeados com `TypeError` para desconhecidos/conflito) sobre `_upload_video_with_options`. `generate_motion_assets`: `_JobSpec` frozen nos call-sites de plano e `_SceneWorkContext` nos 8 helpers de cena (o `__init__` público de 7 params ficou para lote próprio com shim). Resultado medido: conformes **631→647 (74,4%→76,1%)**, params-only **40→26**, EDD **90.0 Grade A** (complexidade 81.8% PASS; modularidade ainda FAIL a 3,9 pts do corte), cx>8/len>50 estáveis. Restam ~33 conversões a total constante (~24 decomposições com helpers conformes) para 80%. Próximos lotes acelerados: params-only restantes (`hyperframes_engine` 6 — plates de desenho com contexto próprio; `generate_pilot_audio` 5; `shorts_repurposer` internos 2; `_add_foley_act` 11p) e a varredura curta 51–60 linhas (30 funções, 1 extração cada), antes dos bots grandes.

- **Fatia 11 (2026-12-26; grill-v2 + plan-v2 executados)**: ADR-026 + plan-v2 DAG t1→t7 gerados (`docs/adr/ADR-026-imp0025-param-bundle-batch2.md`, `docs/plans/imp-0025-slice11-param-batch2-plan.md`), Gate 1 CONFIRM. Bundles internos (APIs públicas preservadas): hyperframes (`_PlateDrawContext`/`_TypographyStampContext`, 5), pilot_audio (`_SceneSynthesisInput`/`_SceneProcessContext`/`_IntroMasterContext`/`_IntroSynthesisRequest`/`_PipelineSummary`, 6 incl. `_process_scene`), shorts (`_TimingResolveRequest`/`_RepurposeRequest`, 2), audio_mixer (`_FoleyActSpec`, 1) = 14 alvos conformes. Regressão `run_pipeline` 47→51 linhas corrigida (41). Métrica: **76,1%→77,3%** (647→657/850), params-only 26→16, len-only 133, both 44. Suíte 655 passed + 3 skipped + 1 flake CHAOS-001 (rerun isolado verde). Restam ~23 conversões a 80%; próximos: params-only restantes (16) + varredura curta 51–60.
- **Fatia 12 (2026-12-27; Fase 0 `/sysinit` + Gate 1 CONFIRM + `staff-brief` na abertura)**: conversão dos 16 params-only restantes — bundles internos (`_UploadRecordInputs`, `_EngineExecutionRequest`, `_ProjectionRequest`), options-object com shim legado em 12 APIs/construtores (`_PreviewGateOptions`, `_RepurposeOptions`, `_KeyMomentsOptions` via `*args` posicional, `_ShotPlanOptions`, `_AutoFoleyOptions`, `_GradeOptions`, `_AlignOptions`, `_RenderJobInput` + `_RenderTrackerOptions`, `_MotionAssetOptions`, `_Cinetic/_NetflixEngineOptions`, `_ComposerOptions`) e 8 extrações de 51–52 linhas. APIs públicas preservadas (`options=` novo + kwargs legados; conflito/desconhecido = `TypeError`), contrato pinado em `tests/test_imp0025_slice12_contracts.py` (7 testes RED→GREEN). Métricas: modularidade **77,3% → 80,8% PASS** (657/850 → 709/878), params-only **16 → 0**, EDD **90.8 Grade A — 5/5 eixos PASS** (complexidade 82,1% PASS). **Critério de aceite atingido (eixos ≥80%, zero regressão) → IMP-0025 `IMPLEMENTED`.** Suíte completa **662 passed, 3 skipped**; ruff/mypy limpos nos alterados; secret scan PASS.

### 🔹 IMP-0026: Retornos `dict` nus restantes
- **Categoria**: `QUALITY` | **Status**: `IMPLEMENTED` (2026-12-28; 7 fatias, domínio priorizado; remanescente triado como protocolo/justificado)
- **Problema**: IMP-0013/ADR-022 concluiu a triagem nos bridges, mas o EDD ainda aponta 54+ retornos `dict` nus em `src/` (ex.: `daemon_darkfactory.load_state`, `generate_pilot_audio.run_pipeline`, `kokoro_fallback`).
- **Solução Proposta**: nova triagem arquivo a arquivo (domínio → DTO Pydantic frozen; protocolo/mapa → `dict` justificado), slices TDD por consumidor.
- **Critérios de Aceite**: eixo Strong Typing do EDD sem violações fora exceções documentadas no ADR-022.
- **Resolução (2026-12-28, fatias 1–7 / PRs #78–#84):** DTOs dict-compat para superfícies de domínio: `DaemonState` (daemon load/save), `KokoroInstructProfile`/`KokoroVoiceProfile` (kokoro_fallback), `PilotAudioPipelineResult` (generate_pilot_audio.run_pipeline), `MinimaxPendingPrompt` (runninghub queue), `ScreenplayItem` + `get_screenplays` (dashboard), `ApprovalQueueItem` + `get_approval_queue` (dashboard), `DarkFactoryT2VStats` (darkfactory_t2v.get_stats). Remanescente `dict[str, Any]` no `src/` é majoritariamente protocolo/wire/MCP/JSON-RPC, payloads externos, `to_dict()`/serialização ou mapas dinâmicos — mantidos como `dict` justificado conforme ADR-022 (ganho marginal baixo vs custo).

### IMP-0027: Modulos duplicados + export fantasma
- **Categoria**: `ARCHITECTURE` | **Status**: `VERIFIED` (2026-12-28 export fantasma; 2026-12-29 sobra DTO dedup concluida)
- **Problema**: `src/video/__init__.py` listava "research_engine" (modulo inexistente; real = `public_domain_research.py`). DTOs YouTube sobrepostos (`OutroAudit`/`SeriesPlaylistMetadata`/`CodecReadinessAudit`) estavam duplicados entre bridge e engine canonico.
- **Solucao**: remover export fantasma e explicitar donos canonicos; bridge re-exporta DTOs canonicos (single source of truth).
- **Criterios de Aceite**: `__all__` consistente; imports preservados; DTOs sobrepostos compartilhados por identidade.
- **Resolucao (2026-12-28)**: `__all__` trocado para `public_domain_research` + teste `tests/test_imp0027_exports.py`.
- **Resolucao (2026-12-29, sobra)**: `src/video/youtube_booster.py` importa/re-exporta os 3 DTOs de `src/youtube_algorithm_booster.py`; contrato `tests/test_imp0027_youtube_dto_dedup.py`; suite 680 passed/1 skipped.

### 🔹 IMP-0028: Módulos test-only sem consumidor
- **Categoria**: `ARCHITECTURE` | **Status**: `IMPLEMENTED` (2026-12-28; escopo conservador aprovado)
- **Problema**: `cinematography_dop.py`, `color_psychology.py`, `shot_cards.py` e `runninghub_foley_bot.py` sem consumidor em `src/` (só testes/`__all__`).
- **Solução Proposta**: decisão explícita por módulo: delegar do pipeline/remove testes órfãos ou arquivar módulo+testes juntos.
- **Critérios de Aceite**: nenhuma capability sem caminho de produção nem teste órfão mascarando não-uso.
- **Resolução (2026-12-28)**: removidos de `src/video/__all__` os 3 módulos de vídeo sem consumidor src (`cinematography_dop`, `color_psychology`, `shot_cards`) — módulos/testes preservados como biblioteca (não anunciados como superfície pública). `runninghub_foley_bot.py` mantido como bot standalone com contrato de freshness/teste de erro estruturado (não órfão de teste; não é import de runtime src). Contrato: `tests/test_imp0028_module_surface.py`.

### 🔹 IMP-0029: Reprodutibilidade do `requirements.txt`
- **Categoria**: `PORTABILITY` | **Status**: `IMPLEMENTED` (2026-12-28; branch fix/IMP-0029-requirements-repro)
- **Problema**: `-e "../corporate engineer"` (junction local) quebra fresh clone fora desta máquina; o CI filtra a linha (`ci.yml:34`), mas devs novos não.
- **Solução Proposta**: publicar/pinar `corporate-engineer` como dependência instalável (pacote/índice) ou mover o editable para `requirements-local.txt` documentado.
- **Critérios de Aceite**: `pip install -r requirements.txt` verde em clone limpo sem o repo irmão.

### 🔹 IMP-0030: Toolchain e probes de ambiente
- **Categoria**: `PORTABILITY` | **Status**: `VERIFIED` (2026-12-28; stale-closed com evidência)
- **Problema (histórico)**: (1) venv local py311 vs py312/CI e probe `.venv`; (2) `git`/`node` fora do PATH do shell; (3) doctor procurando ONNX em `models/` do workspace.
- **Evidência (2026-12-28, main):** `venv\Scripts\python.exe --version` = Python 3.12.15 (paridade com CI 3.12); `.venv` existe; `corporate-engineer sysinit` reportou Doctor HEALTHY 5/5 PASS + ONNX NLI PASS + MCP 27/27 PASS + fast gate PASS. Itens (2)/(3) são ambiente/OS ou repo irmão (`corporate-engineer`) — fora do escopo de código deste repo.
- **Critérios de Aceite**: atendidos no ambiente atual (doctor 5/5 PASS; paridade Python local×CI). Sem mudança de código.

### 🔹 IMP-0031: Higiene documental e artefatos versionados
- **Categoria**: `GOVERNANCE` | **Status**: `IMPLEMENTED` (2026-12-27; branch `fix/IMP-0031-hygiene`; plan-v2 executado — `docs/plans/imp-0031-hygiene-plan.md`, blast 10/10, DAG t1→t6)
- **Problema**: `docs/AUDIT_REPORT.md` (2026-11-16) superseded continua como documento corrente; JSONs regenerados a cada run estão trackeados e sujam todo diff (`stanislav_petrov.json`, `video_coverage_audit.json`, `sfx_manifest.json`); testes `test_sprint7–10_*` mantêm nomenclatura histórica.
- **Solução Proposta**: arquivar/marcar o AUDIT_REPORT como histórico, decisão explícita de untrack dos JSONs gerados (com `.gitignore` correspondente) e rename dos testes de sprint para domínios.
- **Critérios de Aceite**: `git status` limpo após execução completa do pipeline; nenhum doc superseded apresentado como atual.
- **Resolução (2026-12-27)**: 18 JSONs gerados fora do tracking via `git rm --cached` (trio explícito + 6 `*self_certification_manifest.json` + `darkfactory_daemon_state.json` + filas `google_veo/minimax_t2v` + `compliance_report.json` + `research_dossiers/` + `knowledge_audits/`), com padrões explícitos no `.gitignore` pinados em `test_ci_workflow.py` (RED→GREEN) e remoção da exceção `!data/sfx/sfx_manifest.json` (manifesto deriva dos SFX locais, eles próprios fora do repo); permanecem trackeados apenas `data/templates/` e `data/workflows/`. AUDIT_REPORT arquivado em `docs/history/AUDIT_REPORT_2026-11-16.md` com banner superseded. Renames: `test_documentary_sync`, `test_foley_and_reverse`, `test_storyboard_and_monetization`, `test_shorts_and_captions`. Suíte completa **663 passed, 3 skipped** com status limpo de JSONs ao final; clone limpo simulado (arquivos fora do disco) **128 passed** nas consumidoras.

### 🔹 IMP-0032: Required checks + ratchet que não se auto-pula
- **Categoria**: `GOVERNANCE` | **Status**: `IMPLEMENTED` (2026-12-26; proteção ativa via API + ADR-025) | **Branch**: `fix/IMP-0032-required-checks-ratchet`
- **Problema**: no PR #58 o auto-merge mergeou 7s após o CI iniciar (`mergedAt` 02:53:28Z vs. conclusão 02:55:40Z) porque a `main` não tinha required checks; agravante: os steps bloqueantes de ruff/mypy por diff foram **pulados** (`count=0`) porque o step de coleta usava `git fetch origin main --depth=1` + `origin/main...HEAD` (sem merge-base no clone shallow) com `|| true` mascarando falhas.
- **Solução**: (1) branch protection na `main` via API — PR obrigatório, check `Quality gates (diff ratchet)` obrigatório, force-push/deleção desabilitados (config no ADR-025); (2) coleta do diff a partir do base SHA do evento (`github.event.pull_request.base.sha || github.event.before`) sobre o histórico `fetch-depth: 0`, com `git cat-file -e` falhando alto se o base sumir — nunca diff vazio silencioso. Contratos pinados em `test_ci_workflow.py`.
- **Critérios de Aceite**: proteção ativa conferida via GET; PR de entrega mergeando **depois** da conclusão verde do CI (provado por `mergedAt` > fim do run) com os steps de ratchet executando (não pulados).
