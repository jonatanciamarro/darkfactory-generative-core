# Guia Detalhado para Agentes de IA — DarkFactory

> **LEITURA OBRIGATÓRIA (ANTES DE QUALQUER COISA NA FASE 0)**
> Este documento deve ser lido **antes de qualquer ação** do agente: antes da Fase 0, antes de
> planejar, entrevistar, editar código, rodar comandos de produção ou chamar ferramentas.
> Ordem mínima de boot: **ler este guia → ler `state.md` → ler `AGENTS.md` → só então iniciar a Fase 0**.
>
> Este é o guia do **domínio DarkFactory** (fábrica de documentários). Ele não substitui o guia do
> framework de engenharia `corporate-engineer` (repo irmão em `E:\projcts\corporate engineer\docs\AI_AGENT_GUIDE.md`),
> que descreve as ferramentas de governança (FSM, audits, MCP corporativo) usadas aqui.

---

## 0) Regra de operação padrão: automático, proativo e fail-closed

O DarkFactory foi desenhado para ser operado por agentes com automação por padrão. O agente não
deve depender de "lembrar" guardas: hooks, gates, auditorias, MCP e registries mantêm o fluxo
conectado.

**Padrão esperado (default):**
- **Conectado**: todo módulo/tool novo deve entrar na cadeia real (contrato → export → CLI/MCP →
  registro → wiring/reachability → disparo vivo).
- **Read-only por default**: na superfície de agentes (ADR-028), apenas tools `READ_ONLY` rodam
  sem flag; mutação local ou externa exige `allow_mutations=True` explícito.
- **Automático**: hooks de sessão/ferramenta/encerramento disparam sozinhos no harness; pre-flight,
  secret scan e testes têm comandos próprios (seção 5 e 10).
- **Proativo**: antecipar risco (blast radius, path traversal, credenciais, timeout de provedor
  externo) antes de pedir confirmação.
- **Zero-quota first**: o perfil default é `zero_quota` (ADR-027). Provedores com cota (Google Flow,
  RunningHub, Flow Music/Suno) e publicação externa são **opt-in manual** (`hybrid_premium`).
- **Sem teatro**: nunca declarar entrega/conclusão sem evidência real (teste, diff, saída de
  comando). Nunca pular Gate 1/Gate 2.

**Fontes canônicas:**
- Guia operacional do domínio (este arquivo): `docs/AI_AGENT_GUIDE.md`
- Decisão arquitetural da superfície agent-native: `docs/adr/ADR-028-agent-native-surface.md`
- Plano em fatias do ticket atual: `docs/plans/imp-0036-agent-native-surface-plan.md`
- Regras do repositório: `AGENTS.md` (espelhado em `CLAUDE.md` e `GEMINI.md`)
- Estado vivo da sessão: `state.md` (ler no início, atualizar no fim)
- Contexto arquitetural: `PROJECT_CONTEXT.md`
- Workflow executável do pipeline: `.agents/workflows/corp-pipeline.md`
- Skill do pipeline: `.agents/skills/corp-pipeline/SKILL.md`
- Registries de orquestração: `.agents/orchestration/`
- Backlog de melhorias: `.agents/orchestration/improvement-backlog.md`
- ADRs do domínio: `docs/adr/`
- Harness corporativo (CLI/MCP `corporate-engineer`): configurado em `.opencode/opencode.json`

---

## 1) O que é o DarkFactory

Fábrica autônoma de cinema documental para YouTube: pesquisa grounded, roteiro não-linear
(Nolan), geração visual dual-engine, motion graphics por código (Cinetic/HyperFrames/Argon),
narração e sound design (4 stems, -14 LUFS EBU R128), render/assembly, shorts 9:16, QA editorial
e conformidade, e distribuição algorítmica (pacote YouTube). O dashboard web (FastAPI `:8502`)
é o estúdio humano; o `run_pilot_pipeline.py` é o orquestrador CLI da esteira.

Modos de produção (ADR-027):
- `zero_quota` (default): offline-first, sem consumo de cota — Kokoro/Edge-TTS local, mídia
  pública/PD + stock royalty-free, motion por código, SFX local/procedural.
- `hybrid_premium` (opt-in manual): CosyVoice 3, Google Flow (Omni Flash / Veo 3.1), Flow
  Music/Lyria, RunningHub quando explicitamente habilitado e com cota.

---

## 2) Inventário completo do projeto (o que existe)

> Inventário baseado na estrutura real do repositório. Use-o como mapa de descoberta antes de
> criar qualquer coisa nova.

### 2.1 Orquestrador principal e entrypoints

| Caminho | Papel |
|---|---|
| `run_pilot_pipeline.py` | Orquestrador CLI da esteira. `--step`: `auth`, `direct`, `research`, `flow`, `tts`, `tts-local`, `master`, `sound`, `motion`, `video`, `editorial-qa`, `shorts`, `qc`, `boost`, `publish`, `all`, `all-local`. `--phase`: `auth`, `research`, `script`, `visual`, `audio`, `video`, `render`, `assembly`, `all`. |
| `run.bat` | Wrapper Windows para o orquestrador. |
| `run_dashboard.bat` | Inicialização 1-clique do Cinema Dashboard (`:8502`). |
| `src/dashboard/app.py` | Aplicação FastAPI do Cinema Dashboard (27 rotas HTTP GET/POST/DELETE, SPA servida em `/`). |
| `src/pipeline_checkpoints.py` | Checkpoints de recuperação do pipeline (IMP-0015 / ADR-025). |

