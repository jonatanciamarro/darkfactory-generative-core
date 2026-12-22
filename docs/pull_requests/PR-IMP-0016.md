# ci(DF-GH-01): GitHub Actions quality gates with diff ratchet (IMP-0016 Block B)

> **Ticket/Issue**: `IMP-0016` (Bloco B) / `ADR-023`
> **Type**: CI/CD & Governance
> **Target Branch**: `main`
> **Source Branch**: `feat/IMP-0016-github-actions-ci`

---

## 1. Business Context & Problem Statement

O DarkFactory não tinha CI: nenhuma verificação automática em PR. O baseline estático é vermelho (ruff 4.479 / mypy 243), então um gate full-repo bloqueante travaria toda entrega. Além disso, `requirements.txt` aponta para um checkout local (`-e "../corporate engineer"`) inexistente no runner.

---

## 2. Technical Decisions & Trade-offs

1. **Ratchet por diff** (ADR-023): `ruff`/`mypy` bloqueiam apenas nos `.py` alterados vs `origin/main`; full-repo roda advisory (`continue-on-error`) com baseline documentado.
2. **Gates bloqueantes**: `pytest -m "not slow"` e `secret_scanner.py`.
3. **Instalação filtrada**: a linha `-e` é removida em tempo de execução (fonte única de verdade preservada).
4. **Dependência local**: testes de integração usam `skipif` (checkout) e `importorskip("corporate_engineer")` (pacote); `requirements-dev.txt` pina `ruff`, `mypy`, `pytest-timeout`.
5. **Segurança do workflow**: `permissions: contents: read`, trigger `pull_request` (nunca `pull_request_target`), `concurrency` com cancelamento e `timeout-minutes: 20`.

---

## 3. How to Test & Verification Commands

```powershell
# 1. Contratos do workflow + integração
.\venv\Scripts\python.exe -m pytest tests\test_ci_workflow.py tests\test_corporate_engineer_integration.py -q

# 2. Regressão global
.\venv\Scripts\python.exe -m pytest -q

# 3. Ratchet local nos arquivos alterados
.\venv\Scripts\python.exe -m ruff check tests\test_ci_workflow.py tests\test_corporate_engineer_integration.py
.\venv\Scripts\python.exe -m mypy --ignore-missing-imports --explicit-package-bases --follow-imports=silent tests\test_ci_workflow.py tests\test_corporate_engineer_integration.py

# 4. Secret scan
.\venv\Scripts\python.exe .agents\skills\corp-pipeline\scripts\secret_scanner.py .
```

Observado: **541 passed, 3 skipped**; ratchet ruff/mypy PASS nos arquivos alterados; secret scan PASS.

---

## 4. Rollback & Disaster Recovery Plan

```bash
git checkout main
git revert <commit>
```

Remover `.github/workflows/ci.yml` e `requirements-dev.txt` desfaz o CI por completo; nenhum impacto em runtime.

---

## 5. Security & Compliance Checklist

- [x] **Zero Hardcoded Secrets**: `secret_scanner.py` PASS.
- [x] **Branch Protection Compliance**: `feat/IMP-0016-github-actions-ci` (Zero Push na Main / ADR-06).
- [x] **Full Regression Integrity**: 541 passed, 3 skipped.
- [x] **Workflow hardening**: read-only token, sem `pull_request_target`, timeout + concurrency.
- [x] **ADR-023** registrado em `docs/adr/`.
