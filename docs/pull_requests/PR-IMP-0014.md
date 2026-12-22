# refactor(IMP-0014): modularize StoryValidator audit stages

> **Ticket/Issue**: `IMP-0014`
> **Type**: Architecture / Maintainability (behavior-preserving)
> **Target Branch**: `main`
> **Source Branch**: `refactor/IMP-0014-story-validator-modularization`

---

## 1. Business Context & Problem Statement

`DarkFactoryStoryValidator.audit_episode_manifest` acumulava extração de métricas, 5 auditorias narrativas, consolidação de score e roadmap num único método extenso (`PLR0915` em 2 funções).

## 2. Technical Decisions & Trade-offs

1. **Helpers privados por estágio** (decisão do grill): `_ManifestMetrics` (dataclass) + `_extract_manifest_metrics`, `_evaluate_mrbeast/murch/cron/stepps`, `_check_hook_point_3s`, `_compose_score` e `_build_roadmap`. API pública inalterada.
2. **Refactor protegido por golden characterization test**: o relatório completo (`to_dict`) de um manifesto fixo é congelado antes da mudança e comparado depois.
3. Sem mudança de fórmula, ordem de avaliação ou thresholds.

## 3. How to Test & Verification Commands

```powershell
.\venv\Scripts\python.exe -m pytest tests\test_story_validator.py -q
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m ruff check --select C901,PLR0912,PLR0915 src\video\story_validator.py
```

Observado: golden + suíte do validador 3 passed; suíte completa **546 passed, 3 skipped**; `C901/PLR0912/PLR0915` zerados (eram 2); ratchet `ruff E9,F` e `mypy` PASS.

## 4. Rollback & Disaster Recovery Plan

`git revert <commit>` restaura o método monolítico; o golden test continua válido em ambos os estados.

## 5. Security & Compliance Checklist

- [x] **Zero segredos**: `secret_scanner.py` PASS.
- [x] **Branch Protection Compliance**: branch dedicada (Zero Push na Main / ADR-06).
- [x] **Behavior preserved**: golden characterization test verde antes e depois.