### 2.2 Motores de domínio — `src/`

| Área | Módulos principais |
|---|---|
| Pesquisa & roteiro | `src/research_engine.py`, `src/nolan_director.py`, `src/nolan_multi_act.py`, `src/topic_generator.py`, `src/fact_check_gate.py`, `src/video/public_domain_research.py`, `src/video/story_validator.py`, `src/video/storyboard_compiler.py`, `src/video/knowledge_distiller.py`, `src/video/master_knowledge.py` |
| Voz, áudio & trilha | `src/generate_pilot_audio.py`, `src/cosyvoice_master.py`, `src/kokoro_fallback.py`, `src/audio_mixer_master.py`, `src/production_mix.py`, `src/runninghub_foley_bot.py`, `src/music_flow_bot.py`, `src/video/voice_router.py`, `src/video/voice_aligner.py`, `src/video/voice_engine.py`, `src/video/audio_engine.py`, `src/video/foley_library.py`, `src/video/hybrid_foley_engine.py`, `src/video/sfx_manager.py`, `src/video/minimax_music_engine.py` |
| Motion & vídeo | `src/generate_motion_assets.py`, `src/video/motion_brief_compiler.py`, `src/video/motion_contracts.py`, `src/video/motion_adapters.py`, `src/video/cinetic_episode_motion.py`, `src/video/cinetic_teaser_assembler.py`, `src/video/hyperframes_engine.py`, `src/video/argon_documentary_motion.py`, `src/video/netflix_investigative_motion.py`, `src/video/render_progress.py`, `src/video/motion_qa.py`, `src/render_pilot_video.py`, `src/video/ffmpeg_processor.py`, `src/video/otio_exporter.py`, `src/video/pacing_analyzer.py`, `src/video/kinetic_captions.py`, `src/video/map_animator.py`, `src/video/tactical_graphics.py`, `src/video/svg_deconstructor.py`, `src/video/video_inventory.py`, `src/video/video_reverse_engineer.py` |
| QA editorial & compliance | `src/editorial_qa_gate.py`, `src/video/editorial_qa.py`, `src/fact_check_gate.py`, `src/youtube_compliance_qc.py`, `src/video/youtube_booster.py`, `src/video/ep001_slice_contracts.py` |
| Distribuição & crescimento | `src/shorts_generator.py`, `src/video/shorts_repurposer.py`, `src/youtube_algorithm_booster.py`, `src/youtube_publisher.py` |
| Automação, RPA & suporte | `src/ai_engine_suite.py`, `src/google_flow_bot.py`, `src/auth_gate.py`, `src/daemon_darkfactory.py`, `src/executable_resolver.py`, `src/mcp/google_flow_server.py`, `src/factory/runninghub_bot.py`, `src/factory/seedvr_upscaler.py`, `src/factory/stealth_profile.py` |

> Motion Brief Compiler (ADR-027): `src/video/motion_brief_compiler.py` compila roteiro/shotlist
> em `EpisodeMotionPlan` (`src/video/motion_contracts.py`) e é **default ON** no Step 3.5
> (`generate_motion_assets.py`).

### 2.3 Dashboard — `src/dashboard/`

| Arquivo | Papel |
|---|---|
| `src/dashboard/app.py` | Rotas FastAPI (`/api/status`, `/api/screenplays`, `/api/approval-queue`, `/api/quarantine`, `/api/run-phase`, `/api/topics/suggestions`, `/api/daemon-control`, `/api/stream-logs` SSE, `/api/media/*`, etc.). |
| `src/dashboard/readers.py` | Leitores de dados e agregadores de estado. |
| `src/dashboard/runner.py` | Execução de processos e streaming SSE de tarefas. |
| `src/dashboard/schemas.py` | Schemas Pydantic do dashboard. |

### 2.4 Superfície agent-native (ADR-028)

