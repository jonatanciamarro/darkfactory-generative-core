# Corporate Implementation Plan (DAG): imp-0031-hygiene

> **Complexity Tier**: `Critical-Systemic` (Risk Score: 10/10)  
> **Framework**: Corporate 5-Phase Engineering Pipeline  
> **Status**: Pronto para Fase 2 (Shift-Left TDD)

---

## 1. Blast Radius & System Impact Analysis
**Arquivos Alvo**:
- `.gitignore`
- `docs/AUDIT_REPORT.md`
- `tests/test_ci_workflow.py`
- `tests/test_sprint7_documentary_sync.py`
- `tests/test_sprint8_foley_and_reverse.py`
- `tests/test_sprint9_storyboard_and_monetization.py`
- `tests/test_sprint10_shorts_and_captions.py`
- `data/sfx/sfx_manifest.json`
- `data/processed/video_coverage_audit.json`
- `data/processed/research_dossiers/stanislav_petrov.json`
- `data/processed/darkfactory_daemon_state.json`
- `data/processed/compliance_report.json`

**Consumidores Impactados (Blast Radius)**:
- ⚠️ `.agents/skills/cinetic/scripts/audio/track.py`
- ⚠️ `.cache/ast_index_cache.json`
- ⚠️ `.venv/Lib/site-packages/_pytest/cacheprovider.py`
- ⚠️ `.venv/Lib/site-packages/googleapiclient/discovery_cache/documents/auditmanager.v1.json`
- ⚠️ `.venv/Lib/site-packages/huggingface_hub/_commit_api.py`
- ⚠️ `.venv/Lib/site-packages/huggingface_hub/_local_folder.py`
- ⚠️ `.venv/Lib/site-packages/huggingface_hub/_upload_pipeline.py`
- ⚠️ `.venv/Lib/site-packages/huggingface_hub/hf_api.py`
- ⚠️ `.venv/Lib/site-packages/joblib/_store_backends.py`
- ⚠️ `.venv/Lib/site-packages/joblib/test/test_memory.py`
- ⚠️ `.venv/Lib/site-packages/mypy/build.py`
- ⚠️ `.venv/Lib/site-packages/mypy/main.py`
- ⚠️ `.venv/Lib/site-packages/mypy/modulefinder.py`
- ⚠️ `.venv/Lib/site-packages/mypy/test/testcheck.py`
- ⚠️ `.venv/Lib/site-packages/pathspec/__init__.py`
- ⚠️ `.venv/Lib/site-packages/pathspec/_backends/agg.py`
- ⚠️ `.venv/Lib/site-packages/pathspec/_backends/hyperscan/gitignore.py`
- ⚠️ `.venv/Lib/site-packages/pathspec/_backends/re2/gitignore.py`
- ⚠️ `.venv/Lib/site-packages/pathspec/_backends/simple/gitignore.py`
- ⚠️ `.venv/Lib/site-packages/pathspec/gitignore.py`
- ⚠️ `.venv/Lib/site-packages/pathspec/pathspec.py`
- ⚠️ `.venv/Lib/site-packages/pathspec/patterns/__init__.py`
- ⚠️ `.venv/Lib/site-packages/pathspec/patterns/gitignore/__init__.py`
- ⚠️ `.venv/Lib/site-packages/pathspec/patterns/gitignore/base.py`
- ⚠️ `.venv/Lib/site-packages/pathspec/patterns/gitignore/spec.py`
- ⚠️ `.venv/Lib/site-packages/pathspec/patterns/gitwildmatch.py`
- ⚠️ `.venv/Lib/site-packages/playwright/driver/package/lib/coreBundle.js`
- ⚠️ `.venv/Lib/site-packages/ruff-0.17.8.dist-info/sboms/ruff.cyclonedx.json`
- ⚠️ `.venv/Lib/site-packages/starlette/_version.py`
- ⚠️ `.venv/Lib/site-packages/uvicorn/_version.py`
- ⚠️ `run_pilot_pipeline.py`
- ⚠️ `scripts/finalize_pilot_distribution.py`
- ⚠️ `scripts/render_bbc_motion_test.py`
- ⚠️ `scripts/render_evidence_board_motion.py`
- ⚠️ `src/daemon_darkfactory.py`
- ⚠️ `src/dashboard/readers.py`
- ⚠️ `src/nolan_director.py`
- ⚠️ `src/video/cinetic_episode_motion.py`
- ⚠️ `src/video/hybrid_foley_engine.py`
- ⚠️ `src/video/netflix_investigative_motion.py`
- ⚠️ `src/video/sfx_manager.py`
- ⚠️ `src/video/video_inventory.py`
- ⚠️ `tests/test_cinetic_episode_motion.py`
- ⚠️ `tests/test_dashboard_api.py`
- ⚠️ `tests/test_dashboard_reset_and_delete.py`
- ⚠️ `tests/test_dashboard_state_and_topics_contracts.py`
- ⚠️ `tests/test_netflix_investigative_motion.py`

