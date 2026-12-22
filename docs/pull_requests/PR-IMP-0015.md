# feat(IMP-0015): recovery checkpoints for the pilot pipeline

> **Ticket/Issue**: `IMP-0015`
> **Type**: Reliability / Automation
> **Target Branch**: `main`
> **Source Branch**: `feat/IMP-0015-pipeline-checkpoints`

---

## 1. Business Context & Problem Statement

O pipeline sequencial de 12 etapas do documentário piloto reiniciava fases anteriores inteiras após queda de rede ou interrupção, re-executando etapas caras (render de vídeo, warp vocal).

## 2. Technical Decisions & Trade-offs

1. **`PipelineCheckpointStore`** (`src/pipeline_checkpoints.py`): arquivo JSON com escrita atômica (`tmp` + `replace`), tolerante a arquivo corrompido, entradas por step com `status`/`signature`/`duration_sec`/`error`.
2. **Assinatura idempotente**: `sha256(step + extra_args + dry_run)` truncado; um checkpoint só é reutilizado se step **e** inputs coincidirem.
3. **Opt-in explícito** (decisão do grill): `--resume` pula steps concluídos; `--fresh` limpa; execuções normais não mudam de comportamento.
4. **Persistência em `data/pipeline_state/checkpoints.json`** (adicionado ao `.gitignore`).

## 3. How to Test & Verification Commands

```powershell
.\venv\Scripts\python.exe -m pytest tests\test_pipeline_checkpoints.py -q
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m ruff check --select E9,F src\pipeline_checkpoints.py run_pilot_pipeline.py tests\test_pipeline_checkpoints.py
.\venv\Scripts\python.exe -m mypy --ignore-missing-imports --explicit-package-bases --follow-imports=silent src\pipeline_checkpoints.py run_pilot_pipeline.py
```

Observado: 7 testes novos GREEN (store, assinatura, falha, corrupção, reset e retomada do orquestrador); suíte completa **553 passed, 3 skipped**; ratchet ruff/mypy PASS; secret scan PASS.

## 4. Rollback & Disaster Recovery Plan

`git revert <commit>` remove o wiring; `data/pipeline_state/` pode ser apagado a qualquer momento sem efeito no pipeline (é cache de estado).

## 5. Security & Compliance Checklist

- [x] **Zero segredos**: `secret_scanner.py` PASS.
- [x] **Branch Protection Compliance**: branch dedicada (Zero Push na Main / ADR-06).
- [x] **Fail-safe**: checkpoint corrompido é ignorado com warning; falha nunca é tratada como conclusão.