| Item | Estado atual |
|---|---|
| Contratos de tool | **Existem (Fatia 1)**: `src/agent_surface/__init__.py` e `src/agent_surface/contracts.py` — `ToolSpec`, `ToolResult`, `ToolError`, `ToolCatalog`, enums `ToolDomain`, `SideEffect`, `ToolErrorCode`, helpers `tool_ok`, `tool_error`, `SCHEMA_VERSION = "1.0"`. |
| MCP Google Flow | **Existe, hardened e registrado (Fatia 3)**: `src/mcp/google_flow_server.py` (server `darkfactory-google-flow`, stdio JSON-RPC 2.0, MCP 2024-11-05) expõe 5 tools: `flow_audit_inventory`, `flow_get_pending_scenes`, `flow_generate_scene`, `flow_sync_clips`, `flow_sync_studio`. Tools mutáveis exigem `allow_mutations=true` (ou `dry_run=true` na geração); diretórios de escrita são confinados (`src/agent_surface/mcp_runtime.py`) e há timeout opcional via `DARKFACTORY_FLOW_MCP_TIMEOUT_SEC`. |
| MCP `corporate-engineer` | **Registrado no OpenCode** (`.opencode/opencode.json`, via `.agents/plugins/corporate-engineer/launch_mcp.py`): 27 tools de engenharia/governança. |
| CLI de domínio | **Existe (Fatia 2)**: `src/darkfactory_cli/` (entrypoint `python -m src.darkfactory_cli`) com `system doctor`, `pipeline steps`, `pipeline run` e `qa editorial`; `--format json` (envelope `ToolResult`), `--dry-run`, `--allow-mutations` e exit codes estáveis. `pipeline run` delega ao `run_pilot_pipeline.py`. |
| MCP server `darkfactory` | **Existe (Fatia 3)**: `src/mcp/darkfactory_server.py` (server `darkfactory-agent-surface`) expõe as mesmas 4 tools do `CommandRegistry` com envelope `ToolResult`, gate de mutação e `allow_mutations` injetado no schema; runtime compartilhado em `src/agent_surface/mcp_runtime.py`. |
| Wiring/reachability do domínio | **Planejado (Fatia 4)**: auditoria dedicada e registries sincronizados. |

> O agente já pode operar via CLI agent-native (`src/darkfactory_cli/`); o `run_pilot_pipeline.py`,
> o Dashboard (HTTP) e os scripts de `scripts/` continuam como superfícies legadas válidas.

### 2.5 Hooks de ciclo de vida — `.agents/hooks.json`

| Grupo | Evento | Script | Função |
|---|---|---|---|
| `corp-pipeline-orchestrator` | `SessionStart` | `.agents/orchestration/hooks/run_hook.py session_start` | Injeção/validação de contexto inicial. |
| `corp-pipeline-orchestrator` | `PreInvocation` | `.agents/orchestration/hooks/run_hook.py proactive_advisor` | Orientação proativa antes da execução. |
| `corp-pipeline-orchestrator` | `PreToolUse` (`write_file\|edit_file`) | `.agents/orchestration/hooks/run_hook.py pre_tool_security_guard` | Guarda de segurança pré-escrita (fail-closed). |
| `corp-pipeline-orchestrator` | `PostToolUse` (`write_file\|edit_file`) | `.agents/orchestration/hooks/run_hook.py post_tool_auto_healer` | Normalização/auto-healing pós-edição. |
| `corp-pipeline-orchestrator` | `Stop` | `.agents/orchestration/hooks/run_hook.py session_turnover_gate` | Gate de turnover/estado antes de encerrar. |
| `session-welcome` | `SessionStart` | `.agents/scripts/session_start.py` | Boas-vindas/contexto de sessão. |
| `auto-error-recovery` | `PostToolUse` (`run_command`) | `.agents/scripts/post_command_check.py` | Checagem pós-comando. |
| `keep-alive` | `Stop` | `.agents/scripts/stop_gate.py` | Gate de encerramento. |

Scripts de apoio em `.agents/orchestration/hooks/`: `run_hook.py`, `session_start.py`,
`proactive_advisor.py`, `pre_tool_security_guard.py`, `post_tool_auto_healer.py`,
`session_turnover_gate.py`, `pr_link_generator.py` (utilitário offline para link/estado de PR).

### 2.6 Harnesses e integrações

