# fix(DF-GH-01): restrict dashboard CORS, cross-platform venv and behavioral connectivity tests (IMP-0016 Block D)

> **Ticket/Issue**: `IMP-0016` (Bloco D) / `ADR-024`
> **Type**: Security / Portability / Test hardening
> **Target Branch**: `main`
> **Source Branch**: `feat/IMP-0016-block-d`

---

## 1. Business Context & Problem Statement

1. `src/dashboard/app.py` usava `allow_origins=["*"]` com `allow_credentials=True` (combinação inválida no CORS spec e superfície desnecessária).
2. `run_pilot_pipeline.py` resolvia o interpretador apenas em `venv/Scripts/python.exe` (Windows-only).
3. `tests/test_pipeline_connectivity.py` validava 8 contratos via `inspect.getsource` (quebrava em qualquer refactor textual sem regressão real).

---

## 2. Technical Decisions & Trade-offs

1. **CORS explícito**: origens `http://localhost:8502` e `http://127.0.0.1:8502`, com override CSV via `DASHBOARD_ALLOWED_ORIGINS`; credentials mantido para o middleware de token.
2. **Resolução multiplataforma**: `_resolve_python_executable` percorre `.venv`/`venv` × `Scripts/python.exe`/`bin/python` e recai em `sys.executable`.
3. **Testes comportamentais**: os 8 contratos foram reescritos sobre comportamento observável (`monkeypatch` de `run_script`/renderizadores, `tmp_path` para manifests, exit code via `pytest.raises(SystemExit)`, dry-run sem renders pesados) e ganharam 2 contratos novos de CORS.
4. **Ratchet do ruff no CI**: escopo bloqueante ajustado para `--select E9,F` (erros reais) nos arquivos alterados; o ruleset default completo segue advisory no baseline.

---

## 3. How to Test & Verification Commands

```powershell
# 1. Suíte comportamental de conectividade (10 testes)
.\venv\Scripts\python.exe -m pytest tests\test_pipeline_connectivity.py -q

# 2. Regressão global
.\venv\Scripts\python.exe -m pytest -q

# 3. Ratchet aplicado no CI
.\venv\Scripts\python.exe -m ruff check --select E9,F tests\test_pipeline_connectivity.py run_pilot_pipeline.py src\render_pilot_video.py src\dashboard\app.py
.\venv\Scripts\python.exe -m mypy --ignore-missing-imports --explicit-package-bases --follow-imports=silent tests\test_pipeline_connectivity.py run_pilot_pipeline.py

# 4. Secret scan
.\venv\Scripts\python.exe .agents\skills\corp-pipeline\scripts\secret_scanner.py .
```

Observado: **543 passed, 3 skipped**; ruff (`E9,F`) e mypy PASS nos arquivos alterados; secret scan PASS.

---

## 4. Rollback & Disaster Recovery Plan

```bash
git checkout main
git revert <commit>
```

Sem impacto em runtime além do CORS (que volta ao wildcard) e da resolução do interpretador (fallback `sys.executable` preservado).

---

## 5. Security & Compliance Checklist

- [x] **CORS hardening**: sem wildcard com credentials; origens locais explícitas e configuráveis.
- [x] **Zero Hardcoded Secrets**: `secret_scanner.py` PASS.
- [x] **Branch Protection Compliance**: `feat/IMP-0016-block-d` (Zero Push na Main / ADR-06).
- [x] **Full Regression Integrity**: 543 passed, 3 skipped.
- [x] **ADR-024** registrado em `docs/adr/`.