---

## 2. Dependency Graph & Execution DAG
### Tarefa 1: RED: extender contrato gitignore (IMP-0031) (`t1-red-contract`)
- **Componentes**: `tests/test_ci_workflow.py`
- **Dependências Pré-Requisito**: Nenhuma (Execução Imediata)
- **Validação Automatizada**: `pytest tests/test_ci_workflow.py::test_imp0031_generated_json_artifacts_are_gitignored -q (RED)`
- **Ação de Rollback**: `git checkout HEAD -- tests/test_ci_workflow.py`

### Tarefa 2: Arquivar AUDIT_REPORT -> docs/history + banner superseded (`t3-archive-audit`)
- **Componentes**: `docs/AUDIT_REPORT.md`
- **Dependências Pré-Requisito**: Nenhuma (Execução Imediata)
- **Validação Automatizada**: `grep AUDIT_REPORT sem path antigo como documento corrente`
- **Ação de Rollback**: `git mv de volta`

### Tarefa 3: Renames de dominio dos 4 testes sprint7-10 + docstrings (`t4-rename-sprint-tests`)
- **Componentes**: `tests/test_sprint7_documentary_sync.py`, `tests/test_sprint8_foley_and_reverse.py`, `tests/test_sprint9_storyboard_and_monetization.py`, `tests/test_sprint10_shorts_and_captions.py`
- **Dependências Pré-Requisito**: Nenhuma (Execução Imediata)
- **Validação Automatizada**: `pytest nos 4 arquivos renomeados -q`
- **Ação de Rollback**: `git mv de volta`

### Tarefa 4: gitignore IMP-0031 + git rm --cached dos 19 JSONs gerados (`t2-gitignore-untrack`)
- **Componentes**: `.gitignore`
- **Dependências Pré-Requisito**: `t1-red-contract`
- **Validação Automatizada**: `pytest tests/test_ci_workflow.py -q; git status limpo apos suite completa`
- **Ação de Rollback**: `git checkout HEAD -- .gitignore; git restore --staged data`

### Tarefa 5: Suite completa -m 'not slow' + git status limpo (criterio de aceite) (`t5-full-suite`)
- **Componentes**: 
- **Dependências Pré-Requisito**: `t2-gitignore-untrack`, `t3-archive-audit`, `t4-rename-sprint-tests`
- **Validação Automatizada**: `pytest -m 'not slow' -q; git status --short sem data/*.json`
- **Ação de Rollback**: `git revert dos commits da branch`

### Tarefa 6: Pre-flight, Gate 2, commits, PR auto-merge (`t6-deliver`)
- **Componentes**: 
- **Dependências Pré-Requisito**: `t5-full-suite`
- **Validação Automatizada**: `corporate-engineer eval src; secret_scanner.py`
- **Ação de Rollback**: `git revert dos commits da branch`


---

## 3. Zero-Downtime & Expand/Contract Strategy
Expand: padroes gitignore aditivos + renames via git mv; Contract: rm --cached na mesma fatia (arquivos permanecem em disco).

---

## 4. Shift-Left TDD Contracts Matrix
- [ ] `test_imp0031_generated_json_artifacts_are_gitignored (RED->GREEN)`

---

## 5. Rollback & Disaster Recovery Procedures
Para cada tarefa com falha irremediável:
- Reverta o componente afetado usando a respectiva ação de rollback definida acima.
- Nenhuma alteração incompleta deve permanecer em estado bloqueante no working tree.