| Harness | Configuração no repo | Observação |
|---|---|---|
| OpenCode | `.opencode/opencode.json`, `.opencode/commands/sysinit.md`, `.opencode/plugins/corp-pipeline/index.js` | MCPs `corporate-engineer`, `darkfactory` e `darkfactory-google-flow` registrados; caminho do Python aponta para `venv` (Windows). |
| Claude Code / clientes compatíveis com `.mcp.json` | `.mcp.json` (raiz), `.claude/settings.json`, `.claude/commands/sysinit.md` | `.mcp.json` registra `darkfactory` e `darkfactory-google-flow`; hooks completos em `.claude/settings.json` (usa `.venv` + fallbacks). |
| Codex | `.codex/hooks.json`, `.codex/config.toml` | Hooks + `[mcp_servers.darkfactory]` / `[mcp_servers.darkfactory-google-flow]` no `config.toml` (confiança do projeto necessária). |
| Antigravity / outros clientes MCP | `.agents/mcp_config.json` | `context7` + `darkfactory` + `darkfactory-google-flow`. |
| Compartilhado | `.agents/hooks.json`, `.agents/plugins/corporate-engineer/launch_mcp.py`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` | Hooks/instruções comuns. |

### 2.7 Skills, agentes e workflows

- `.agents/skills/`: 160 diretórios de skills (corpus herdado do ECC/framework + skills do domínio
  como `corp-pipeline`, `grill-v2`, `plan-v2`, `darkfactory-*`, `cinetic`).
- `.agents/workflows/`: 102 workflows `.md` (slash commands).
- `.agents/agents/`: 73 definições de agentes (ex.: `.agents/agents/architect.md`,
  `.agents/agents/nolan-director.md`, `.agents/agents/python-reviewer.md`).
- Curadoria e roteamento: `.agents/orchestration/skills-registry.md`,
  `.agents/orchestration/workflow-registry.md`, `.agents/orchestration/agent-registry.md`.

### 2.8 Registries de orquestração — `.agents/orchestration/`

`capability-registry.md`, `agent-registry.md`, `skills-registry.md`, `workflow-registry.md`,
`tool-registry.md`, `integration-registry.md`, `improvement-backlog.md`.

> Nota: alguns registries foram herdados do framework e têm drift conhecido (ex.: sintaxe de
> `gate-advise`). A sincronização com o inventário real do DarkFactory é escopo da Fatia 4.

### 2.9 Scripts operacionais — `scripts/` e `.agents/skills/corp-pipeline/scripts/`

| Script | Papel |
|---|---|
| `scripts/audit_codebase_freshness.py` | Auditoria de frescor arquitetural (Zero-Zombie). |
| `scripts/render_evidence_board_motion.py` | Renderizador cinético do quadro de evidências (Cinetic, zero-quota). |
| `scripts/qa_frame_audit.py` | Auditoria de frames de QA. |
| `.agents/skills/corp-pipeline/scripts/stack_detector.py` | Detecta stack e comandos de teste/lint/typecheck. |
| `.agents/skills/corp-pipeline/scripts/secret_scanner.py` | Scanner de segredos hardcoded. |
| `.agents/skills/corp-pipeline/scripts/pr_automator.py` | Fluxo de PR (branch, commit, push, PR) no Gate 2/Fase 5. |
| `.agents/skills/grill-v2/scripts/grill_analyzer.py` | Gera ADR/contrato na Fase 1. |
| `.agents/skills/plan-v2/scripts/plan_engine.py` | Gera plano DAG/blast radius na Fase 1. |

### 2.10 Governança, testes e dados

- `tests/`: mais de 100 arquivos de teste pytest (`slow` marker para E2E/medições; CI roda `-m "not slow"`).
- `.github/workflows/ci.yml`: pipeline de CI; `.github/PULL_REQUEST_CORP_PIPELINE.md`: template de PR.
- `docs/adr/`: ADRs (ex.: `docs/adr/ADR-021-ai-engine-suite-pydantic-dtos.md`,
  `docs/adr/ADR-022-dict-triage-domain-vs-protocol.md`,
  `docs/adr/ADR-027-zero-quota-offline-first-production-mode.md`).
- Runbooks: `docs/runbook-zero-quota.md`, `docs/editorial-qa-gate.md`.
- `state.md`: estado vivo da sessão.
- `data/`: artefatos de produção (áudio, broll, final, processed, quarantine, subtitles, etc.).
- `.env` / `.env.example`: credenciais e configuração local (**nunca** versionar `.env` nem
  expor valores em logs/respostas).

---

## 3) Mapa rápido por caminho

| Caminho | Função |
|---|---|
| `src/agent_surface/` | Contratos agent-native (ADR-028): `ToolSpec`, `ToolResult`, `ToolError`, `ToolCatalog`. |
| `src/mcp/` | MCP servers stdio (hoje `google_flow_server.py`; server `darkfactory` na Fatia 3). |
| `src/dashboard/` | FastAPI Cinema Dashboard (`:8502`). |
| `src/video/` | Motores de motion, vídeo, áudio, foley, QA e distribuição. |
| `src/` | Motores de pipeline (research, roteiro, áudio, render, publisher, QA). |
| `run_pilot_pipeline.py` | Orquestrador CLI da esteira. |
| `scripts/` | Utilitários operacionais e auditorias. |
| `tests/` | Suíte pytest (contratos, integração, pipeline). |
| `.agents/` | Skills, workflows, agentes, hooks, registries, plugins. |
| `.opencode/`, `.claude/`, `.codex/` | Adaptações por harness. |
| `docs/` | ADRs, planos, PRs, runbooks e este guia. |
| `state.md` | Continuidade de sessão e branch ativa. |

---

## 4) Modelo mental: como o agente deve operar

```mermaid
flowchart TD
    A[Ler AI_AGENT_GUIDE + state.md + AGENTS.md] --> B["Fase 0: 0.a refiner -> 0.b sysinit/contexto -> 0.c gate-advise"]
    B --> C["Fase 1: Discovery + ADR (grill-v2) + Plano DAG (plan-v2)"]
    C --> D["1.5-1.7 Dialectic (MEDIUM/HIGH): Red Team -> Transcendence -> Re-Verify"]
    D -->|VERIFIED/BYPASSED| E{Gate 1 humano}
    E -->|DENY/REPROMPT| C
    E -->|CONFIRM| F["Fase 2: TDD RED (testes falhando pelo motivo esperado)"]
    F --> G["Fase 3: Implementacao minima GREEN"]
    G --> H["Fase 4: Pre-Flight (ruff, mypy, secret scanner, pytest, audit)"]
    H -->|falhou| G
    H -->|passou| I{Gate 2 humano}
    I -->|DENY| G
    I -->|CONFIRM| J["Fase 5: branch + commit convencional + push + PR"]
    J --> K["Fase 6: state.md + backlog (com consentimento)"]
