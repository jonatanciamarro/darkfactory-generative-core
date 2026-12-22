# docs(DF-GH-01): sync README test metrics and ignore model binaries (IMP-0016 Block C)

> **Ticket/Issue**: `IMP-0016` (Bloco C)
> **Type**: Documentation / Governance
> **Target Branch**: `main`
> **Source Branch**: `docs/IMP-0016-block-c-readme`

---

## 1. Business Context & Problem Statement

O `README.md` estava dessincronizado (badge e tabelas citavam 77 testes / 11 suítes, enquanto a suíte real tem 67 arquivos de teste e 541 testes). O `.gitignore` também não bloqueava pesos de modelos binários genéricos.

---

## 2. Technical Decisions & Trade-offs

1. **Métricas vivas**: badge `Pytest-541_Passed`, árvore de diretórios e tabela de comandos atualizados com o número real (541 passed, 3 skipped).
2. **Regras preventivas de binários**: `*.onnx`, `*.pt`, `*.pth`, `*.ckpt`, `*.safetensors` adicionadas ao `.gitignore` (nenhum arquivo rastreado casa com esses padrões).
3. **Registro de melhoria**: `IMP-0017` (3 nomes `F821` latentes) salvo no backlog com status `SAVED_NOT_APPROVED`.

---

## 3. How to Test & Verification Commands

```powershell
.\venv\Scripts\python.exe -m pytest -q
git ls-files | Select-String -Pattern "\.(onnx|pt|pth|ckpt|safetensors)$"
```

Observado: suíte inalterada (541 passed, 3 skipped); nenhum arquivo rastreado afetado pelas novas regras.

---

## 4. Rollback & Disaster Recovery Plan

```bash
git checkout main && git revert <commit>
```

---

## 5. Security & Compliance Checklist

- [x] **Zero Hardcoded Secrets**: apenas documentação e `.gitignore`.
- [x] **Branch Protection Compliance**: `docs/IMP-0016-block-c-readme` (Zero Push na Main / ADR-06).
- [x] **Full Regression Integrity**: nenhuma mudança de código.
