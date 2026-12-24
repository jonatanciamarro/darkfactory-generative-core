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
| `IMP-0001` | Detecção Automática do `.venv` no `stack_detector.py` | `AUTOMATION` | Baixa (S) | `IMPLEMENTED` | `2026-11-19` |
| `IMP-0002` | Circuit Breaker e Reconexão com Backoff no `RemoteMCPSSEClient` | `RELIABILITY` | Média (M) | `IMPLEMENTED` | `2026-11-19` |
| `IMP-0003` | Script de Hook `SessionStart` com Injeção de Contexto Corp-Pipeline | `AUTOMATION` | Baixa (S) | `IMPLEMENTED` | `2026-11-19` |
| `IMP-0004` | Cache de Indexação AST Baseado em Hash SHA-256 de Conteúdo | `EFFICIENCY` | Média (M) | `IMPLEMENTED` | `2026-11-19` |
| `IMP-0005` | Exportação de Diagramas Mermaid Dinâmicos a partir da CLI `dag` | `CAPABILITY` | Baixa (S) | `IMPLEMENTED` | `2026-11-19` |
| `IMP-0006` | Motor Nativo de Mutation Testing via AST para Validação de Testes AI | `QUALITY` | Média (M) | `IMPLEMENTED` | `2026-11-20` |
| `IMP-0007` | Evaluation-Driven Development (EDD) & Scorecard Semântico | `GOVERNANCE` | Média (M) | `IMPLEMENTED` | `2026-11-20` |
| `IMP-0008` | Code GraphRAG & Análise de Blast Radius / Impacto de Mudanças | `EFFICIENCY` | Média (M) | `IMPLEMENTED` | `2026-11-20` |
| `IMP-0009` | OpenTelemetry Agent Tracing & Span Telemetry (OTel LLMOps) | `OBSERVABILITY` | Média (M) | `IMPLEMENTED` | `2026-11-20` |
| `IMP-0010` | Surgical TDD Runner Integrado ao Git Diff & Blast Radius | `EFFICIENCY` | Baixa-Média (S-M) | `IMPLEMENTED` | `2026-11-20` |
| `IMP-0011` | MCP Enterprise Hub & Tool Multiplexer (.mcp.json pools) | `INTEGRATION` | Média (M) | `IMPLEMENTED` | `2026-11-20` |
| `IMP-0012` | AST Auto-Refactor & Self-Healing Fixer (Auto-Remediação) | `AUTOMATION` | Média-Alta (M-L) | `IMPLEMENTED` | `2026-11-20` |
| `IMP-0013` | Contratos Fortemente Tipados Pydantic v2 nos Retornos de `ai_engine_suite.py` | `QUALITY` | Média (M) | `IMPLEMENTED` (9 slices; PRs #18, #20–#28) | `2026-11-20` |
| `IMP-0014` | Redução da Complexidade Ciclomática e Modularização de `StoryValidator` | `ARCHITECTURE` | Média (M) | `IMPLEMENTED` (helpers por estágio; C901/PLR0912/PLR0915 zerados) | `2026-11-20` |
| `IMP-0015` | Integração do DAG Orchestrator com Checkpoints de Recuperação no `run_pilot_pipeline.py` | `RELIABILITY` | Média (M) | `IMPLEMENTED` (`--resume`/`--fresh` + checkpoint store) | `2026-11-20` |
| `IMP-0016` | Portabilidade, CI/CD & Hardening de Portfólio (`DF-GH-01`: Blocos A–D) | `ARCHITECTURE` | Média (M) | `IMPLEMENTED` (A: dev tooling `requirements-dev.txt` + `pyproject.toml`; B: CI ratchet, ADR-023; C: README sync + `.gitignore`, PR #32; D: CORS + venv multiplataforma + testes comportamentais, ADR-024) | `2026-11-26` |
| `IMP-0017` | Correção de 3 nomes indefinidos (`F821`) detectados no baseline estático | `QUALITY` | Baixa (S) | `IMPLEMENTED` (PR #35) | `2026-12-21` |
| `IMP-0018` | Wiring do executor LLM no Swarm (`AGENT_EXECUTED` real) | `INTEGRATION` | Média (M) | `IMPLEMENTED` (config OpenRouter; 2/2 AGENT_EXECUTED) | `2026-12-21` |
| `IMP-0019` | Launcher MCP portátil sem Node (venv Python relativo ao workspace) | `PORTABILITY` | Baixa (S) | `IMPLEMENTED` (PR #41 antecedente: caminho absoluto do Node) | `2026-12-23` |
| `IMP-0020` | Resolvedor central de executáveis (PATH-independente) + probe via `ffmpeg -i` | `PORTABILITY` | Média (M) | `IMPLEMENTED` | `2026-12-23` |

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