```

**Princípios operacionais (não negociáveis):**
- Sempre entrar pelo `corp-pipeline` (fases 0–6).
- Ler este guia + `state.md` + `AGENTS.md` antes da Fase 0.
- **Shift-Left TDD**: teste falhando antes da implementação.
- **Pydantic v2 + tipagem**: DTOs imutáveis na fronteira; sem `dict` solto fora de envelopes
  de protocolo (ADR-022).
- **Pre-flight obrigatório** antes de declarar entrega.
- **Gates humanos**: Fase 1 termina em Gate 1; entrega termina em Gate 2. Nunca pular.
- **Zero push/commit na `main`**: criar branch `feat/<ticket>-<slug>` ou `fix/<ticket>-<slug>`.
- **Sem mudanças não solicitadas**: registrar `[CORP-PIPELINE / IMPROVEMENT DETECTED]` e só
  salvar no backlog com consentimento.
- **Conventional Commits** (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`).
- **Push antes do link de PR** (nunca gerar URL que retorne 404).

---

## 5) O ciclo corporativo (Fase 0 → Gate 2) com comandos reais

### Fase 0 — Context Init (obrigatória)

```powershell
# 0.b Wake-up multi-harness: reconcilia state.md/Git, doctor, ONNX NLI, MCP handshake e fast gate
venv\Scripts\corporate-engineer.exe sysinit --format markdown

# 0.a Refino de prompt (quando útil)
venv\Scripts\corporate-engineer.exe prompt refine "<pedido>" --workspace . --format markdown

# 0.c Parecer Staff+ para Gate 1 (tópico posicional; flag correta é --gate, NÃO --phase)
venv\Scripts\corporate-engineer.exe gate-advise "<tópico>|" --gate GATE_1 --ticket IMP-XXXX --risk-level HIGH

# Brief pedagógico do risco
venv\Scripts\corporate-engineer.exe staff-brief "<tema>" --risk-level HIGH --format markdown

# Diagnóstico/auto-reparo do ambiente quando necessário
venv\Scripts\corporate-engineer.exe doctor --fix
```

### Fase 1 — Discovery, Contratos e Plano

```powershell
# 1.2 ADR/contrato determinístico (revisar/subscrever com decisões reais depois)
venv\Scripts\python.exe .agents\skills\grill-v2\scripts\grill_analyzer.py `
  --demand "<TICKET>: <descricao>" --adr-number <NNN> --slug <slug> `
  --workspace . --out docs\adr\ADR-<NNN>-<slug>.md

# 1.3 Plano DAG / blast radius / TDD seeds
venv\Scripts\python.exe .agents\skills\plan-v2\scripts\plan_engine.py `
  --slug <ticket-slug> --target-files "<a,b,c>" --workspace . `
  --out docs\plans\<ticket-slug>-plan.md

# 1.5-1.7 Dialético adversarial (obrigatório em MEDIUM/HIGH)
venv\Scripts\corporate-engineer.exe dialectic "<escopo validado>" --risk-level HIGH --format markdown --evidence-from-git
```

> O gerador automático de plano pode incluir ruído (`.venv`, caches). Cure o documento manualmente
> antes do Gate 1. Em seguida, **pare no Gate 1** e aguarde `proceed`/`sim` explícito.

### Fase 2 — Shift-Left TDD (RED)

```powershell
venv\Scripts\python.exe .agents\skills\corp-pipeline\scripts\stack_detector.py
# escrever testes de contrato/caos primeiro
venv\Scripts\python.exe -m pytest tests\<teste_alvo>.py -q
```

### Fase 3 — Implementação cirúrgica (GREEN)

Implementar o mínimo para o teste alvo passar. Auto-recuperação cirúrgica com teto de **3
tentativas**; se persistir, parar e reportar o diagnóstico.

### Fase 4 — Pre-Flight / Auditoria local

```powershell
venv\Scripts\python.exe -m ruff check .
venv\Scripts\python.exe -m mypy .
venv\Scripts\python.exe .agents\skills\corp-pipeline\scripts\secret_scanner.py .
venv\Scripts\python.exe -m pytest -q
venv\Scripts\corporate-engineer.exe audit
```

### Gate 2 — Aprovação humana final

Apresentar diff resumido, evidências reais (pytest/ruff/mypy/secret scan/audit), riscos
residuais, rollback e parecer:

```powershell
venv\Scripts\corporate-engineer.exe gate-advise "<tópico>|" --gate GATE_2 --ticket IMP-XXXX --risk-level MEDIUM --audit-passed
venv\Scripts\corporate-engineer.exe staff-brief "<tema>"
```

**Pare e aguarde confirmação.** Só então Fase 5: commit convencional na feature branch,
`git push -u origin <branch>` e PR (template `.github/PULL_REQUEST_CORP_PIPELINE.md`). Fase 6:
atualizar `state.md` (incluindo `Branch Ativa`) e registrar melhorias no backlog apenas com
consentimento.

---

## 6) Contratos da superfície agent-native (ADR-028)

Pacote: `src/agent_surface/contracts.py` (exportado em `src/agent_surface/__init__.py`).

