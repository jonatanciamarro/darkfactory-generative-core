# fix(quality): resolve 3 undefined names flagged by F821 (IMP-0017)

> **Ticket/Issue**: `IMP-0017`
> **Type**: Bugfix / Static quality
> **Target Branch**: `main`
> **Source Branch**: `fix/IMP-0017-f821-names`

---

## 1. Business Context & Problem Statement

O baseline `ruff --select F821` acusava 3 nomes indefinidos, todos latentes em runtime:
- `src/generate_pilot_audio.py:71` → `logger` sem definição (quebrava o probe de duração quando o FFmpeg falhava).
- `src/video/minimax_h3_engine.py:175` → `json` não importado (quebrava o relatório de quarentena).
- `.agents/skills/cinetic/scripts/forensics.py:4004` → `last` potencialmente não vinculado.

## 2. Technical Decisions & Trade-offs

1. **Fix mínimo e local**: `logging`/`logger` no módulo de áudio, `import json` no engine, `last = None` inicializado junto de `a` no script de forense.
2. **TDD de regressão**: dois testes comportamentais em `tests/test_f821_name_resolution.py` exercitam exatamente os caminhos que levantavam `NameError` (probe FFmpeg falho e quarentena do H3), sem mocks de implementação.
3. **Ratchet cleanup**: como o CI verifica `E9,F` nos arquivos alterados, os 7 achados auto-fixáveis (`F401`/`F541`) e o `F841` foram eliminados preservando comportamento (a chamada com efeito foi mantida).
4. **mypy local**: 3 erros pré-existentes do `minimax_h3_engine.py` resolvidos com `type: ignore` pontuais e justificados (`union-attr` do ADR-01 e `cv2.VideoWriter_fourcc` sem stub).

## 3. How to Test & Verification Commands

```powershell
.\venv\Scripts\python.exe -m pytest tests\test_f821_name_resolution.py -q
.\venv\Scripts\python.exe -m ruff check --select F821 .
.\venv\Scripts\python.exe -m ruff check --select E9,F src\generate_pilot_audio.py src\video\minimax_h3_engine.py tests\test_f821_name_resolution.py
.\venv\Scripts\python.exe -m mypy src\generate_pilot_audio.py src\video\minimax_h3_engine.py
.\venv\Scripts\python.exe .agents\skills\corp-pipeline\scripts\secret_scanner.py .
```

Observado: 2 passed; `F821` do repo = 0; ratchet e mypy PASS; secret scan PASS; suíte 544 passed / 3 skipped com 1 falha pré-existente de Foley causada pelos arquivos `data/` locais (provada por bisect/`git stash`).

## 4. Rollback & Disaster Recovery Plan

```bash
git checkout main && git revert <commit>
```

## 5. Security & Compliance Checklist

- [x] **Zero Hardcoded Secrets**: `secret_scanner.py` PASS.
- [x] **Branch Protection Compliance**: `fix/IMP-0017-f821-names` (Zero Push na Main / ADR-06).
- [x] **Improvement backlog**: `IMP-0018` (swarm LLM executor) registrado como `SAVED_NOT_APPROVED`.
