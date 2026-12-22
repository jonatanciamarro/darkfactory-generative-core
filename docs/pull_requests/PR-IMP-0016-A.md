# build(DF-GH-01): tooling configuration via pyproject.toml and dev requirements (IMP-0016 Block A)

> **Ticket/Issue**: `IMP-0016` (Bloco A)
> **Type**: Tooling / Governance
> **Target Branch**: `main`
> **Source Branch**: `feat/IMP-0016-block-a-tooling`

---

## 1. Business Context & Problem Statement

A configuração das ferramentas de qualidade vivia espalhada em flags de linha de comando (CI e execução local), sem um ponto único de verdade para `pytest` (markers), `ruff` e `mypy`. O Bloco A do IMP-0016 pede essa centralização e o registro das dependências de desenvolvimento.

---

## 2. Technical Decisions & Trade-offs

1. **`pyproject.toml` apenas com `[tool.*]`**: o repositório não é um pacote distribuível; sem `[project]`/`[build-system]`.
2. **`pytest`**: `testpaths = ["tests"]` e registro do marker `slow` (o gate `-m "not slow"` do CI roda sem warnings).
3. **`ruff`**: `target-version = "py312"` e **nenhum** `select` customizado — o baseline default (4.479 findings) fica idêntico para o advisory do CI; expansão de regras é trabalho separado.
4. **`mypy`**: `ignore_missing_imports`, `explicit_package_bases` e `follow_imports = "silent"` espelhando as flags que o CI já usa (243 erros de baseline inalterados).
5. **`requirements-dev.txt`**: `ruff`, `mypy`, `pytest-timeout`, `pyyaml` (já versionado).
6. **`-e "../corporate engineer"` mantido** em `requirements.txt`: decisão de Gate 1 anterior (junction local aprovada).

---

## 3. How to Test & Verification Commands

```powershell
# 1. Config efetiva do pytest (marker registrado, sem warning)
.\venv\Scripts\python.exe -m pytest -m "not slow" -q tests\test_ci_workflow.py

# 2. Baseline estático inalterado
.\venv\Scripts\python.exe -m ruff check . --statistics
.\venv\Scripts\python.exe -m mypy src --ignore-missing-imports --explicit-package-bases

# 3. Regressão global + secret scan
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe .agents\skills\corp-pipeline\scripts\secret_scanner.py .
```

Baseline medido: ruff **4.479 → 4.479**; mypy **243 → 243** (inalterados); `tests/test_ci_workflow.py` 10 passed; suíte completa e secret scan no Pre-Flight.

---

## 4. Rollback & Disaster Recovery Plan

```bash
git checkout main && git revert <commit>
```

Remover `pyproject.toml` restaura o comportamento anterior (flags explícitas nos comandos).

---

## 5. Security & Compliance Checklist

- [x] **Zero Hardcoded Secrets**: `secret_scanner.py` PASS.
- [x] **Branch Protection Compliance**: `feat/IMP-0016-block-a-tooling` (Zero Push na Main / ADR-06).
- [x] **Baseline invariants**: ruff/mypy totais inalterados.
- [x] **Backlog atualizado**: `IMP-0016` marcado `IMPLEMENTED` (A–D).