| Contrato | Garantia |
|---|---|
| `ToolSpec` | Congelado (`frozen=True`), rejeita campos extras, nome snake_case (`TOOL_NAME_PATTERN`), `description` não vazia, `input_schema` JSON Schema com `type="object"` e `properties`. |
| `SideEffect` | `READ_ONLY` / `LOCAL_WRITE` / `EXTERNAL_ACTION`; propriedades `mutating` e `needs_mutation_opt_in` (apenas `READ_ONLY` não exige opt-in). |
| `ToolSpec.from_model` | Deriva `input_schema` de um modelo Pydantic v2 (rejeita não-BaseModel com `TypeError`). |
| `ToolSpec.to_mcp_tool` | Serializa item de `tools/list` do MCP com `annotations` (`readOnlyHint`, `destructiveHint`, `openWorldHint`). |
| `ToolError` / `ToolErrorCode` | Códigos estáveis (`invalid_input`, `not_allowed`, `not_found`, `conflict`, `timeout`, `upstream_error`, `internal_error`); códigos determinísticos não podem ser `retryable=True`. |
| `ToolResult` | Congelado; `ok=True` nunca carrega erro; `ok=False` exige erro e proíbe `data`. `to_envelope()` devolve JSON com ordem de chaves fixa e `schema_version = "1.0"`. |
| `ToolCatalog` | Sem nomes duplicados; `names()` e `to_mcp_tools()` em ordem alfabética determinística. |
| Helpers | `tool_ok(tool, data=None)` e `tool_error(tool, code, message, retryable=False, details=None)`. |

Exemplo de uso:

```python
from pydantic import BaseModel, ConfigDict

from src.agent_surface import (
    SideEffect,
    ToolCatalog,
    ToolDomain,
    ToolErrorCode,
    ToolSpec,
    tool_error,
    tool_ok,
)


class ResearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    episode_code: str


spec = ToolSpec.from_model(
    name="research_run",
    description="Executa a pesquisa grounded de um episódio.",
    domain=ToolDomain.RESEARCH,
    side_effect=SideEffect.LOCAL_WRITE,
    model=ResearchRequest,
)
assert spec.needs_mutation_opt_in is True

catalog = ToolCatalog(tools=(spec,))
ok_envelope = tool_ok("research_run", {"episode_code": "EP001"}).to_envelope()
blocked_envelope = tool_error(
    "research_run",
    ToolErrorCode.NOT_ALLOWED,
    "mutação exige allow_mutations=True",
).to_envelope()
```

Regras de consumo pelas Fatias 2/3:
- Toda tool declara `ToolSpec` e retorna `ToolResult` (nunca lança exceção crua para o agente).
- `SideEffect` não `READ_ONLY` só executa com `allow_mutations=True`; caso contrário
  `ToolResult` com `error.code = not_allowed`.
- Códigos determinísticos (`invalid_input`, `not_allowed`, `not_found`, `conflict`) nunca são
  retryable; falhas transitórias usam `timeout`/`upstream_error`/`internal_error`.
- Saída JSON sempre pelo envelope (`to_envelope()`), com ordem de chaves estável.

### 6.1 CLI de domínio (Fatia 2, entregue)

Código: `src/darkfactory_cli/app.py` (parser), `src/darkfactory_cli/catalog.py` (specs +
modelos de entrada), `src/darkfactory_cli/registry.py` (executor/gate) e
`src/darkfactory_cli/handlers.py` (operações reais). O catálogo é a mesma fonte que o MCP
(Fatia 3) vai expor.

```powershell
# Descoberta (read-only)
venv\Scripts\python.exe -m src.darkfactory_cli pipeline steps --format json
venv\Scripts\python.exe -m src.darkfactory_cli system doctor --format json

# QA editorial no shotlist padrão ou explícito (read-only)
venv\Scripts\python.exe -m src.darkfactory_cli qa editorial --format json
venv\Scripts\python.exe -m src.darkfactory_cli qa editorial --shotlist data/scripts/ep001_chernobyl_ptbr_shotlist.json

# Pipeline: bloqueado sem --dry-run ou --allow-mutations (exit 3 / not_allowed)
venv\Scripts\python.exe -m src.darkfactory_cli pipeline run --step research --dry-run --format json
venv\Scripts\python.exe -m src.darkfactory_cli pipeline run --step motion --allow-mutations --format json
```

Exit codes: `0` ok · `2` `invalid_input` · `3` `not_allowed` · `4` `not_found` · `5` `conflict`
· `6` `timeout` · `7` `upstream_error` · `1` `internal_error`. Parâmetros de caminho são
confinados ao workspace por `src/agent_surface/paths.py` (traversal → `not_allowed`).

### 6.2 MCP servers (Fatia 3, entregue)

Dois servers stdio JSON-RPC 2.0 (MCP 2024-11-05), ambos registrados em `.mcp.json`,
`.opencode/opencode.json`, `.codex/config.toml` e `.agents/mcp_config.json`:

| Server | Módulo | Tools |
|---|---|---|
| `darkfactory-agent-surface` | `src/mcp/darkfactory_server.py` | `system_doctor`, `pipeline_steps`, `pipeline_run`, `qa_editorial` (mesmo registry da CLI) |
| `darkfactory-google-flow` | `src/mcp/google_flow_server.py` | `flow_audit_inventory`, `flow_get_pending_scenes`, `flow_generate_scene`, `flow_sync_clips`, `flow_sync_studio` |

