# Corporate Implementation Plan (DAG): imp-0025-slice11-param-batch2

> **Complexity Tier**: `Critical-Systemic` (Risk Score: 10/10)  
> **Framework**: Corporate 5-Phase Engineering Pipeline  
> **Status**: Pronto para Fase 2 (Shift-Left TDD)

---

## 1. Blast Radius & System Impact Analysis
**Arquivos Alvo**:
- `src/video/hyperframes_engine.py`
- `src/generate_pilot_audio.py`
- `src/video/shorts_repurposer.py`
- `src/audio_mixer_master.py`

**Consumidores Impactados (Blast Radius)**:
- ⚠️ `.cache/ast_index_cache.json`
- ⚠️ `data/pipeline_state/checkpoints.json`
- ⚠️ `run_pilot_pipeline.py`
- ⚠️ `scripts/audit_codebase_freshness.py`
- ⚠️ `src/cosyvoice_master.py`
- ⚠️ `src/daemon_darkfactory.py`
- ⚠️ `src/dashboard/runner.py`
- ⚠️ `src/generate_motion_assets.py`
- ⚠️ `src/shorts_generator.py`
- ⚠️ `src/video/__init__.py`
- ⚠️ `src/video/dashboard_routes.py`
- ⚠️ `tests/test_audio_mixer.py`
- ⚠️ `tests/test_f821_name_resolution.py`
- ⚠️ `tests/test_hyperframes_engine.py`
- ⚠️ `tests/test_motion_qa_and_copy.py`
- ⚠️ `tests/test_pipeline_checkpoints.py`
- ⚠️ `tests/test_pipeline_connectivity.py`
- ⚠️ `tests/test_render_progress.py`
- ⚠️ `tests/test_sprint10_shorts_and_captions.py`
- ⚠️ `tests/test_svg_deconstructor.py`
- ⚠️ `tests/test_voice_and_audio_engines.py`

---

## 2. Dependency Graph & Execution DAG
### Tarefa 1: Baseline: suites de caracterizacao verdes pre-refactor (`t1-baseline`)
- **Componentes**: `src/video/hyperframes_engine.py`, `src/generate_pilot_audio.py`, `src/video/shorts_repurposer.py`, `src/audio_mixer_master.py`
- **Dependências Pré-Requisito**: Nenhuma (Execução Imediata)
- **Validação Automatizada**: `pytest tests/test_voice_and_audio_engines.py tests/test_sprint10_shorts_and_captions.py tests/test_audio_mixer.py tests/test_motion_pipeline.py -q`
- **Ação de Rollback**: `git checkout HEAD -- src/video/hyperframes_engine.py src/generate_pilot_audio.py src/video/shorts_repurposer.py src/audio_mixer_master.py`

### Tarefa 2: Bundles _PlateDrawContext/_TypographyStampContext nos plate/stamp helpers (`t2-hyperframes`)
- **Componentes**: `src/video/hyperframes_engine.py`
- **Dependências Pré-Requisito**: `t1-baseline`
- **Validação Automatizada**: `pytest tests/test_motion_pipeline.py tests/test_render_progress.py -q`
- **Ação de Rollback**: `git checkout HEAD -- src/video/hyperframes_engine.py`

### Tarefa 3: Bundles de sintese/intro/summary nos 5 helpers de generate_pilot_audio (`t3-pilot-audio`)
- **Componentes**: `src/generate_pilot_audio.py`
- **Dependências Pré-Requisito**: `t1-baseline`
- **Validação Automatizada**: `pytest tests/test_voice_and_audio_engines.py -q`
- **Ação de Rollback**: `git checkout HEAD -- src/generate_pilot_audio.py`

### Tarefa 4: Bundle _RepurposeRequest em _prepare_repurpose/_resolve_word_timings (`t4-shorts`)
- **Componentes**: `src/video/shorts_repurposer.py`
- **Dependências Pré-Requisito**: `t1-baseline`
- **Validação Automatizada**: `pytest tests/test_sprint10_shorts_and_captions.py -q`
- **Ação de Rollback**: `git checkout HEAD -- src/video/shorts_repurposer.py`

### Tarefa 5: Bundle _FoleyActSpec em _add_foley_act (`t5-foley-act`)
- **Componentes**: `src/audio_mixer_master.py`
- **Dependências Pré-Requisito**: `t1-baseline`
- **Validação Automatizada**: `pytest tests/test_audio_mixer.py -q`
- **Ação de Rollback**: `git checkout HEAD -- src/audio_mixer_master.py`

### Tarefa 6: Suites alvo + replica da formula EDD (conformes 647->~660) (`t6-targeted`)
- **Componentes**: `src/video/hyperframes_engine.py`, `src/generate_pilot_audio.py`, `src/video/shorts_repurposer.py`, `src/audio_mixer_master.py`
- **Dependências Pré-Requisito**: `t2-hyperframes`, `t3-pilot-audio`, `t4-shorts`, `t5-foley-act`
- **Validação Automatizada**: `pytest -m 'not slow' -q`
- **Ação de Rollback**: `git checkout HEAD -- src/video/hyperframes_engine.py src/generate_pilot_audio.py src/video/shorts_repurposer.py src/audio_mixer_master.py`

### Tarefa 7: Pre-flight, Gate 2, commits, PR auto-merge (`t7-deliver`)
- **Componentes**: `src/video/hyperframes_engine.py`, `src/generate_pilot_audio.py`, `src/video/shorts_repurposer.py`, `src/audio_mixer_master.py`
- **Dependências Pré-Requisito**: `t6-targeted`
- **Validação Automatizada**: `corporate-engineer eval src`
- **Ação de Rollback**: `git checkout HEAD -- src/video/hyperframes_engine.py src/generate_pilot_audio.py src/video/shorts_repurposer.py src/audio_mixer_master.py`


---

## 3. Zero-Downtime & Expand/Contract Strategy
Expand: DTOs aditivos + helpers com nova assinatura ao lado das superficies publicas intactas. Contract: call-sites internos migram na mesma fatia; APIs publicas (render_preview_gate, repurpose_to_vertical_short) nao mudam neste lote.

---

## 4. Shift-Left TDD Contracts Matrix
- [ ] `TestRunPipelineCharacterization verde pre/post (pilot audio)`
- [ ] `TestShortsRepurposerCharacterization verde pre/post (shorts)`
- [ ] `TestFoleyStemCharacterization verde pre/post (foley act)`
- [ ] `test_motion_pipeline/test_render_progress verdes pre/post (hyperframes plates)`

---

## 5. Rollback & Disaster Recovery Procedures
Para cada tarefa com falha irremediável:
- Reverta o componente afetado usando a respectiva ação de rollback definida acima.
- Nenhuma alteração incompleta deve permanecer em estado bloqueante no working tree.
