# DarkFactory Pipeline State

| Campo | Valor |
| :--- | :--- |
| Branch Ativa | refactor/IMP-0014-story-validator-modularization |

> Sincronizado em **2026-12-20** com **DTOs de Domínio do Voice Router (IMP-0013 / ADR-022, PR #27)** e com **Episódio Completo Renderizado de Ponta a Ponta** (40 Cenas / 834.77s / 13.91 Minutos), conformidade EBU R128 (-14 LUFS / -1.0 dBTP), **Corporate 5-Phase Pipeline (`/corp-pipeline`) integrado com Shift-Left TDD**, **Orchestrator v2.0 Autônomo Multivetorial (`/orch-v2`)**, **Grill-Me v2.0 Socrático (`/grill-v2`)**, **Plan v2.0 com Blast-Radius & DAG (`/plan-v2`)**, **Orquestração Visual Quádrupla Concluída**, **3 Shorts Funnel 9:16 Produzidos**, **Pacote Completo de Distribuição Algorítmica em 7 Idiomas**, **Auditoria Green Dollar 100/100 Aprovada** e **Suíte Pytest 100% Verde**.

## 🧭 Orquestrador Autônomo Multivetorial: Orchestrator v2.0 (`/orch-v2`)
- **Status**: Ativo & Operacional (Staff / Principal Level).
- **Diferenciais vs v1**:
  - *Classificador Semântico Multivetorial*: Mapeia tarefas em 7 domínios canônicos do DarkFactory com inferência léxica ponderada e confiança normalizada.
  - *Matriz de Afinidade Ponderada (0.00 a 1.00)*: Ranqueamento dinâmico de subagentes, skills e ferramentas por relevância técnica e preparo contextual.
  - *Matriz Determinística de Fallbacks (Zero-Downtime)*: Contingências canônicas mapeadas (Veo ➔ MiniMax H3; CosyVoice ➔ Kokoro-82M; Pytest ➔ py_compile/mypy).
  - *Síntese de Planos DAG & Badge Operacional*: Geração programática de passos topológicos e da badge padronizada (`🎯 Orquestrador: [Skill | Agente | Ferramenta]`).
  - *CLI & Interop JSON*: Suporta execução via terminal com saídas em texto, JSON para CI/CD ou `--badge-only`.
- **Componentes**:
  - `.agents/skills/orchestrator-v2/SKILL.md` (Skill canônica do orquestrador v2).
  - `.agents/workflows/orch-v2.md` (Slash command `/orch-v2`).
  - `.agents/skills/orchestrator-v2/scripts/orchestrator_engine.py` (Motor executável procedural multivetorial).
  - `tests/test_orchestrator_v2.py` (15 testes unitários dedicados 100% GREEN).

## 🗺️ Planejador Corporativo Autônomo: Plan v2.0 (`/plan-v2`)
- **Status**: Ativo & Integrado à Fase 1 do `corp-pipeline`.
- **Diferenciais vs v1**:
  - *Blast-Radius Real & Call-Graph*: Mapeia arquivos dependentes e calcula risco de impacto (1 a 10).
  - *Grafo de Execução DAG*: Ordenação topológica estrita de tarefas, separando etapas paralelizáveis de bloqueantes.
  - *Zero-Downtime & Expand/Contract*: Planejamento de compatibilidade retroativa e migração segura em banco/APIs.
  - *Rollback Cirúrgico*: Ação de reversão explícita por componente em caso de incidentes.
- **Componentes**:
  - `.agents/skills/plan-v2/SKILL.md` (Skill do planejador corporativo).
  - `.agents/workflows/plan-v2.md` (Slash command `/plan-v2`).
  - `.agents/skills/plan-v2/scripts/plan_engine.py` (Motor de grafo DAG e análise de impacto).
  - `tests/test_plan_v2.py` (5 testes unitários dedicados 100% GREEN).

## 🧠 Motor Socrático Proativo: Grill-Me v2.0 (`/grill-v2`)
- **Status**: Ativo & Integrado à Fase 1 do `corp-pipeline`.
- **Diferenciais vs v1**:
  - *Deep Grounding Preditivo*: Varredura semântica rápida no codebase antes de questionar.
  - *Quadrante Socrático de Staff Engineer*: 4 lentes mandatórias (Contratos, Modos de Falha, Segurança/Compliance, Pragmatismo YAGNI).
  - *Postura Opinativa*: Recomendações prontas com prós/contras explicitados.
  - *Exportação Executável*: Gera ADRs formais e sementes de testes (RED) para a Fase 2.
- **Componentes**:
  - `.agents/skills/grill-v2/SKILL.md` (Skill socrática).
  - `.agents/workflows/grill-v2.md` (Slash command `/grill-v2`).
  - `.agents/skills/grill-v2/scripts/grill_analyzer.py` (Motor de análise e gerador de ADR).
  - `tests/test_grill_v2.py` (5 testes unitários dedicados 100% GREEN).

## 🏢 Módulo de Governança Corporativa: Corporate Pipeline (`/corp-pipeline`)
- **Status**: Ativo & Operacional.
- **Estrutura**:
  - `Fase 1: Alinhamento & Escopo` (com Gate 1 interativo para DTOs e premissas).
  - `Fase 2: Shift-Left TDD` (geração de testes unitários em estado RED antes da codificação).
  - `Fase 3: Implementação Cirúrgica` (teto rígido de 3 tentativas para auto-recuperação).
  - `Fase 4: Pre-Flight Gate & Auditoria` (compilação de tipos, secret scan e smoke test).
  - `Fase 5: Entrega Corporativa` (com Gate 2 interativo, branch por ticket e template de PR).
- **Componentes**:
  - `.agents/skills/corp-pipeline/SKILL.md` (Skill orquestradora corporativa).
  - `.agents/workflows/corp-pipeline.md` (Slash command `/corp-pipeline`).
  - `.agents/skills/corp-pipeline/scripts/stack_detector.py` (Detector multi-stack e validador de branches).
  - `.agents/skills/corp-pipeline/templates/pr_template.md` (Template executivo de Pull Request).
  - `tests/test_corp_pipeline.py` (9 testes unitários dedicados 100% GREEN).

## 🔌 Status do Ecossistema & Escopo Ativo
- **6 Padrões Canônicos de Produção (Golden Standards)**:
  1. *Pré-Autenticação Obrigatória*: Google Flow, RunningHub e Flow Music autenticados antes de qualquer disparo.
  2. *Dual-Shot Visual*: Google Flow (Veo 3.1 Shot B Macro + Omni Flash Shot A Drama) com Fallback RunningHub MiniMax H3.
  3. *Narração Cinematográfica*: CosyVoice 3 (Conta 4) com Narrator Consistency Lock e Fallback Kokoro-82M.
  4. *Trilha Sonora Autoral*: Flow Music (Lyria & Zimmer OST) com Fallback RunningHub MiniMax Music 3 calibrado a -14 LUFS.
  5. *Sound Design & Foley*: Biblioteca Curada CC0 Gratuita com posicionamento automático por timestamps das cenas.
  6. *GPU Economy RunningHub*: Cancelamento instantâneo atômico de todo workflow pós-download para economizar 100% de tempo de GPU ocioso.
- **Showrunner Cinematográfico**: Christopher Nolan (`nolan-director.md`, `src/nolan_multi_act.py` e skill `nolan-dark-history-director`).
- **Hard Gate dos 27 Livros Canônicos (`src/video/story_validator.py`)**:
  - Auditoria executável integrada diretamente ao `nolan_director.py` e `run_pilot_pipeline.py`.
  - Verificação rigorosa: Regra dos Seis & Eye-Trace (Walter Murch), Retenção dos 60s & Zero Dead Air (MrBeast), Curiosity Gaps & Conflito Interno (Lisa Cron), STEPPS Viral (Jonah Berger), Hook Point de 3 Segundos (Brendan Kane) e Binge Bridge (Derral Eves / Alex Hormozi).
  - Score auditado: **88.0/100 (Grade: A, Pronto para Produção: SIM)**.
- **Automação Inteligente de Foley & SFX (`src/video/foley_library.py` & `src/audio_mixer_master.py`)**:
  - Posicionamento automático por timestamps das cenas e eventos visuais do roteiro:
    - `whoosh_subtle` (-18 dB) no corte exato de cada cena.
    - `stamp_slam` (-7 dB) em `t = start + 1.2s` sincronizado ao carimbo de dossiê confidencial.
    - `teletype_burst` (-12 dB) e `radar_ping` (-9 dB) em overlays táticos e mapas.
    - `sub_riser` (-11 dB) em quedas dramáticas e silêncios `(pausa: 2s)`.
    - Panning estéreo sutil (-0.15 a +0.15) e mixagem em 48kHz / -14 LUFS sem conflito espectral com a voz.
- **Pre-Flight Authentication Gate (`src/auth_gate.py`)**:
  - Verificação prévia obrigatória antes de gerar qualquer asset.
  - Sessão persistente via cookies/storage state para **Google Flow** (`flow.google.com`), **RunningHub** (`runninghub.ai`, **Conta 1 Unificada**) e **Flow Music** (`flowmusic.app`).
- **Estrutura Master do Documentário**: 5 Atos completos (8 cenas por ato = 40 cenas cinematográficas contínuas, totalizando **834.77 segundos / 13.91 minutos**).
- **Master Final Concluído (`data/output/the_1983_soviet_glitch_final_1080p.mp4`)**:
  - Resolução: 1080p Full HD com letterbox 2.39:1 Anamorphic Cinema Scope.
  - Gradação de cor: CinematicColorGrader perfil `kodak_2383` (Cold War Bleach-Bypass 3D LUT + granulação analógica 35mm).
  - Áudio: Mix 4-stems masterizado a -14 LUFS com sidechain dynamic ducking (-16 dB).
  - Legendas: Burn-in calibrado na margem inferior preta para legibilidade teatral.
- **Funnel de Retenção Mobile (3 YouTube Shorts 9:16)**:
  - `the_1983_soviet_glitch_final_1080p_short_01_hook.mp4` (50s, gancho da sirene em Serpukhov-15).
  - `the_1983_soviet_glitch_final_1080p_short_02_radar.mp4` (50s, telemetria dos 5 mísseis balísticos).
  - `the_1983_soviet_glitch_final_1080p_short_03_dilemma.mp4` (50s, a contagem regressiva de 20 minutos).
  - Composição: Fundo com desfoque cinematográfico 1080x1920 + centro nítido + legendas amarelas/brancas de alta visibilidade + botão de 'Related Video' direcionando ao documentário longo.
- **Pacote Completo de Distribuição Algorítmica (`the_1983_soviet_glitch_algorithm_package.json`)**:
  - 5 Capítulos com timestamps exatos ao longo dos 834.77s.
  - Metadados otimizados em 7 idiomas (EN, ES, PT-BR, DE, JA, KO, ZH).
  - Faixas de legendas e dublagem preparadas.
  - Comentário fixado de alta retenção + enquete da aba Comunidade.
  - Pacote de teste A/B/C de miniaturas para o YouTube Studio.
- **Auditoria de Conformidade & Green Dollar (`data/processed/compliance_report.json`)**:
  - Pontuação: **100/100 (APPROVED)** com proteção total EDSA e isenção educacional BBC/PBS.
  - Kit de Disputa Legal gerado contra alegações falsas de Content ID (`the_1983_soviet_glitch_content_id_dispute_kit.txt`).
- **Gerador Automático de Temas YouTube (15 a 30 min) (`src/topic_generator.py`)**:
  - 16 temas canônicos + motor procedural calibrado para 15 a 30 minutos em 5 categorias históricas.
  - Endpoints no Dashboard: `/api/topics/suggestions`, `/api/topics/generate`, `/api/topics/validate`.
- **Cinema Dashboard**: FastAPI Web SPA na porta `8502` com cockpit de autenticação triplo, painel dos 6 Golden Standards, gerador de temas e aprovação em 1 clique.

---

## 📊 Telemetria Atual do Pipeline

| Fase / Módulo | Status | Métricas Verificadas no Ambiente |
| :--- | :--- | :--- |
| **Gerador de Temas YouTube** | `ok` | **100% Green Dollar / EDSA Certificado**: Catálogo canônico e gerador procedural calibrado para 15 a 30 minutos |
| **Pre-Flight Auth Gate** | `ok` | **100% Autenticado & Liberado**: Google Flow, RunningHub e Flow Music ativos em `chrome_session/` |
| **6 Golden Standards** | `ok` | **100% Ativo & Enforçado**: Auth Gate, Dual-Shot Veo 3.1/Omni Flash, CosyVoice 3, Flow Music Zimmer, CC0 Foley & GPU Saver |
| **Hard Gate Storytelling (27 Livros)** | `ok` | **Score: 88.0/100 (Grade: A, Pronto para Produção: SIM)** em `data/processed/knowledge_audits/` |
| **Pesquisa & Roteiro Nolan** | `ok` | 40 cenas em 5 Atos (`data/scripts/nolan_soviet_glitch.json`) |
| **Engenharia de Voz & Áudio 4-Stem** | `ok` | 40 stems de voz (CosyVoice via RunningHub primário com fallback Kokoro-82M ONNX local `bm_george`) + OST Zimmer + Foley tático + Sub-bass Braams a **-14.0 LUFS** (`pilot_final_audio_mix.mp3`) |
| **Motion Graphics & Overlays** | `ok` | Mapas vetoriais, esquemas isométricos CAD HyperFrames, fotos 4K SeedVR e 40 overlays táticos sincronizados |
| **Montagem Master 1080p Final** | `ok` | **23.7 MB / 1080p Master Enriquecido**: `the_1983_soviet_glitch_final_1080p.mp4` renderizado com composição Dual-Shot multicientífica (Shot A + Shot B), Kodak 2383 3D LUT bleach-bypass, letterbox 2.39:1 e timeline OpenTimelineIO (.otio) |
| **Google Flow Cloud Ingestion & Reconciliation** | `ok` | **100% Concluído**: 23 takes baixados em lote (95.7 MB) via `scripts/batch_download_flow_takes.py`, cobertura de inventário saltou de 13.8% para **37.5% (30 takes: 23 Shot A + 7 Shot B)**, economizando **41.5 minutos de GPU** |
| **YouTube Shorts Funnel (3 Cortes)** | `ok` | 3 Shorts 9:16 gerados com background blur e legendas dinâmicas em `data/output/shorts/` |
| **YouTube Algorithm Package** | `ok` | 7 idiomas, 5 capítulos, cards, enquetes, pinned comment e miniaturas A/B/C em `the_1983_soviet_glitch_algorithm_package.json` |
| **YouTube Compliance QC** | `ok` | **Score: 100/100 (APPROVED)**, 100% Green Dollar elegível + Legal Dispute Kit gerado |
| **Cinema Dashboard (:8502)** | `ok` | Cockpit triplo de autenticação, 6 Golden Standards, seleção de temas, visualização do master, **Botão Reset do Zero (Testes)**, **Exclusão de Episódios Completos** e **Exclusão Contextual de Assets** |
| **Codebase Hardening & Resiliência** | `ok` | **100% Concluído**: Eliminação de exceções silenciosas (`auth_gate` e `runninghub_bot`), validação de returncode FFmpeg, timeouts HTTP/Subprocess, desambiguação para `public_domain_research.py`, modernização para `pypdf>=4.0.0` e flag CLI `--clean-cache` |
| **Codebase Freshness & Sentinel** | `ok` | **100% Concluído**: Agente e Skill `codebase-freshness-sentinel` operantes, auditoria AST automatizada (`scripts/audit_codebase_freshness.py`), rotação de TTS local para `generate_pilot_audio.py` e eliminação de código zumbi |
| **4-Pillar Motion Orchestration** | `ok` | **100% Concluído**: Quotas de 4 Pilares Nolan (SeedVR 2.5 4K, Mapas Táticos, Blueprints CAD HyperFrames, Hero AI), pré-síntese Step 6.5, correção FFmpeg 7.1.1 e exportação de timeline OpenTimelineIO (.otio) |
| **Professor Mode (Mentor Técnico)** | `ok` | **100% Concluído**: Skill pedagógica auditável (`professor-mode`), 5 pilares de conhecimento, 6 referências de entrevista (60+ módulos mapeados, 20 perguntas STAR, patterns reais, bugs e lições, autocrítica e glossário EN/PT) e Learning Journal temático |
| **Orchestrator v2.0 Autônomo** | `ok` | **100% Concluído**: Motor procedural multivetorial (`orchestrator_engine.py`), taxonomia em 7 domínios, fallbacks canônicos, suporte CLI/JSON e 15 testes dedicados |
| **Qualidade & Testes (Pytest)** | `ok` | **529 passed, 3 skipped, 0 failures** (suíte completa no `venv`, 100% verde, zero regressões) |
| **Resiliência Google Flow Capturer (DF-203)** | `ok` | **100% Concluído**: Purga de `div[class*="item"]`, consulta CSS unificada com timeout delimitado, suporte a ícones Material/tooltips e menu de overflow (`more_vert`) para download com upscale |
| **Suíte de Qualidade `corporate-engineer`** | `ok` | **Atualizada (`cc891bf`, pós-PR #60 / `DF-CORP-02`)**: instalada em modo editável no `venv` a partir de `../corporate engineer` (`requirements.txt` corrigido), plugin MCP `.agents/plugins/corporate-engineer/` ativo (`20/20` tools via `stdio`), hooks via `run_hook.py` adaptados para `venv` preservando hooks e `.git/hooks/` do DarkFactory, `corp-pipeline` 0–6 + `o-que-voce-faria` + `frontier-staff-advisor` + `staff-mentor` + `/sysinit` sincronizados, `eval src`: **84.7/100 (Nota B, PASS)** |
| **SeedVR 2.5 + TTP 8K Upscaler (Workflow 2124294381184700417)** | `ok` | **100% Concluído**: Ingestão dos workflows ComfyUI (`seedvr25_ttp_8k_upscale_comfyui.json` e `api.json`), extração de Imagem B do Nó 159 (`Image Comparer rgthree` montada pelo Nó 125 `TTP_Image_Assy`) para ignorar watermarks, cancelamento atômico pós-captura (Golden Standard #6), processamento em lote automático (`batch_upscale_archival_directory`) e pipeline resiliente com fallback local Lanczos4+CLAHE+35mm grain |
| **Biblioteca Profissional SFX (YouTube & Cinematic)** | `ok` | **100% Automatizado & Integrado**: 1.220 sound effects catalogados em `data/sfx/` em 13 categorias (sub_drops, cinematic, whooshes, risers, glitch, hud_tech, horns, paper, camera), manifesto JSON O(1), suporte WAV/MP3, integração dinâmica no `FoleyLibrary`, triggers semânticos e endpoints no Dashboard |
| **Cinetic Full Episode Motion Engine** | `ok` | **100% Concluído & Padrão Canônico**: Cobertura integral das 40 cenas e 5 Atos do roteiro de Christopher Nolan (`nolan_soviet_glitch.json`), paleta militar `inkStage` (#0D0B0A, #DC2626, #F2EFEF), manifest exportado (`cinetic_episode_motion_manifest.json`), composições autocontidas com GSAP e fotos de arquivo 4K, renderização validada de `cinetic_motion_scene_4.mp4` (1080p @ 30 fps, H.264, 16.5s, 1.02 MB) com Ken Burns e HUD tático soviético, e integração nativa por padrão no Step 3.5 (`generate_motion_assets.py` com espelhamento para `data/broll/`) |
| **Gemini 4 Argon Swiss-Telemetry Motion Engine** | `ok` | **100% Concluído & Padrão Canônico de Estúdio**: Implementação canônica baseada em `Emily2040/gemini-4-argon-motion-design` em `src/video/argon_documentary_motion.py`. Incorpora os 4 Arquétipos Documentais (RADAR_TELEMETRY, ZSPACE_BUNKER_PARALLAX, CLASSIFIED_DOSSIER_INVERSION, NETFLIX_OSINT_STAGE), tipografia monumental (`Big Shoulders Display 900/300`, `IBM Plex Mono` tabular, `Instrument Serif` itálico), palco 3D CSS `perspective: 1250px` com gimbal Euler 3-eixos, splines Catmull-Rom de mísseis balísticos, travas de anomalia `+4.82σ`, inversão de polaridade para papel de arquivo (#F4F1EA) e renderização determinística via Playwright Chromium + FFmpeg sem artefatos ou jitter. Renderizações validadas: `argon_scene_1_radar_telemetry.mp4` (1080p @ 30fps) e `argon_scene_2_zspace_bunker.mp4` (1080p @ 30fps). |
| **Skills Externas de Vídeo & Motion Testadas** | `ok` | **100% Verificado**: **Gemini 4 Argon Motion Design** (`.agents/skills/gemini-4-argon-motion-design/`) integrado com fontes WOFF2 embutidas e GSAP 3.14.2 local; **Cinetic** integrado à esteira com teaser (5.0s) e clipes de cena documental (16.5s) renderizados via HyperFrames; **Lanshu** validado em pausas dramáticas (`story_timing.py`); **OpenMotion** estruturado para automação de templates |
| **Qualidade & Testes (Pytest)** | `ok` | **Pre-Flight IMP-0013 slice 8 (PR #28)**: **12 passed** nos contratos do `knowledge_distiller` + `test_master_knowledge.py`; suíte completa da `main`, **529 passed, 3 skipped** (mypy limpo, secret scan PASS) |

---

## 🚀 Ciclo de Execução Padronizado (`run_pilot_pipeline.py`)
```text
Step 0:   auth_gate.py                 (Verifica/loga sessões persistentes Google Flow, RunningHub & Flow Music)
Step 1:   research_engine.py           (Mineração prévia de fatos desclassificados e arquivo de dossiê)
Step 2:   nolan_director.py            (Roteiro não-linear em 5 Atos ingerindo o dossiê do Step 1 e 4 pilares 50/25/25)
Step 3:   google_flow_bot.py           (Geração de vídeo IA no Google Flow Veo 3.1 & Omni Flash com fallback MiniMax H3)
Step 3.5: generate_motion_assets.py    (Mapas táticos vetoriais, esquemas CAD HyperFrames, fotos 4K SeedVR Nó 159 e Cinetic Motion por padrão)
Step 4:   generate_pilot_audio.py      (Síntese vocal com trava de narrador MasterVoiceRouter CosyVoice 3 via RunningHub com Fallback Kokoro-82M ONNX local)
Step 5:   cosyvoice_master.py          (Warp vocal Ableton Complex Pro, masterização broadcast e geração de legendas SRT)
Step 6:   audio_mixer_master.py        (Mix 4-stems: voz + OST Zimmer + Foley + Sub-bass Braams a -14.0 LUFS / -1.0 dBTP)
Step 7:   render_pilot_video.py        (Montagem Clean Master 1080p sem legendas queimadas, Kodak 2383 e exportação .otio)
Step 8:   shorts_generator.py          (Geração dos 3 cortes verticais 9:16 com background blur para YouTube Shorts)
Step 9:   youtube_compliance_qc.py     (Auditoria de conformidade Green Dollar, enquadramento EDSA e Kit de Disputa)
Step 10:  youtube_algorithm_booster.py (SEO global em 7 idiomas, capítulos, enquetes e faixas multibilíngues .SRT)
Step 11:  youtube_publisher.py         (Upload automatizado do Clean Master, miniaturas e legendas .SRT via YouTube API)
```

---

## 📝 Histórico de Modificações & Entregas

| Data | Responsável | Escopo / Ticket | Resumo das Entregas & Impacto Técnico |
| :--- | :--- | :--- | :--- |
| **2026-11-21** | Antigravity AI Orchestrator | **DF-CIN-01 & DF-SVR-02** | Ingestão do workflow ComfyUI SeedVR 2.5 + TTP 8K Fast (`2124294381184700417`), extração da Imagem B no Nó 159 (`Image Comparer`) para pular watermark e cancelamento atômico (GS #6). Desenvolvimento do motor Cinetic Full Episode Motion (`src/video/cinetic_episode_motion.py`) com 40 cenas em 5 Atos, composições autocontidas com GSAP e fotos de arquivo 4K, e renderização validada de `cinetic_motion_scene_4.mp4` (1080p @ 30 fps, 16.5s, 1.02 MB). Suíte Pytest expandida para 424 testes 100% GREEN. |
| **2026-11-21** | Antigravity AI Orchestrator | **DF-CIN-02 & DF-AUTO-01** | Padronização automática de ponta a ponta: integração nativa do motor Cinetic e do SeedVR 2.5 Batch Upscaler no Step 3.5 (`src/generate_motion_assets.py`) ativado por padrão (`enable_cinetic=True`). Renderização e espelhamento automático de clipes investigativos para `data/broll/` prontos para montagem final no Step 7 (`render_pilot_video.py`). 8 testes dedicados 100% GREEN (total de 427 testes aprovados). |
| **2026-11-22** | Antigravity AI Orchestrator | **DF-SFX-01** | Ingestão e catalogação automatizada de 1.220 efeitos sonoros profissionais (`1000+UR.FASTEDITOR SFX.zip` e `SOUND EFFECTS-20261122T060016Z-1-001.zip`) em `data/sfx/` com manifesto JSON O(1) (`sfx_manifest.json`), descompactação de zips aninhados, criação do `SFXManager` (`src/video/sfx_manager.py`), integração nativa com `FoleyLibrary` e `audio_mixer_master.py` para cueing semântico (glitch, sub-drops, horns, camera, paper, whooshes) a -14 LUFS, rotas de cockpit no Cinema Dashboard (`/api/sfx/catalog`, `/api/sfx/search`, `/api/sfx/preview`) e 6 novos testes automatizados TDD (total de 433 testes 100% GREEN). |
| **2026-11-22** | Antigravity AI Orchestrator | **DF-RULE-01 & DF-CLEAN-01** | Formalização das 3 Regras Inegociáveis ALWAYS ON (CosyVoice narração primária travada, Google Flow Dual-Shot/Lyria sempre ativo, Cinetic motion investigativo Netflix/BBC sempre ativo) em `.agents/rules/darkfactory-production-invariants.md`, `AGENTS.md`, `GEMINI.md` e `PROJECT_CONTEXT.md`. Purge cirúrgico de mídias antigas (170 arquivos limpos mantendo 1.220 SFX preservados). Ingestão resiliente de fotos históricas reais da Wikimedia/NASA (satélites Oko, radares Daryal, bunkers) em `data/broll/` para todas as 40 cenas. Pré-síntese de motion Cinetic (5 mapas vetoriais, 12 esquemas CAD, 40 overlays táticos e 4K SeedVR stills) concluída. |
| **2026-11-22** | Antigravity AI Orchestrator | **DF-CIN-YT & DF-TTS-01** | Blindagem do CosyVoice 3 ALWAYS ON com eliminação de fallback silencioso para Kokoro em `generate_pilot_audio.py` e resolução de import paths em `runninghub_bot.py`. Implementação completa do motor Cinetic Full Episode Motion (`src/video/cinetic_episode_motion.py`) com padrão investigativo cinematográfico Netflix/BBC inspirado na referência de Felipe Borges (`Felpborges/claude-video`, `https://www.youtube.com/watch?v=E-2U8oqZr4M`): canvas inkStage (#0D0B0A), tipografia cinética na faixa central (35%-65%), destaque de keywords operativas em vermelho tático (#DC2626), animação Ken Burns multi-layer em fotos históricas reais, animação de slam de carimbos confidenciais com sincronização SFX, renderização em 1080p @ 30 fps com espelhamento para `data/broll/` e geração de companion preview HTML/GSAP. 6 novos testes unitários TDD 100% GREEN (total de 439 testes aprovados). |
| **2026-11-22** | Antigravity AI Orchestrator | **DF-NETFLIX-MOTION-01** | Implementação cirúrgica do motor de motion investigativo fotorrealista nível Netflix/BBC/HBO (`src/video/netflix_investigative_motion.py`) com os 3 Arquétipos Canônicos correspondentes às imagens de referência: 1) CORKBOARD_CONSPIRACY (quadro de cortiça com textura procedural, polaroids com alfinetes 3D, fios vermelhos Bezier com sombras projetadas e iluminação quente de luminária); 2) TACTILE_CLASSIFIED_DOSSIER (pasta manila envelhecida com mancha de café, clipe de latão, carimbo desgastado INCIDENTE 17-B, feixe de luz volumétrico god rays com poeira suspensa); 3) NETFLIX_OSINT_DESKTOP (investigação cibernética multi-janela, mapa com rastreamento de rotas e pinos, scanlines CRT). Integração total ao Step 3.5 em `generate_motion_assets.py` com espelhamento para `data/broll/` e 5 novos testes TDD 100% GREEN (total de 444 testes aprovados). |
| **2026-11-22** | Antigravity AI Orchestrator | **DF-ARGON-01** | Onboarding completo e implementação da skill `gemini-4-argon-motion-design` (`Emily2040/gemini-4-argon-motion-design`) sob o Swiss-Telemetry Kinetic Manifesto (Josef Müller-Brockmann × GMUNK × Kyle Cooper). Módulo de produção `src/video/argon_documentary_motion.py` integrando os 4 Arquétipos Documentais, fontes WOFF2 embutidas em base64 (`Big Shoulders Display 900/300`, `IBM Plex Mono` tabular, `Instrument Serif`), palco 3D CSS `perspective: 1250px` com gimbal Euler 3-eixos, splines Catmull-Rom de mísseis balísticos, trava de anomalia `+4.82σ`, inversão de polaridade para papel de arquivo (#F4F1EA) e renderização determinística via Playwright Chromium + FFmpeg sem artefatos ou jitter. Integração nativa no Step 3.5 em `src/generate_motion_assets.py` com renderização validada de `argon_scene_1_radar_telemetry.mp4` e `argon_scene_2_zspace_bunker.mp4` em 1080p @ 30fps. Suíte Pytest expandida para 450 testes 100% GREEN. |
| **2026-11-22** | Antigravity Swarm Orchestrator | **DF-SWARM-TEASER-40S** | Execução autônoma via Swarm Multidisciplinar (`@director`, `@motion-artist`, `@sound-engineer`, `@assembler-qc`) da produção do Teaser Cinematográfico de 40 Segundos para o documentário histórico do incidente soviético de 1983 sob a skill `cinetic`. 5 cenas em 1080p @ 30 fps renderizadas com paleta *inkStage* (#0D0B0A), Ken Burns suave, tipografia centralizada com destaque em vermelho tático (#DC2626), animação de slam de carimbos confidenciais, telemetria de bunker e companions HTML/GSAP. Áudio 4-stem masterizado rigorosamente a -14.0 LUFS / -1.0 dBTP (EBU R128 / ADR-02) com narração Kokoro-82M (bm_george), Shepard tone, sub-bass 35Hz e Foley sincronizado. Montagem e color grading Kodak 2383 com granulação 35mm em `data/final/cinetic_documentary_teaser_40s.mp4` (40.00s exatos, 6.09 MB) e Quality Gate formal em `data/final/cinetic_teaser/qc_report.json`. Módulo `src/video/cinetic_teaser_assembler.py` e 3 novos testes TDD 100% GREEN (total de 456 testes aprovados). |
| **2026-11-22** | Antigravity AI Orchestrator | **DF-FOL-02** | Implementação da Arquitetura Híbrida de Foley & Convolução Acústica (ADR-09). Extinção definitiva das senoides procedurais (`np.sin()`) e ruído cru. Motor `src/video/hybrid_foley_engine.py` integrando Nível 1 (busca e resgate semântico no acervo de 1.224 SFX reais) e Nível 2 (síntese neural orgânica de materiais/impactos com auto-cache em `data/sfx/generated_foley/` e atualização de manifesto). Convolução de Impulso de Sala (`src/video/foley_ir_convolver.py`) via FFT SciPy (< 10ms em CPU) modelando ambientes acústicos (Bunker Concreto, Cofre de Arquivo, Sala de Controle). Refatoração total de `FoleyLibrary` delegando para o motor híbrido. 5 novos testes TDD 100% GREEN (total de 461 testes aprovados). |
| **2026-11-23** | Antigravity AI Orchestrator | **DF-ORCH-02** | Auditoria e certificação integral do framework `corporate-engineer` (CLI, Scorecard EDD 84.5/100, Blast Radius, Surgical TDD, System-One Routing, MCP Enterprise Hub, Anticipation Engine). Validação do Master Orchestrator Protocol e dos Antigravity Lifecycle Hooks (`SessionStart`, `PreInvocation`, `PreToolUse`, `PostToolUse`, `Stop`). Blindagem multiplataforma dos Git Hooks (`pre-commit` e `pre-push`) via `git_hooks_installer.py` com resolução Windows/POSIX (`venv/Scripts/python.exe` e `venv/Scripts/ruff.exe`), instalação do `ruff` no venv e conformidade estrita com Zero-Main branch governance (`feat/DF-ORCH-01-corporate-engineer-hooks`). |
| **2026-11-23** | Antigravity AI Orchestrator | **DF-CORP-01** | Integração e instalação oficial do framework corporativo corporate-engineer v0.1.0 em modo editável no virtualenv (env). Criação da junção de diretório orchestration <<===>> .agents\orchestration, sincronização dos 6 lifecycle hooks (session_start.py, proactive_advisor.py, pre_tool_security_guard.py Zero-Secret Guard, post_tool_auto_healer.py AST Self-Healing & Blast Radius, pr_link_generator.py e session_turnover_gate.py), instalação e ativação automática de git hooks locais pre-commit e pre-push. Habilitação oficial do subcomando CLI corporate-engineer lora [generate|validate|export] (Gemini LoRA Modular Pipeline para estética DarkFactory e traces de tool-calling / ADR-020) e corporate-engineer anticipate (IMP-0025). Adição do pacote ao 
equirements.txt e atualização das diretrizes em GEMINI.md e AGENTS.md. |
| **2026-11-24** | Antigravity AI Orchestrator | **DF-PURGE-01** | Purga e saneamento arquitetural de código obsoleto sob os protocolos `/orchestrator-v2`, `/corp-pipeline` (Gate 1 & Gate 2) e `/what-would-you-do`. Exclusão definitiva de módulos legados desconectados (`src/generate_cinetic_teaser_audio.py` e `src/video/render_cinetic_teaser.py`). Eliminação integral de sintetizadores de ondas senoidais procedurais (`np.sin`) e ruído gaussiano em `src/runninghub_foley_bot.py`, com delegação à `FoleyLibrary` e `HybridFoleyEngine` (ADR-09 Zero-Sines Guarantee). Harmonização do rótulo da trilha nativa OTIO para `A1_Voiceover_EBUR128` em `src/video/otio_exporter.py`. Criação da suíte de testes de blindagem contínua `tests/test_codebase_freshness.py` (4 novos testes 100% GREEN). Auditoria `audit_codebase_freshness.py` e Scorecard EDD 84.5/100 certificados. Suíte Pytest alcança 460 testes coletados com zero falhas. |
| **2026-11-24** | Antigravity AI Orchestrator | **DF-REMED-01** | Implementação e certificação dos **Golden 5 Fixes** identificados pelo Swarm Max Deep Audit: 1) Resolução automática do executável Python do virtualenv (`venv/Scripts/python.exe`) no orquestrador `run_pilot_pipeline.py`; 2) Eliminação de saídas silenciosas com exit code 0 em `src/render_pilot_video.py` quando a montagem falha; 3) Blindagem contra desincronização de legendas e fail-fast em `src/cosyvoice_master.py`; 4) Priorização do roteiro de Christopher Nolan (`nolan_soviet_glitch.json`) sobre versões legadas em todos os motores; 5) Otimização de performance de dry-run em `src/generate_motion_assets.py` e geração de micro-MP4s válidos em `src/google_flow_bot.py`; 6) Eliminação de caminhos obsoletos no FFmpeg em `src/music_flow_bot.py` via `src.video.ffmpeg_processor`; 7) Resiliência multiplataforma em hooks Antigravity via `site.addsitedir`. Criação da suíte Shift-Left TDD `tests/test_pipeline_connectivity.py` (8 novos testes 100% GREEN, total de 468 testes na suíte). Scorecard Semântico EDD em 84.7/100 (Nota B, PASS). |
| **2026-11-26** | Antigravity AI Orchestrator | **DF-HOOKS-01 & IMP-0016** | Auditoria técnica de portfólio GitHub (465 passed, 3 skipped; `corporate-engineer audit` PASS; `eval src` 84.7/100). Correção dos caminhos dos hooks em `.agents/hooks.json` para resolver a partir do CWD `.agents/` (`..\venv\Scripts\python.exe`), e registro da melhoria `IMP-0016` (`DF-GH-01`: Blocos A–D — reprodutibilidade `requirements.txt`/`pyproject.toml`, GitHub Actions CI, sync do `README.md`/`.gitignore`, refatoração de testes e hardening) em `.agents/orchestration/improvement-backlog.md` com status `SAVED_NOT_APPROVED`. |
| **2026-12-06** | Antigravity AI Orchestrator | **DF-CORP-02** | Atualização completa do `corporate-engineer` no DarkFactory a partir da versão `cc891bf` (pós-PR #60 `IMP-0057`): correção de `requirements.txt` (`-e "../corporate engineer"`) e instalação editável no `venv` (`corporate-engineer.exe` com `sysinit`, `doctor`, `gate-advise`, `staff-brief`, `dialectic`, `mcp`); criação do plugin MCP `.agents/plugins/corporate-engineer/` e atualização de `.agents/orchestration/hooks/` (`run_hook.py`) e `.agents/hooks.json` adaptados para resolver `venv` preservando hooks/git-hooks do DarkFactory; atualização das skills (`corp-pipeline`, `o-que-voce-faria`, `staff-mentor`, `security-scan`, `conventional-commit-review`, `content-hash-cache-pattern`, `agentic-engineering`, `orch-*`), personas (`frontier-staff-advisor.md`, `staff-tech-lead-mentor.md`, `python-reviewer.md`, `rag-pipeline-reviewer.md`), workflows (`sysinit.md`, `preflight.md`, `review.md`), regras, registries e `AGENTS.md`/`GEMINI.md` preservando `improvement-backlog.md` (`IMP-0016`) e regras ALWAYS ON; inclusão de `.cache/` no `.gitignore` e criação da suíte Shift-Left TDD `tests/test_corporate_engineer_integration.py` (6/6 PASS; 28/28 nas suítes de governança/integração/conectividade/frescor). |
| **2026-12-20** | OpenCode Agent | **IMP-0013 (slices 1-6)** | DTOs Pydantic v2 frozen no `ai_engine_suite`, dashboard completo (auth, KPIs, operacoes, filas, audio, quarentena, assets, daemon state, reset, topicos, SFX) e YouTube booster (bridge + motor canonico). 6 PRs mergeados (#18, #20-#25). Tipagem em progresso: triagem ADR pendente entre dicts de dominio e dicts de protocolo/wire. |
| **2026-12-20** | OpenCode Agent | **IMP-0013 (slice 7) / ADR-022** | Triagem formal domínio vs. protocolo/wire (`ADR-022`): envelopes JSON-RPC do MCP, `to_dict()`, headers HTTP e kwargs de subprocess permanecem `dict`; domínio vira DTO. `voice_router` convertido: `AlignmentResult`, `WordTimingDTO`, `WordTriggerDTO` e `NarrationMetadata` (`frozen=True`, `extra="forbid"`), `_align_audio_output` tipado e consumidor legado migrado para acesso por atributo. TDD RED→GREEN com 11 testes de contrato novos, CHAOS-001; ruff/mypy sem novas violações, secret scan PASS e suíte completa **522 passed, 3 skipped**. PR #27. |
| **2026-12-20** | OpenCode Agent | **IMP-0013 (slice 8) / ADR-022** | Refinamento da triagem com a distinção *record vs. map vs. documento serializado*. `knowledge_distiller` convertido: `BookMetadata` em `scan_available_books`, `KnowledgeModules` e `MasterKnowledgeIndex` construído tipado e serializado via `model_dump()`; `_build_*_knowledge` mantidos como documentos write-only e o mapa artefato→path preservado como `dict[str, Path]`. TDD RED→GREEN com 7 testes de contrato novos, CHAOS-001; mypy limpo, secret scan PASS e suíte completa **529 passed, 3 skipped**. PR #28. |
| **2026-12-21** | OpenCode Agent | **DF-CORP-03** | Reintegração do `corporate-engineer` @`61fb2638` ao DarkFactory via junction `..\corporate engineer` (requirements.txt inalterado) e instalação editável no `venv`. Correção do plugin OpenCode `.opencode/plugins/corp-pipeline/index.js`: `resolveWorkspacePython` agora aceita `venv` além de `.venv` (paridade com `run_hook.py`/`launch_mcp`), eliminando o timeout que deixava o `pre_tool_security_guard` em fail-closed para shell/edit/write. Runtime System-One ONNX habilitado (`onnxruntime` + `tokenizers>=0.19,<1.0` + `msvc-runtime`; DLLs VC++ do sandbox ao lado do `.pyd`) com artefatos NLI em `models/` (gitignored) e pins registrados no `requirements.txt`. MCP `corporate-engineer` (25 tools) conectado ao OpenCode via `.opencode/opencode.json`; `/sysinit` com todos os probes funcionais PASS (`onnx-nli` ativo, doctor HEALTHY, handshake 25/25) e suíte completa 529 passed / 3 skipped. |
| **2026-12-21** | OpenCode Agent | **IMP-0013 (slice 9) / ADR-022** | Últimos 2 contratos do bridge convertidos: `generate_self_certification_manifest` → `SelfCertificationManifest` (mapa `self_certification_questionnaire` com valores `SelfCertificationCategory` tipados) e `evaluate_edsa_framing` → `EdsaFramingAudit` (`status` como `Literal`), ambos `frozen=True`, `extra="forbid"`, com fallback sem `df_qc` também validado pelo DTO. Pacote master serializa via `model_dump()` preservando o JSON. TDD RED→GREEN com 2 testes novos + contrato de imutabilidade; suíte completa **531 passed, 3 skipped**. |
| **2026-12-21** | OpenCode Agent | **IMP-0016 (Bloco B) / ADR-023** | GitHub Actions CI com gates em ratchet por diff: `.github/workflows/ci.yml` (ubuntu-latest, Python 3.12, push `main` + `pull_request`, `permissions: contents: read`, `concurrency` cancel-in-progress, `timeout-minutes: 20`). Bloqueantes: `pytest -m "not slow"`, `secret_scanner.py` e `ruff`/`mypy` nos `.py` alterados vs `origin/main`; full-repo advisory com baseline documentado (ruff 4.479 / mypy 243). Instalação do `requirements.txt` filtrada (remove `-e` local) + `requirements-dev.txt` (`ruff`, `mypy`, `pytest-timeout`). Suíte de integração blindada com `skipif`/`importorskip`. TDD RED→GREEN (`tests/test_ci_workflow.py`, 10 contratos); ratchet ruff/mypy PASS, secret scan PASS e suíte completa **541 passed, 3 skipped**. |
| **2026-12-21** | OpenCode Agent | **IMP-0016 (Bloco D) / ADR-024** | Hardening e portabilidade: CORS do dashboard restrito a origens locais explícitas com override `DASHBOARD_ALLOWED_ORIGINS` (sem wildcard com credentials); `_resolve_python_executable` multiplataforma (`.venv`/`venv` × `Scripts/python.exe`/`bin/python`) com fallback `sys.executable`; `render_pilot_video.resolve_script_path` extraído e preferindo o manifesto Nolan; `tests/test_pipeline_connectivity.py` reescrito de `inspect.getsource` para 10 testes comportamentais (CLI, wiring do orquestrador, exit code, facade ffmpeg, dry-run de motion, CORS). Ratchet ruff do CI ajustado para `--select E9,F`. TDD RED (4 falhas contratuais) → GREEN; ruff/mypy PASS nos alterados, secret scan PASS e suíte completa **543 passed, 3 skipped**. |
| **2026-12-21** | OpenCode Agent | **IMP-0016 (Bloco A)** | Centralização da configuração de ferramentas em `pyproject.toml` (apenas `[tool.*]`): `pytest` com `testpaths` e marker `slow` registrado; `ruff` com `target-version = py312` e sem `select` customizado (baseline default 4.479 inalterado); `mypy` com `ignore_missing_imports`/`explicit_package_bases`/`follow_imports=silent` (243 erros inalterados). `requirements-dev.txt` documentado no README; `-e "../corporate engineer"` mantido por decisão de junction. Delegação a subagentes paralelos com escopos de arquivo disjuntos. |
| **2026-12-21** | OpenCode Agent | **IMP-0017** | Eliminação dos 3 nomes indefinidos (`F821`): `logger` definido em `generate_pilot_audio.py`, `import json` em `minimax_h3_engine.py` e `last` inicializado em `forensics.py` (cinetic). TDD RED→GREEN com `tests/test_f821_name_resolution.py` (probe FFmpeg falho → warning + 0.0; quarentena do H3 → relatório JSON válido + RuntimeError). Ratchet cleanup dos arquivos tocados (F401/F541/F841 + 3 `type: ignore` de mypy pré-existentes). `ruff --select F821 .` = 0; ratchet ruff/mypy PASS; secret scan PASS; suíte 544 passed / 3 skipped (+1 falha pré-existente de Foley pelos `data/` locais, provada por bisect). `IMP-0018` registrado. |
| **2026-12-21** | OpenCode Agent | **IMP-0018** | Wiring do executor LLM do swarm investigado a fundo: o transporte `opencode` respondia `rate_limit:429` e o protocolo de markers (IMP-0078) rotulava corretamente o fallback como `STATIC_PROXY` (wiring íntegro). Resolvido por configuração de provider HTTP no `.env` (`CORP_SWARM_PROVIDER=openrouter`, `CORP_SWARM_MODEL=openrouter/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`, `OPENROUTER_API_KEY`; modelos free validados `liquid/lfm-3-1.7b:free` e nemotron-nano). Verificação ao vivo via MCP `swarm_consensus`: **2 AGENT_EXECUTED / 0 STATIC_PROXY**. Zero mudança de código. |
| **2026-12-21** | OpenCode Agent | **IMP-0014** | Modularização do `DarkFactoryStoryValidator`: `_ManifestMetrics` + helpers por estágio (`_extract_manifest_metrics`, `_evaluate_mrbeast/murch/cron/stepps`, `_check_hook_point_3s`, `_compose_score`, `_build_roadmap`), `audit_episode_manifest` reduzido a orquestração. Golden characterization test do relatório completo adicionado antes do refactor e mantido verde; `C901/PLR0912/PLR0915` zerados (eram 2), ratchet ruff/mypy PASS e suíte completa **546 passed, 3 skipped**. |