Regras de chamada:
- Tools mutáveis (`pipeline_run`, `flow_generate_scene` real, `flow_sync_clips`,
  `flow_sync_studio`) exigem `arguments.allow_mutations = true`; `pipeline_run` e
  `flow_generate_scene` também aceitam o modo seguro `dry_run = true`.
- O resultado das tools do server `darkfactory` é sempre o envelope `ToolResult` em
  `content[0].text`; `isError=true` quando `ok=false`.
- Timeout opcional de execução via `DARKFACTORY_MCP_TIMEOUT_SEC` /
  `DARKFACTORY_FLOW_MCP_TIMEOUT_SEC` (`0` = desabilitado; padrão).
- Diretórios de escrita do Flow são confinados ao workspace, ao temp do usuário e a raízes
  extras em `DARKFACTORY_FLOW_ALLOWED_ROOTS` (separador do SO).

Smoke manual:

```powershell
# Handshake + tools/list
'{"jsonrpc":"2.0","id":1,"method":"initialize"}' | venv\Scripts\python.exe -m src.mcp.darkfactory_server
```

---

## 7) Segurança operacional

- **Segredos**: somente via ambiente/`.env`; nunca imprimir, versionar ou devolver valores em
  `ToolResult.data`, logs ou relatórios. Use `secret_scanner.py` no pre-flight.
- **MCP fail-closed**: mutações locais/externas exigem `allow_mutations=True`; paths recebidos
  serão confinados ao workspace (Fatia 3) e violações retornam `not_allowed`.
- **Zero-quota default**: não chamar Google Flow, RunningHub, Flow Music/Suno nem publicação
  externa sem opt-in manual explícito (`hybrid_premium`). Use `--dry-run` quando disponível.
- **Credenciais de navegador/sessão**: ficam fora do repositório (`chrome_session/`, `.env`);
  nunca copiar para docs/testes.
- **Tempo de execução**: provedores externos exigem timeout explícito e erro `timeout`
  (retryable) em vez de travar o agente.
- **Dados gerados**: `data/` e artefatos de produção não devem ser commitados sem intenção
  (verifique `git status` antes de qualquer entrega).

---

## 8) Cadeia de conexão obrigatória (anti-módulo órfão)

Para qualquer módulo/tool novo, conectar os **6 elos** (ou declarar exceção `OFFLINE_TOOL` com
justificativa):

1. **Contrato Pydantic v2** — ex.: `ToolSpec`/`ToolResult` em `src/agent_surface/contracts.py`
   e DTOs de domínio específicos.
2. **Export em `__all__`** — `src/agent_surface/__init__.py`.
3. **Subcomando/registro na CLI ou tool MCP** — CLI de domínio (Fatia 2) ou MCP `darkfactory`
   (Fatia 3).
4. **Registro no catálogo/registry** — `.agents/orchestration/tool-registry.md` / catálogo
   `ToolCatalog`.
5. **Cobertura no wiring/reachability audit** — auditoria do domínio (Fatia 4).
6. **Disparo vivo** — hook em `.agents/hooks.json`, tool MCP registrada no harness, ou workflow
   em `.agents/workflows/`.

**Estado atual (Fatia 3):** elos 1–4 e 6 concluídos para a superfície agent-native:
contratos (`src/agent_surface/`), CLI (`src/darkfactory_cli/`), MCP `darkfactory`
(`src/mcp/darkfactory_server.py`) e registro nos harnesses; o MCP legado
`google_flow_server.py` foi endurecido (gate de mutação, confinamento, timeout) e registrado.
Falta o elo 5: auditoria automática de reachability/wiring do domínio e sincronização final de
registries/hooks/commands (Fatia 4).

Auditorias de suporte: `venv\Scripts\corporate-engineer.exe audit`, `scripts\audit_codebase_freshness.py`
e `scripts\qa_frame_audit.py`.

---

## 9) Playbooks práticos

### A) Produção de episódio (operação normal)
1. Ler este guia + `state.md` + `AGENTS.md`.
2. Checar estado: `git status`, branch, `.env` presente (sem imprimir valores).
3. Rodar o pipeline no perfil desejado (default zero-quota):
   `venv\Scripts\python.exe run_pilot_pipeline.py --step <step>` ou `--step all-local`.
4. Para operação visual: `run_dashboard.bat` (`http://localhost:8502`).
5. Validar QA editorial/fact-check antes de distribuir; nunca publicar sem opt-in explícito.

### B) Feature ou mudança arquitetural (MEDIUM/HIGH)
Ler guia+state+AGENTS → Fase 0 (`sysinit`, `gate-advise` GATE_1) → Fase 1 (`grill_analyzer.py` → ADR;
`plan_engine.py` → plano; `dialectic --risk-level HIGH`) → Gate 1 → TDD RED → GREEN → pre-flight →
Gate 2 → branch + commit + push + PR → atualizar `state.md`.

### C) Bugfix pontual
Ler guia+state+AGENTS → Fase 0 → reproduzir + blast radius → teste RED → fix mínimo GREEN →
pre-flight → Gate 2 → branch `fix/<ticket>-<slug>` → PR → `state.md`.

### D) Nova tool/MCP ou hardening de tool existente
Definir `ToolSpec` (domínio + `SideEffect` correto) e DTO Pydantic de entrada/saída → testes de
contrato e caos (mutação bloqueada sem `allow_mutations`, path traversal, timeout, envelope
determinístico) → implementar backend → registrar no harness e no registry → wiring/reachability
→ pre-flight → Gate 2. Nunca expor `EXTERNAL_ACTION` sem opt-in manual.

### E) Refactor seguro (ex.: motion, áudio, dashboard)
Baseline verde (`pytest -q`) → blast radius (`venv\Scripts\corporate-engineer.exe blast-radius --target <alvo>`)
→ refatorar em passos pequenos mantendo verde → pre-flight → Gate 2.

---

## 10) Definition of Done (DoD)

- [ ] Este guia + `state.md` + `AGENTS.md` lidos antes da Fase 0.
- [ ] `state.md` atualizado no fim (métricas, branch ativa, próximos passos).
- [ ] Escopo/risco claros; ADR/plano quando aplicável; Gate 1 confirmado.
- [ ] Evidência TDD (RED pelo motivo esperado antes, GREEN depois).
- [ ] `ruff check .`, `mypy .`, `secret_scanner.py`, `pytest -q` e `audit` passaram (ou desvio
      justificado com evidência).
- [ ] Gate 2 confirmado antes de commit/push/PR.
- [ ] Commit convencional em branch `feat/` ou `fix/` (nunca na `main`).
- [ ] Push no `origin` antes de qualquer link de PR.
- [ ] Nenhum módulo/tool órfão: cadeia de 6 elos e wiring/reachability OK.
- [ ] Nenhum segredo, artefato de `data/` ou `.env` incluído por engano.

---

## 11) Armadilhas comuns

- Pular a leitura deste guia/`state.md`/`AGENTS.md`.
- Pular a Fase 0 ou a ordem 0.a → 0.b → 0.c.
- Usar `gate-advise --phase` (flag inexistente): a sintaxe correta é tópico posicional + `--gate GATE_1|GATE_2`.
- Implementar antes do RED ou declarar PASS sem rodar os checks.
- Avançar sem Gate 1/Gate 2, ou commitar/pushar direto na `main`.
- Confiar no ADR/plano gerados por `grill_analyzer.py`/`plan_engine.py` sem revisão manual
  (o plano bruto pode listar `.venv`/caches no blast radius).
- Expor tool mutável sem `allow_mutations=True`, aceitar path arbitrário ou swallow de exceções
  fora do envelope `ToolResult`.
- Retornar `retryable=True` para erros determinísticos (`invalid_input`, `not_allowed`, `not_found`, `conflict`).
- Chamar provedores com cota ou publicar externamente no modo `zero_quota` sem opt-in manual.
- Copiar o guia do `corporate-engineer` como se fosse o do DarkFactory: o inventário é diferente.
- Criar módulo desconectado (quebra a cadeia de 6 elos / reachability).
- Mexer em alteração pré-existente do usuário sem investigar (ex.: arquivos untracked em `data/`).
- Gerar link de PR antes do push (404) ou commitar artefatos gerados em `data/`.

---

## 12) Glossário rápido

- **Corp-Pipeline**: protocolo padrão de engenharia (fases 0–6 + dialética 1.5–1.7) com gates
  humanos e TDD shift-left.
- **Gate 1 / Gate 2**: aprovações humanas obrigatórias antes de implementar e antes de entregar.
- **sysinit**: wake-up multi-harness que reconcilia `state.md`/Git, doctor, ONNX NLI, MCP e fast gate.
- **Zero-quota**: perfil default offline-first sem consumo de cota (ADR-027).
- **Hybrid-premium**: perfil opt-in manual que habilita provedores com cota (Flow/RunningHub/CosyVoice/Suno).
- **ToolSpec / ToolResult / ToolError**: contratos imutáveis da superfície agent-native (ADR-028).
- **SideEffect**: classificação de mutação de uma tool (`read_only`, `local_write`, `external_action`).
- **allow_mutations**: opt-in explícito exigido para tools mutáveis nas Fatias 2/3.
- **ToolCatalog**: catálogo determinístico de tools, serializável para `tools/list` do MCP.
- **Envelope**: JSON determinístico de `ToolResult.to_envelope()` (`schema_version`, `tool`, `ok`,
  `data` ou `error`).
- **Wiring / Reachability**: prova de que um módulo/tool está conectado da definição até o
  disparo real (cadeia de 6 elos).
- **Motion Brief Compiler**: compilador de roteiro → `EpisodeMotionPlan` (ADR-027, default ON no Step 3.5).
- **Cinetic / HyperFrames / Argon**: motores de motion graphics por código usados na fábrica.
- **Dual-shot (Shot A / Shot B)**: par de tomadas por cena (Omni Flash continuidade + Veo 3.1 hero/macro).
- **Dashboard `:8502`**: Cinema Dashboard FastAPI/SPA para operação humana e observabilidade.
- **staff-brief / gate-advise / dialectic**: pareceres e validação adversarial do framework
  `corporate-engineer` usados nas fases 0, 1.5–1.7 e gates.
